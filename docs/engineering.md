# Engineering guide

[Back to Relay](../README.md)

## Architecture

```mermaid
flowchart TD
  UI[React portals] --> API[FastAPI]
  API --> DB[(PostgreSQL or SQLite)]
  API --> AI[Validated model responses]
  API --> SMTP[TLS email or local preview]
  API --> R[Screening queue]
  R --> W[Celery workers]
  W --> DB
  B[Celery Beat] --> R
  API --> J[Separate Redis for encrypted submissions]
  J --> D[Judge worker]
  D --> C[Disposable Python containers]
  DB --> L[Staff label export]
  L --> M[Offline calibration]
```

Local mode runs screening synchronously and skips both queues and the coding judge.
The React build is served from the same origin. Routes are documented at [/docs](http://127.0.0.1:8000/docs).

| Route | Access and purpose |
| --- | --- |
| GET /api/config | Roles, provider, model, email mode, thresholds and retention |
| POST /api/match | Multipart file and consent for a temporary comparison |
| POST /api/apply | Multipart files, role and consent. Bulk intake requires staff authorization |
| GET or POST /api/me/{id} | Candidate `X-Token` header. Status, start, switch, submit, answer, confirm, reschedule, review and delete |
| GET /api/staff | Staff bearer token. Filter by role, stage, minimum, offset and format |
| GET or POST /api/staff/{id} | Report or human decision with a candidate-visible reason |
| POST /api/staff/check/grader | Verify a synthetic model response without using an applicant |
| POST /api/staff/{id}/panel | Publish a time with UTC offset, duration, location and optional recipient |
| GET /api/staff/{id}/invitation.eml | Download a private invitation with its calendar attachment |
| POST /api/staff/{id}/retry-email | Retry an eligible invitation by current slot ID |
| POST /api/staff/{id}/feedback | Save slot, 1–5 rating and private notes, then advance to finalist |

Use `Authorization: Bearer <STAFF_KEY>` on staff routes. Never expose credentials in a URL.

## Docker and storage

Run `python start.py --docker` on an isolated development machine with Linux containers and Compose v2. The judge mounts the Docker socket, which gives that service authority over the Docker host. Keep it away from sensitive systems. The submitted Python containers run unprivileged with no network, a read-only filesystem and resource limits.

Compose uses a persistent PostgreSQL volume. SQLite uses `.local/practice.db`. They have separate records. Keep the generated `DATA_KEY` backed up securely. Replacing the key makes old encrypted data unreadable. New environments create the initial schema automatically. Back up databases and plan migrations before upgrades.

## Providers

Edit the generated `.env`, then restart. Set `MODEL` to an available model name. Enabling a provider may send free text to an external service. Confirm data handling terms before collecting responses. Changing providers can require applicants to submit fresh consent.

| PROVIDER | Additional settings | Behavior |
| --- | --- | --- |
| `offline` | None | Simulated keyword and word-count grades for practice |
| `ollama` | MODEL, optional MODEL_URL | Native structured responses. Defaults to http://127.0.0.1:11434 |
| `local` | MODEL, MODEL_URL, optional MODEL_KEY | OpenAI-compatible chat endpoint with JSON mode. Use a base ending in /v1 |
| `openai` | MODEL, MODEL_KEY | Hosted chat completions |
| `anthropic` | MODEL, MODEL_KEY | Hosted Messages API |

In Docker, loopback points to the container itself. Configure a reachable Ollama base such as `http://host.docker.internal:11434` where supported. Never expose the model server to the public internet. Native Ollama uses the base without `/v1`.

`QUESTION_SOURCE=bank` keeps technical questions deterministic apart from sampling and order. Ollama uses the bank by default. Other live providers default to generation. Model scores and interview turns must pass structured validation. [Prompt v2](../prompts/v2.txt) is combined with a role-specific file. If a model returns a statement instead of an interview question, the interviewer uses the prepared topic. Invalid grades fail the request. Review the evidence before retrying.

## Email setup

Edit these entries in the private `.env`. Use your own server and approved sender. The addresses below are examples.

```dotenv
SMTP_HOST=smtp.example.org
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_FROM=hiring@example.org
SMTP_USER=hiring@example.org
SMTP_PASSWORD=
PUBLIC_URL=https://careers.example.org
```

Use the provider-issued credential for `SMTP_PASSWORD`. If the relay requires no authentication, leave both user and password blank. For implicit TLS, set `SMTP_SECURITY=ssl` and the provider's TLS port, commonly 465. Use an HTTPS portal URL accessible to candidates or leave `PUBLIC_URL` empty. Never commit `.env`.

- Keep `SMTP_HOST` blank for preview. Confirm the address, time, location and attached calendar file before enabling external mail.
- Scheduling saves the portal invitation first. A synchronous TLS send follows when configured. If the recipient is omitted in the API, one unambiguous résumé address is used. An explicit empty string disables mail.
- Rescheduling preserves the calendar UID and increments the sequence. Ask candidates to replace existing entries if their calendar does not apply the update. Changes require fresh confirmation.
- SMTP acceptance does not track bounces or opens. The retry endpoint rejects completed, already accepted, expired or superseded slots. A process crash can leave a pending attempt. Check mail server logs before resending. Add a durable outbox and reconciliation before high-volume deployment.
- Bulk imports download a private JSON receipt file. Share each candidate's own access code separately. Interview emails never contain the access token.

## Scoring and exports

| Gate | Default | Evidence |
| --- | --- | --- |
| RESUME_PASS | 65 | Skills 55, keyword coverage 10 using the same ratio, projects 15, experience 15, degree evidence 5 |
| TEST_PASS | 70 | Multiple choice and written answers, plus Python cases when the judge is available |
| INTERVIEW_PASS | 75 | Mean across turns, each scored on six equally weighted dimensions |

Set `MINUTES` for the test duration. The server checks the deadline on submission. Tab switches are advisory. Candidate experience bands are fresher, mid at two years and senior at five years. The résumé parser uses English patterns, assumes a first-line name and cannot OCR scanned files. In Compose, setting `EMBED_MODEL=BAAI/bge-small-en-v1.5` moves 15 skill points to FastEmbed similarity. The first use downloads the model. Local mode disables embeddings.

The dashboard ranks by latest completed score. Compare within a stage and role. Staff can import 25 files per request. CSV, Excel and PDF export the filtered list. Prefer Excel for multilingual names because the current PDF renderer uses Latin-1. The separate Labels export includes completed interviews with a final human disposition.

## Tests and training

Run from a clean Python 3.12 virtual environment at the project root.

```sh
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
ruff check api tests ml start.py
ruff format --check api tests ml start.py
python -m pytest -q
python -m tests.load
python ml/train.py
```

The mail suite uses a temporary TLS listener on loopback. No applicant mail or hosted credentials are needed. CI also runs Docker cases and a Compose smoke test. The optional browser regression requires Chrome and the Python Playwright package. Run `python -m tests.browser` after building the frontend.

The 10,000-file benchmark repeats one synthetic PDF through TestClient and checks each record reached the expected stage. An earlier Windows run took 117 seconds with synchronous screening and SQLite synchronous writes disabled. It does not establish concurrent production capacity.

Training generates 500 synthetic samples and holds out 25% for precision, recall, F1 and ROC AUC. Choose all stages before exporting human labels. Run `python ml/train.py relay.csv` on independent examples of both outcomes. Models stay offline. Inspect historical selection bias and validate across roles and time before deployment.

Run `python ml/bias.py audit.csv` on separately governed group and score columns. Groups under 10 are suppressed. Never infer demographics from résumés.

## Privacy and operations

Fernet encrypts documents, application payloads and event details. Random IDs, access token digests, timestamps, roles, current scores, review flags and stages are queryable metadata. Heuristic masking may miss identifying information. Restrict database, broker, log, key and export access.

Celery Beat schedules cleanup and stalled intake recovery every ten minutes. Local mode runs maintenance on startup. Expired applications are hidden after `RETENTION_DAYS`, default 90. Candidate deletion removes the application and history from the live database. Backups, downloaded mail, exports and external copies need their own controls.

### Before production

- Replace shared staff credentials with individual identities, role-based permissions and named audit actors.
- Add TLS at the edge, rate and upload controls, malware scanning, migrations, monitoring and isolated remote judging.
- Review notice, retention, provider terms and India DPDP obligations with qualified counsel.
- Validate grade reliability, fairness, redaction and accessibility with reviewers. Load test realistic document sizes, concurrent traffic, model latency and mail failures.
