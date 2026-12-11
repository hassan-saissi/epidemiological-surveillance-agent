"""
Agent 4 - Alert writer.

Groups the anomalies by country, attaches the context found by the correlator,
the uncertainty of the model and the data quality, and writes one structured alert
per country (plus a run report). The narrative is written from a template, or by
an LLM when `use_llm: true` and an API key is available.
"""

from __future__ import annotations

import logging
import os
import uuid
from collections import defaultdict
from datetime import datetime, timezone

from surveillance.agents.alert_writer.prompts import SYSTEM_PROMPT, build_user_prompt
from surveillance.config import get_settings
from surveillance.graph.state import SurveillanceState

logger = logging.getLogger(__name__)

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}

RECOMMENDED_ACTIONS = [
    "Verify the figures with the national surveillance focal point (possible reporting artefacts or batch reporting).",
    "Check recent ECDC Communicable Disease Threats Reports and national bulletins for a confirmed outbreak.",
    "Review vaccination coverage (MCV1/MCV2) in the affected areas and age groups.",
    "If confirmed, coordinate with neighbouring countries flagged in the context section.",
]


def _uncertainty(anoms: list[dict], detection: dict) -> dict:
    latest = anoms[-1]
    width = latest["upper"] - latest["lower"]
    notes = []
    if latest["history_periods"] < 36:
        notes.append("Short history: the expected level is less reliable.")
    if latest["expected"] < 1:
        notes.append("Very low expected level: a small absolute number of cases is enough to exceed the threshold.")
    if detection.get("method") == "historical_limits":
        notes.append("Historical-limits method does not model long-term trends.")
    return {
        "method": detection.get("method", latest["method"]),
        "interval": "95% prediction interval" if latest["method"] == "prophet" else "mean + 2 SD of comparable months",
        "latest_expected": latest["expected"],
        "latest_interval": [latest["lower"], latest["upper"]],
        "interval_width": round(width, 2),
        "history_periods": latest["history_periods"],
        "notes": notes,
    }


def _data_quality(code: str, quality: dict, latest_period: str) -> dict:
    q = quality.get("countries", {}).get(code, {})
    notes = []
    if q.get("missing_ratio", 0) > 0.2:
        notes.append(f"{q['missing_ratio']:.0%} of this country's months have no reported value.")
    if latest_period == quality.get("last_period"):
        notes.append("Latest month in the dataset: figures may still be revised (reporting delay).")
    return {**q, "notes": notes}


def _template_summary(alert: dict) -> str:
    ev = alert["evidence"][-1]
    n = len(alert["periods"])
    parts = [
        f"{alert['country']} reported {ev['observed']} {alert['disease'].lower()} cases in "
        f"{ev['period']}, against about {ev['expected']:.0f} expected "
        f"(alert threshold {ev['upper']:.0f}, {alert['uncertainty']['method']})."
    ]
    if n > 1:
        parts.append(f"{n} months were above the expected level between {alert['periods'][0]} and {alert['periods'][-1]}.")
    parts.extend(alert["context"].get("interpretation", [])[:3])
    parts.extend(alert["uncertainty"]["notes"][:1])
    parts.extend(alert["data_quality"]["notes"][:1])
    parts.append("This is an automated signal that requires human review before any action.")
    return " ".join(parts)


def _llm_summary(alert: dict, model: str) -> str | None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        logger.warning(
            "ANTHROPIC_API_KEY is missing. Using template."
        )
        return None
    try:
        # import anthropic
        from google import genai 

        # client = anthropic.Anthropic()

        logger.info("Generating narrative using %s", model)

        client = genai.Client(
            api_key=os.getenv("ANTHROPIC_API_KEY")
        )

        # msg = client.messages.create(
        #     model=model,
        #     max_tokens=500,
        #     system=SYSTEM_PROMPT,
        #     messages=[{"role": "user", "content": build_user_prompt(alert)}],
        # )

        prompt = f"""
        {SYSTEM_PROMPT}

        {build_user_prompt(alert)}
        """

        # result = "".join(
        #     b.text for b in msg.content
        #     if getattr(b, "type", "") == "text"
        # ).strip()

        # if not result:
        #     logger.warning("LLM returned an empty response.")
        #     return None

        # return result

        response = client.models.generate_content(
            model=model,
            contents=prompt,
        )

        summary = (response.text or "").strip()

        return summary if summary else None

        # return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
    # except Exception as e:  # never fail the run because of the LLM
    #     logger.warning("LLM narrative failed, using template: %s", e)
    #     return None

    except Exception as e:
        logger.exception(
            "LLM narrative failed. Using template."
        )
        return None


