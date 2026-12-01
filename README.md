# NIVAARAN AI
## Unified Grievance Intelligence & Prevention System

**Fix the Source. Predict the Risk. Prevent the Repeat.**

NIVAARAN AI is a PromptWars × DevLinkHub submission for **Grievance Root-Cause Intelligence and Repeat-Complaint Prevention**. District grievance officers, departmental supervisors and field inspection leads can investigate repeat reports, see where a failure could spread, and track whether repeat complaints change after an intervention.

The demo uses fictional public-service records set in Madhya Pradesh, with a most recent report dated **30 November 2026**. Inspectors can use the application without API keys, a model download, or an external LLM. A complaint marked resolved can still be part of a recurring pattern. The system cross-references report text, reporting windows, closure dates and supplied dependency records before ranking a potential response.

## Architecture

```mermaid
flowchart LR
  Officer --> UI["React + TypeScript dashboard"]
  UI --> API["FastAPI REST API"]
  Seed["Deterministic synthetic records"] --> DB[("SQLite")]
  API --> DB
  API --> Cache["Cached analytics snapshot"]
  DB --> Cache
  Cache --> Cause["CauseIQ · symptom clusters and returns"]
  Cache --> Pulse["PulseIQ · baseline, spike and risk"]
  Cache --> Trace["TraceIQ · recorded dependency graph"]
  Cause --> Planner["Decision and intervention workflow"]
  Pulse --> Planner
  Trace --> Planner
  Planner --> API
  Cache --> Copilot["Structured evidence retrieval"]
  DB --> Copilot
```

A single FastAPI process serves the Vite build and HTTPS-ready, same-origin API. Client routes use the URL hash so they can be bookmarked and reloaded with minimal server routing. See [architecture and data model](ARCHITECTURE.md) and [security details](SECURITY.md).

## Run locally

Use Python 3.12 and Node.js 24. The Python and npm dependencies are pinned. Bash commands below assume the repository root.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install pip==26.3
python -m pip install -r requirements-dev.txt
npm --prefix web ci
npm --prefix web run build
python -m uvicorn app.main:app --host 127.0.0.1 --port 3000
```

Open **http://127.0.0.1:3000**. Verify **/api/health** and read the generated schema at **/openapi.json**. SQLite initializes automatically in `demo.sqlite3`. Officer work stays scoped to the current browser workspace. A separate browser context opens its own workspace with the same synthetic records.

For development with frontend hot reload, run the following in separate terminals. Keep the backend at port 8765 for the Vite proxy.

```bash
source .venv/bin/activate
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8765
```

```bash
npm --prefix web run dev -- --host 127.0.0.1
```

## Deploy as one service

```bash
docker build -t nivaaran-ai:local .
docker run --rm -p 127.0.0.1:3000:3000 \
  --mount type=volume,src=nivaaran-data,dst=/data nivaaran-ai:local
