## Project Structure 

```text
epidemiological-surveillance-agent/
│
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
│
├── configs/
│   ├── settings.yaml
│   └── logging.yaml
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── sample/
│
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   └── 02_anomaly_experiments.ipynb
│
├── src/
│   └── surveillance/
│       │
│       ├── main.py
│       │
│       ├── agents/
│       │   ├── __init__.py
│       │   ├── collector/
│       │   │   ├── agent.py
│       │   │   ├── connectors/
│       │   │   └── schemas.py
│       │   │
│       │   ├── anomaly_detector/
│       │   │   ├── agent.py
│       │   │   ├── prophet_model.py
│       │   │   └── schemas.py
│       │   │
│       │   ├── causal_correlator/
│       │   │   ├── agent.py
│       │   │   ├── analysis.py
│       │   │   └── schemas.py
│       │   │
│       │   └── alert_writer/
│       │       ├── agent.py
│       │       ├── prompts.py
│       │       └── schemas.py
│       │
│       ├── graph/
│       │   ├── state.py
│       │   ├── nodes.py
│       │   ├── edges.py
│       │   └── workflow.py
│       │
│       ├── data_pipeline/
│       │   ├── ingestion.py
│       │   ├── validation.py
│       │   ├── cleaning.py
│       │   └── normalization.py
│       │
│       ├── database/
│       │   ├── connection.py
│       │   └── repositories.py
│       │
│       ├── api/
│       │   ├── routes.py
│       │   └── schemas.py
│       │
│       └── utils/
│           ├── logging.py
│           └── date_utils.py
│
├── frontend/
│   └── README.md
│
├── tests/
│   ├── unit/
│   │   ├── test_collector.py
│   │   ├── test_anomaly_detector.py
│   │   ├── test_causal_correlator.py
│   │   └── test_alert_writer.py
│   │
│   ├── integration/
│   │   └── test_workflow.py
│   │
│   └── conftest.py
│
└── .github/
    └── workflows/
        └── ci.yml
```

## CMD to Create Python package initialization files
```
$initFiles = @(
    "src/surveillance/__init__.py",
    "src/surveillance/agents/__init__.py",
    "src/surveillance/agents/collector/__init__.py",
    "src/surveillance/agents/collector/connectors/__init__.py",
    "src/surveillance/agents/anomaly_detector/__init__.py",
    "src/surveillance/agents/causal_correlator/__init__.py",
    "src/surveillance/agents/alert_writer/__init__.py",
    "src/surveillance/graph/__init__.py",
    "src/surveillance/data_pipeline/__init__.py",
    "src/surveillance/database/__init__.py",
    "src/surveillance/api/__init__.py",
    "src/surveillance/utils/__init__.py"
)

foreach ($file in $initFiles) {
    New-Item -ItemType File -Force -Path $file | Out-Null
}
```