def write_alerts(state: SurveillanceState, settings: dict | None = None) -> dict:
    settings = settings or get_settings()
    cfg = settings["agents"]["alert_writer"]
    src = settings["data_source"]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    anomalies = state.get("anomalies", [])
    correlations = {(c["country_code"], c["period"]): c for c in state.get("correlations", [])}
    quality = state.get("data_quality", {})
    detection = state.get("detection_summary", {})

    by_country: dict[str, list[dict]] = defaultdict(list)
    for a in anomalies:
        by_country[a["country_code"]].append(a)

    alerts = []
    for code, anoms in by_country.items():
        anoms = sorted(anoms, key=lambda a: a["period"])
        latest = anoms[-1]
        severity = max((a["severity"] for a in anoms), key=SEVERITY_RANK.get)
        context = correlations.get((code, latest["period"]), {})
        excess = sum(max(a["excess_cases"], 0) for a in anoms)

        alert = {
            "alert_id": str(uuid.uuid4()),
            "run_id": state.get("run_id"),
            "created_at": now,
            "status": "pending_human_review",
            "disease": latest["disease"],
            "country_code": code,
            "country": latest["country"],
            "severity": severity,
            "priority_score": round(
                SEVERITY_RANK[severity] * 10 + context.get("context_score", 0) * 2
                + min(excess / 100, 10), 2),
            "title": f"{latest['disease']}: excess cases in {latest['country']} ({latest['period']})",
            "periods": [a["period"] for a in anoms],
            "latest_period": latest["period"],
            "evidence": [
                {k: a[k] for k in ("period", "observed", "expected", "lower", "upper",
                                   "excess_cases", "severity")}
                for a in anoms
            ],
            "context": context,
            "uncertainty": _uncertainty(anoms, detection),
            "data_quality": _data_quality(code, quality, latest["period"]),
            "recommended_actions": RECOMMENDED_ACTIONS,
            "source": {
                "name": src["name"],
                "url": src["base_url"],
                "measure_id": latest["measure_id"],
                "dataset_id": src.get("dataset_id"),
                "population": src.get("population"),
            },
        }

        summary = _llm_summary(alert, cfg.get("llm_model", "claude-sonnet-5-5")) if cfg.get("use_llm") else None
        alert["summary"] = summary or _template_summary(alert)
        alert["narrative_source"] = "llm" if summary else "template"
        alerts.append(alert)

    alerts.sort(key=lambda a: (-a["priority_score"], a["country_code"]))
    alerts = alerts[: cfg.get("max_alerts", 20)]

    by_sev = {s: sum(a["severity"] == s for a in alerts) for s in SEVERITY_RANK}
    if alerts:
        top = ", ".join(a["country"] for a in alerts[:3])
        headline = (f"{len(alerts)} {src['disease'].lower()} alert(s) to review "
                    f"({by_sev['high']} high). Highest priority: {top}.")
    else:
        headline = f"No unusual increase of {src['disease'].lower()} cases detected."

    report = {
        "run_id": state.get("run_id"),
        "generated_at": now,
        "disease": src["disease"],
        "source": src["name"],
        "as_of": detection.get("as_of"),
        "countries_analysed": detection.get("countries_analysed", 0),
        "anomalies": len(anomalies),
        "alerts": len(alerts),
        "alerts_by_severity": by_sev,
        "data_warnings": quality.get("warnings", []),
        "errors": state.get("errors", []),
        "human_review_required": settings.get("workflow", {}).get("human_review_required", True),
        "headline": headline,
    }
    return {"alerts": alerts, "report": report, "status": "alerts_generated"}


def alert_writer_agent(state: SurveillanceState) -> dict:
    """LangGraph node."""
    return write_alerts(state)