curl -fsS http://127.0.0.1:3000/api/health
```

For managed environments with a trusted HTTPS inspection CA, BuildKit can mount the environment CA bundle during dependency installation.

```bash
docker build --secret id=build_ca,src=/etc/ssl/certs/ca-certificates.crt -t nivaaran-ai:local .
```

For a public synthetic deployment, serve the container through an HTTPS reverse proxy, set `NIVAARAN_SECURE_COOKIE=1`, and mount persistent storage for `NIVAARAN_DB`. Keep a single application process with SQLite and configure rate limits and API body/time limits at the reverse proxy as well. Leave `NIVAARAN_CORS` empty for same-origin serving. The [.env.example](.env.example) documents environment variables for platforms that inject them.

### Render

Create a **Web Service** from the GitHub repository. Use these settings for the synthetic demo.

| Setting | Value |
| --- | --- |
| Repository and branch | `anshhbb27/nivaaran-ai`, `main` |
| Runtime | Docker |
| Root directory | Leave blank to use the repository root |
| Dockerfile path | `./Dockerfile` |
| Docker build context | `.` |
| Docker command | Leave blank to use the image's `CMD` |
| Instance type and count | Free, one instance |
| Health check path | `/api/health` |
| Environment variables | `PORT=3000`, `NIVAARAN_DB=/tmp/nivaaran.sqlite3`, `NIVAARAN_SECURE_COOKIE=1` |

Leave `NIVAARAN_DATASET` and `NIVAARAN_CORS` unset. The Dockerfile builds the frontend and starts FastAPI on `0.0.0.0:3000`. After deployment, open the HTTPS service URL and confirm that `/api/health` returns a healthy synthetic dataset response.

On the Free configuration, officer changes can reset on a restart or redeploy. To retain changes, use a paid service with one persistent disk, mount it at `/data`, and set `NIVAARAN_DB=/data/nivaaran.sqlite3`. Verify that the non-root `nivaaran` user can write to the disk before relying on persistence.

## Demonstration

1. **Food quality in Bhopal.** From Priority signals, select Govt School Bagsewania. TraceIQ shows that Arera, Kolar and Bagsewania share supplier `SUP-014` and recorded meal batch `LOT-1126`. Select the batch and the Bagsewania node to view its record ID. Bagsewania has recorded exposure and zero matching complaints. Use **Plan inspection** to open an intervention with the proposed check.
2. **Water supply in Indore.** Open CauseIQ → Water supply. Review the suspected shared booster pump fault and the evidence for `PUMP-042` in TraceIQ. Compare volume against the historical baseline in PulseIQ. Accept or reject the hypothesis with a note, plan a pressure inspection, assign a team, and set a deadline. In the tracker, advance from Planned to In progress to Implemented. Use **12 November 2026** for the demo completion date to get full reporting windows. Review before and after counts, then save your feedback and advance to Verified.
3. **Road maintenance in Jabalpur.** Open CauseIQ → Road maintenance. Use the closure auditor to view linked reopened or later reports after repair. TraceIQ links the affected locations to the road segment and contractor using `ROAD-019` and `CON-019`. Open a prior intervention in the tracker to read officer feedback, or plan a repair-depth and drainage inspection. Ask Officer Copilot which complaints returned after resolution to retrieve report pairs.

The deterministic scenario expectations are asserted in `tests/test_intelligence.py`, and each scenario has a browser check in `web/e2e/workspace.spec.ts`.

## Try an unseen synthetic dataset

Use a fresh SQLite path and supply an operator-controlled JSON file on server startup. The [unseen fixture](tests/fixtures/unseen.json) adds power complaints in Sehore, a transformer with three recorded feeder links, and a water complaint in Dewas. Its service, locations and reporting dates are absent from the default demo.

```bash
NIVAARAN_DATASET=tests/fixtures/unseen.json NIVAARAN_DB=unseen.sqlite3 \
  python -m uvicorn app.main:app --host 127.0.0.1 --port 3001
