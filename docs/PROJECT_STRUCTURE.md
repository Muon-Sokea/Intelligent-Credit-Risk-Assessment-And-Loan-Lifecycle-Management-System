# FinGuard AI — Project Structure Guide

This guide describes where code belongs so future changes stay organized and do not accidentally alter the existing interface.

## Main execution path

```text
frontend/app.py
    ├── frontend/app_pages/       Page-specific screen rendering
    ├── frontend/components/      Reusable visual and interaction components
    ├── frontend/dialogs/         Modal and multi-step workflows
    ├── frontend/core/            Shared state, calculations, and helpers
    └── frontend/services/        ML, API, and data-access integrations
                 │
                 └── ml/          Training, preprocessing, evaluation, prediction
                        ├── data/
                        └── models/ (saved artifacts are stored at project root)
```

## Folder responsibilities

| Folder | Responsibility | Examples |
|---|---|---|
| `frontend/app_pages/` | One current application page per file | Dashboard, applications, assessment |
| `frontend/components/` | Reusable UI elements shared by pages | Branding, role inbox, assistive panel |
| `frontend/core/` | Shared application logic independent of a specific page | Session state, financial calculations |
| `frontend/dialogs/` | Dialog-based or multi-step user workflows | New Application dialog |
| `frontend/services/` | Connections to other parts of the system | ML bridge, API client, dataset reader |
| `ml/` | Model preparation, training, evaluation, and prediction | Features, preprocessing, train, service |
| `data/` | Local raw, processed, and sample datasets | CSV files supplied by the project team |
| `models/` | Saved model binaries and model documentation | `model.joblib`, metrics, model card |
| `tests/` | Automated checks | Frontend, ML, and legacy regression tests |
| `legacy/` | Archived previous implementation only | Reference interface and its modules |

## Import conventions

Use explicit package-qualified imports for current frontend code:

```python
from frontend.core.state import get_records
from frontend.core.calculations import monthly_loan_payment
from frontend.services.ml_bridge import predict_default_risk
from frontend.components.branding import render_page_banner
```

Avoid generic imports such as `from utils...` in new code. They can become ambiguous when the project has multiple application generations or utility packages.

## Dependency direction

- `app.py` may import pages, components, dialogs, core logic, and services.
- Page modules may import components, dialogs, core logic, and services.
- Components and dialogs may use core logic and services when needed.
- `core/` should not import page modules or visual components.
- `services/` should not import page modules or visual components.
- `ml/` should remain independent of Streamlit UI code.
- Do not create circular imports. If two modules need the same helper, move that helper into the appropriate shared `core/` or `services/` module.

## Safe change process

1. Identify the page or workflow that needs an update.
2. Put page-specific display code in its page file; put reusable logic in the appropriate shared folder.
3. Update imports using the package paths above.
4. Run `python -m compileall frontend ml tests`.
5. Run `python -m pytest` from the project root.
6. Launch with `python -m streamlit run frontend/app.py` and manually check the affected workflow.

## UI preservation rule

A structural refactor should only change file locations, imports, package markers, and documentation. Do not change labels, layout, colors, component order, page navigation, or styling as part of a structure-only task. Keep visual redesigns in a separate change so they can be reviewed independently.
