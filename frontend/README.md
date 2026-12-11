# Dashboard (Streamlit prototype)

```bash
surveillance api                    # terminal 1: backend on http://127.0.0.1:8000
streamlit run frontend/app.py       # terminal 2: dashboard on http://localhost:8501
```

The dashboard only talks to the API (`API_URL`, default `http://127.0.0.1:8000`):

- **Run the agents** (sidebar): `POST /runs`, optionally with an "as of" month for backtesting
- Report headline and key figures of the latest run: `GET /runs/latest`
- One card per alert: narrative, observed vs expected chart, evidence, context, uncertainty
- **Confirm / Dismiss** buttons: human review via `PATCH /alerts/{id}`
