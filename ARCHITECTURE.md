# Architecture

## Code and responsibility

| Path | Responsibility |
| --- | --- |
| `app/seed.py` | Deterministic generator with fictional evidence and a fixed reporting date |
| `app/dataset.py` | Validates optional synthetic JSON loaded from a trusted local path |
| `app/db.py` | Transactional initialization, SQLite connections, indexes and paginated queries |
| `app/intelligence.py` | Text normalization and matching, dependency tracing, risk and cause ranking, outcome calculations |
| `app/workflow.py` | Cached records, scoped officer decisions, intervention transitions and related history |
| `app/copilot.py` | Bounded query routing and retrieval of structured evidence |
| `app/main.py` and `app/models.py` | HTTP routes, workspace context and request and response contracts |
| `app/security.py` | Response headers, API body cap and process-local request budget |
| `web/src/` | Dashboard navigation, visualization and accessible workflow controls |

## Data model

| Record | Fields and relationship |
| --- | --- |
| Complaint | Unique ID, bilingual text, service, department, district, aggregated location, receipt date, closure date, status, reopen indicator and severity |
| Dependency | Unique record ID, location, service, district, linked asset ID, kind and display label. Multiple rows with the same service and asset represent a shared dependency. |
| Hypothesis decision | Browser workspace, cluster ID, hypothesis ID, latest officer decision and masked feedback |
| Intervention | ID, browser workspace, cluster ID, title, officer team, deadline, status, completion date and masked feedback |
| History | Read-only fictional interventions with fixed IDs, status, dates and sample notes. These use the same outcome calculation as workspace actions. |

Source seed inserts are idempotent. SQLite WAL supports small concurrent reads and writes. Write transactions lock before enforcing intervention limits or state transitions. The complaint and dependency snapshot is process-local and guarded during creation. It invalidates at application initialization. There is no online complaint mutation endpoint. Officer updates are queried independently from the snapshot and reflected immediately after saving.

## API

| Operation | Endpoint |
| --- | --- |
| Read service status | GET /api/health |
| Read intelligence and establish a demo workspace cookie | GET /api/analytics |
| Search complaints with pagination | GET /api/grievances |
| Review saved hypotheses | GET /api/decisions |
| Save a hypothesis review | PUT /api/clusters/{cluster}/hypotheses/{hypothesis} |
| Retrieve action register and comparisons | GET /api/interventions |
| Create an action | POST /api/interventions |
| Advance status or update feedback | PATCH /api/interventions/{id} |
| Retrieve evidence for a supported question | POST /api/copilot |

The generated, self-contained OpenAPI schema is available at `/openapi.json`. JSON write requests use the `X-Nivaaran-Request: 1` header and a same-origin workspace cookie.
