# Relay · AI Recruiter

A hiring pilot for nine roles spanning software, data and infrastructure. Compare a résumé
against every role **before applying**, then choose where to send it. Recruiters
see recommendations first and can inspect, override and record a human decision.

**Use synthetic data for evaluation.** The default offline mode uses practice
questions, keyword counts for written answers and answer length for interview
rubrics. It cannot evaluate suitability. There is no independently validated
hiring model in this repository.

## Start without Docker

Install Python 3.12 and Node.js LTS with npm. From the checkout run
`python start.py --local`. The first launch downloads dependencies and builds
the interface. Open [Relay](http://127.0.0.1:8000). The recruiter password is
STAFF_KEY in the generated .env. Keep that file private. Ctrl+C stops the server.

Plain `python start.py` automatically selects this mode if the Docker CLI is
missing. This local demo uses .local/practice.db, synchronous screening, and
offline questions. It ignores remote model settings. The two-question test
allocates 50 points each to multiple choice and written answers. Code execution
is disabled. Expired records are purged at startup. Use only synthetic data.
Docker and local mode have separate databases.

## Start with Docker

Install Python 3.12 and Docker with Compose v2 on an isolated development host
using Linux containers. The judge mounts the local Docker socket, which grants
the judge service control of the Docker host. Use a dedicated disposable machine
without sensitive data. Never expose the development stack publicly.

```sh
git clone -b codex/screening https://github.com/Tejas-c-0/Ai-Recruiter.git
cd Ai-Recruiter
python start.py --docker
```

The launcher generates a private .env once from .env.example and starts Compose.
Keep DATA_KEY backed up securely. Losing it makes stored payloads unreadable.
Open [Relay](http://127.0.0.1:8000) and [API docs](http://127.0.0.1:8000/docs).
Use STAFF_KEY from .env on the recruiter tab. Stop with Ctrl+C. PostgreSQL data
persists in the data volume. Use a fresh database for this initial schema.

1. Upload a text PDF or DOCX, grant consent, then choose **Compare all roles**.
   The comparison returns scores without creating a record. Select a match
   and submit. Save the private ID.token to return, request review or erase data.
2. For a practice run, use a DOCX with a name on line one, followed by
   “Built SQL dashboards with Excel Power BI Tableau Python pandas statistics”
   and “BTech SQL analyst experience”. Choose Data Analyst. The timer starts
   when the candidate selects Start test. Implement solve(x) in Python.
3. Recruiters can import multiple files after confirming consent. The UI batches
   25 per request. Secure the downloaded invitation JSON and deliver only each
   person's own ID.token privately. No email is sent. Check the **review**
   filter for appeals. Open a row to inspect evidence, interview turns, scores,
   switch timestamps and history. Staff decisions require a reason.
4. Use a single stage for meaningful comparisons. The score column ranks by
   latest completed round, with ID as tie breaker. CSV, XLSX and PDF export the
   filtered list. Print individual expanded reports from the browser. PDF list
   text is Latin-1 only, so prefer XLSX for multilingual names.

## Roles and live interviews

Reverse matching compares each résumé with Software Engineer, AI / ML Engineer,
Data Analyst, Frontend Developer, Backend Developer, DevOps Engineer,
QA Automation Engineer, Data Engineer and Mobile App Developer. Each role has
a practice bank, a Python exercise for the Docker judge and a model prompt.

The optional fourth round keeps the original recommendation and manual decisions.

1. Open **Recruiter → Recommended**, select an applicant and publish an invitation.
   Enter a future date and time in India Standard Time, duration and meeting link
   or location. The meeting must finish before the application expires.
2. Applicants return with their private access code and refresh to see the invitation.
   They can confirm, download an ICS calendar event or request another time.
   Relay does not send email, create video calls or synchronize calendar changes.
   Replace any previously imported event manually after a time change.
3. Under **Live interviews**, review responses and publish replacement slots.
   Each replacement requires a fresh response. After the meeting starts, staff can
   record a private 1–5 rating and evidence, then move the applicant to **Finalists**.
   Staff decide whether to hire or decline. Decision reasons are candidate-visible.
   Feedback remains private and separate from automated scores and calibration labels.

## Architecture

```mermaid
flowchart LR
  A[React portals] --> B[FastAPI]
  B --> C[(PostgreSQL)]
  B --> D[Redis IDs]
  D --> E[Celery screening]
  E --> C
  F[Celery Beat] --> D
  B --> G[Structured model adapter]
  B --> H[Dedicated Redis encrypted code]
  H --> I[Judge worker]
  I --> J[Disposable Python containers]
  C --> K[Staff label export]
  K --> L[Offline logistic regression]
```

| Route | Purpose |
| --- | --- |
| GET /api/config | Roles, thresholds, retention and provider |
| POST /api/match | Multipart file and consent |
| POST /api/apply | Multipart files, role, consent. Staff bearer for bulk |
| GET or POST /api/me/{id} | X-Token header. Status, start, switch, submit, answer, confirm, reschedule, review, delete |
| GET /api/staff | Bearer STAFF_KEY. role, stage, minimum, offset, format |
| GET or POST /api/staff/{id} | Report or decision with reason |
| POST /api/staff/{id}/panel | Publish a time with UTC offset, duration in minutes and location |
| POST /api/staff/{id}/feedback | Save slot, rating and private notes, then advance to finalist |

### Scoring and configuration

Edit .env then restart. Edit roles.json and rebuild to change roles. Reuse a
task key or add a question bank entry, coding fixture and prompts file.
Prompts use prompts/v1.txt plus a role variant. Outputs must pass Pydantic validation.

* Résumé gate **65**. Default skill coverage accounts for 55 points and keyword
  overlap uses the same ratio for another 10. Relevant project and experience
  lines add 15 each, detected degree evidence adds 5. Set EMBED_MODEL to
  BAAI/bge-small-en-v1.5 to move 15 skill points to FastEmbed similarity between
  skill evidence and role requirements. Allow model download on first use.
  Names and photos are excluded by design. The parser assumes a first-line name,
  relies on English patterns and cannot OCR scans. Validate unusual formats manually.
* Test gate **70**. One randomized MCQ (30), written response (30) and Python
  exercise (40). Model questions use reported years for fresher, mid (2+) or
  senior (5+) difficulty. Coding uses fixed role fixtures. Server checks the
  deadline at submission. Switch events are advisory. The judge enforces network,
  filesystem, CPU, memory, PID, output and time limits per case.
* Interview gate **75**. Average of turn scores across five topics and up to
  one follow-up per topic. Dimensions cover communication, clarity, depth,
  consistency with supplied evidence, problem solving and collaboration.
  Recommendations enter the hiring queue. Only staff can mark hired or declined.
* Set RESUME_PASS, TEST_PASS, INTERVIEW_PASS and MINUTES to tune gates and duration.
  Set PROVIDER to openai, anthropic or local with MODEL and MODEL_KEY. For local,
  set MODEL_URL to a reachable OpenAI-compatible base ending in /v1 that supports
  JSON mode. No provider credentials are included. Validate model outputs and
  data handling before use. Regex masking cannot guarantee removal of all
  identifiers or sensitive details from free text.

### Privacy and operations

Application payloads, raw documents and event details use Fernet encryption.
Random IDs, access token digests, timestamps, roles, current scores, review flags
and stages are queryable metadata. Restrict access to the database, logs,
brokers, exports, backups and keys. Every ten minutes Beat schedules cleanup
after RETENTION_DAYS (default 90) and requeues stalled intake. Deletion removes
the application and history from the live database. Exports, backups and
provider copies require separate controls. Review consent wording, retention,
processor terms and India DPDP obligations with qualified counsel before launch.

### Tests and training

Use a clean virtual environment from the repository root.

```sh
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
ruff check api tests ml start.py
python -m pytest -q
python -m tests.load
python ml/train.py
```

The 10k test submits the same synthetic PDF in batches via FastAPI TestClient,
encrypts each record and checks all 10,000 reached the test stage. A Windows
run took 117 seconds with synchronous screening and SQLite synchronous writes
disabled. This is a regression benchmark, not a production capacity estimate.
CI also runs real Docker cases and a Compose smoke test against a fresh stack.

The default training command generates 500 synthetic samples, holds out 25%
and reports precision, recall, F1 and ROC AUC. To evaluate human labels, choose
all stages, export Labels, then run `python ml/train.py relay.csv`. Include both
outcomes and enough independent examples. Models are saved beside inputs and
never activated automatically. Inspect selection bias and validate across roles
and time before considering any deployment. Run `python ml/bias.py audit.csv`
on an independently governed CSV with group and score columns. Groups under 10
are suppressed. Never infer group membership from résumés.

### Before production

Replace shared credentials with staff SSO, permissions and named audit actors.
Add TLS, rate and upload limits, malware scanning, migrations, backup erasure,
monitoring and stronger isolation on a remote judge host. Validate score quality,
redaction, accessibility, error recovery, question banks and adverse outcomes
with reviewers. Stress test concurrent realistic files, model requests and
queue saturation on target hardware. Voice and email are optional future work.