```

The file contains `grievances` and `dependencies` arrays. Follow the fixture's fields and use ISO calendar dates, unique record IDs, consistent district and location labels, and lowercase service slugs. Use synthetic records only. The app binds the database to that dataset and omits the seed-only intervention history. Use a fresh database path to load a different file. The UI lists district scores when map coordinates are unavailable.

## Intelligence and scoring

### CauseIQ

The normalizer applies Unicode NFKC, case folding, phrase substitution and punctuation separation while preserving Devanagari vowel marks. The current service taxonomy maps the following symptom phrases. This is a domain-specific bilingual vocabulary.

| Canonical term | English variants | Hindi variants |
| --- | --- | --- |
| meal | midday meal | मध्याह्न भोजन |
| spoiled | foul smell, spoiled rice | बदबू, खराब चावल |
| pressure | low water pressure | पानी का कम दबाव |
| interruption | intermittent water supply | बाधित जल आपूर्ति |
| pothole | pothole | गड्ढा |
| repair | road repair | सड़क मरम्मत |

Scikit-learn vectorizes the batch into L2-normalized sparse character 2–4 gram TF-IDF vectors. Sparse dot products give cosine scores against the most recent 40 earlier reports of the same service and district, up to 30 days back. Repeated text pairs reuse their similarity score within a build. A nonempty normalized exact match is marked **Exact**. A cosine score of at least 0.74 is marked **Near**. Each report can contribute one closure return, using its nearest eligible earlier match at the same location and requiring a receipt date later than the closure date. A same-day return cannot be established at date precision. The dashboard shows the latest three match examples per report and the total observed count. Closure evidence and aggregate counts use all matches within the candidate window.

Within each service and district, shared symptom terms and measured text matches connect reports into separate patterns. The most recent report sets the reporting date. Pattern cards use the latest 35 days and require either multiple active reports, a recognized symptom, or a matched closure return. PulseIQ counts and TraceIQ exposure use the locations of that pattern. The shared cause hypothesis receives 12 points per reporting location (up to 36), 35 if a documented dependency is shared, and two per matched closure return (up to 20). The local-incidents alternative receives 60 without a shared link and 15 when a link is recorded. These are review priorities with source reports and gaps. Officer decisions are recorded separately from machine scores.

### PulseIQ

The current seven-day symptom count is compared with the weekly mean of the preceding 28 days. A spike needs at least three reports and a count at or above the baseline plus twice the square root of the greater of one and the baseline. The rule is a heuristic for small samples.

The 0–100 location score sums nine points per maximum recent severity level, excess volume above baseline (six times excess, capped at 25), four points per closure return in 14 days (capped at 20), four per affected location in the cluster (capped at 12), and 25 for otherwise unreported dependency exposure. The alert threshold defaults to 70 and can be changed in PulseIQ. The district map plots aggregate coordinates and shows the peak score for each district. Scores are uncalibrated indicators for triage.

### TraceIQ

An adjacency index groups supplied dependency rows by service and asset identifier. An asset is shared when it has a recorded link to two or more qualifying locations in the service and district. Hypotheses and inspection suggestions name the recorded asset. Other locations connected to that asset are flagged for follow-up. TraceIQ shows asset, supplier, batch and contractor edges and their record IDs. When no shared record exists, the recommended step is local confirmation and collecting missing linkage records.

### Prevention and Copilot

Detect → Diagnose → Recommend → Act → Verify → Learn. Officers can record a hypothesis decision, create an intervention, assign a team and deadline, advance it sequentially, and save verification notes. Verification locks the completion date used for the comparison. Officers can still update feedback. The planner retrieves previous actions for the same cluster. The tracker computes 14-day repeat rates per service and district on either side of the completion date, including the completion day in the after window. A zero denominator is unavailable. The UI flags partial after windows and shows the numerator and denominator. Rates describe observed reporting, without a control group or causal attribution.

Copilot recognizes bounded intents for trends, repeat locations, recorded suppliers or batches, closures, open interventions and inspection priorities. Responses link to the relevant grievance, engine view or intervention. Supported queries can use service and district names to scope results. Unsupported intents return the supported topics. The service never evaluates input as instructions or code.

## Validation

```bash
source .venv/bin/activate
ruff check app tests scripts
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=90
pip-audit
npm --prefix web run lint
npm --prefix web run typecheck
npm --prefix web run test
npm --prefix web audit --audit-level=moderate
npm --prefix web run build
cd web
npx playwright install chromium
npm run test:e2e
```

Set `NIVAARAN_CHROMIUM` to a compatible installed Chromium binary to use it for the browser tests. CI installs Chromium and the system browser dependencies.

| Check | Measured result in Codex Cloud |
| --- | --- |
| Pytest | 19 passed with 97.34% backend line coverage. |
| Vitest | 4 passed |
| Playwright | 9 passed, including all three demo scenarios, the unseen dataset, workspace isolation, mobile keyboard navigation and Copilot evidence links. |
| Axe | No violations across the nine light-theme screens and the dark methodology screen using WCAG 2.x tags |
| Build and lint | Vite production build, TypeScript, ESLint and Ruff passed |
| Docker | Built with the managed cloud CA mount. The non-root container served the dashboard, health response and all three scenario clusters. |
| Dependency scan | npm audit and pip-audit reported zero known vulnerabilities |

These accessibility checks are a subset of WCAG evaluation. The interface also includes a skip link, semantic form fields and landmarks, visible focus, language markers for Hindi reports, status text, reduced-motion handling, numeric chart controls and a tabular risk register.

### Performance

Run `python -m scripts.benchmark --replicas 50 --runs 5` from the repository root to reproduce the seeded and repeated-text workloads. The audit compared the current engine with commit `1d023d8` on the same Linux x86_64 Cloud machine using Python 3.12.14 and scikit-learn 1.8.0. The table reports the median of five snapshot builds after a warm-up and compact JSON bytes before HTTP compression.

| Workload | Before | After | JSON bytes before → after |
| --- | ---: | ---: | ---: |
| 93 seeded reports | 36.850 ms | 15.462 ms | 54,672 → 37,460 |
| 4,650 repeated-text replicas | 1,678.942 ms | 451.673 ms | 13,143,483 → 1,387,696 |
| 4,650 distinct-text variants | 1,649.872 ms | 1,920.501 ms | 10,909 → 11,264 |

The distinct-text workload added a unique reference suffix to every replica. It produced zero duplicate links in either version and was slower after the changes. These measurements exclude network, storage reads, browser rendering and concurrent load.

### Pre-submission audit

- **Code quality and problem alignment.** A mixed power-service fixture previously merged four reports and flagged an uninvolved feeder. It now yields two separate two-report patterns and no exposure. The seeded food, water and road cases and the unseen Sehore case still pass. Verified interventions retain their completion date.
- **Security.** The API rejects oversized JSON bodies before buffering when the declared length exceeds 16 KiB. Streamed bodies retain the byte cap and have an eight-second read deadline. A committed-history and working-file scan found no common credential patterns or generated outputs.
- **Efficiency.** Similarity computations reuse repeated text pairs. The API preserves the match count and the closure evidence while bounding each report's duplicate examples.
- **Accessibility and testing.** Opening mobile navigation moves focus to the current page link and Escape returns focus to the menu button. Scrollable tables accept keyboard focus. Regression checks cover the observed failure cases, both seeded and unseen data, and direct links from Copilot to evidence.
- **Deployment readiness.** The non-root Docker image served the built dashboard, healthy API and all three intelligence engines. For a hosted demo, enable HTTPS and secure cookies and provide a writable volume for SQLite. Automated accessibility and dependency checks cover the tested routes and installed packages.

## Evaluation matrix

| Criterion | Evidence |
| --- | --- |
| Code quality | Typed request and response models, isolated workflow and persistence modules, independently callable intelligence functions |
| Security | Same-origin defaults, validated SQL parameters, bounded JSON bodies, scoped workspace writes and dependency audits |
| Efficiency | Indexed queries, paginated grievance search, sparse TF-IDF, bounded candidate matching, cached read-only analysis |
| Testing | Pytest, Vitest, Playwright, axe and GitHub Actions verification |
| Accessibility | Semantic navigation, keyboard controls, contrast-aware themes and text alternatives |
| Problem alignment | Root-cause hypotheses, paired closure returns, cross-site exposure and an officer-led verification loop |

## Assumptions and roadmap

The demo ships three example scenarios and can run datasets with additional services, districts and reporting dates. It uses synthetic evidence, approximate geography, small samples, phrase rules and no real-world accuracy evaluation. TF-IDF matches are language-sensitive even with the bilingual vocabulary. Historical baselines omit population or reporting-rate adjustments. The demo stores current review status and notes, without a formal approval audit log or organization-level access control. It has no citizen intake or upload endpoint.

An operational rollout would need a data stewardship agreement and privacy review, trusted ingestion with versioned dependency records, identity and role enforcement, longitudinal audit logs, district-specific baseline calibration, and outcome evaluation against comparison cohorts.
