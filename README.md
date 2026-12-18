<div align="center">

# Relay · AI Recruiter

**One résumé, nine roles and a hiring decision made by people.**

[![Verify](https://github.com/Tejas-c-0/Ai-Recruiter/actions/workflows/check.yml/badge.svg?branch=codex%2Fscreening)](https://github.com/Tejas-c-0/Ai-Recruiter/actions/workflows/check.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-163d38)
![React](https://img.shields.io/badge/React-19-137064)
![FastAPI](https://img.shields.io/badge/API-FastAPI-137064)

[How it works](#how-it-works) · [Quick start](#quick-start) · [Live grading](#live-grading) · [Email invitations](#email-invitations) · [Engineering guide](docs/engineering.md)

</div>

![Relay candidate portal with résumé comparison and private application access](docs/images/portal.png)

Relay lets applicants compare a PDF or DOCX against open roles before choosing where to apply. Recruiters can screen files in batches, inspect the evidence behind a score, handle review requests and invite candidates to a live interview.

> [!IMPORTANT]
> This is a pilot. Use synthetic applicants while evaluating it. The default offline mode simulates grading. Even a live model can miss evidence or give inconsistent scores. Review the original answers before making decisions.

## How it works

```mermaid
flowchart LR
    A["Compare 9 roles"] --> B["1 · Résumé"]
    B -->|65+| C["2 · Technical test"]
    C -->|70+| D["3 · AI interview"]
    D -->|75+| E["Recruiter review"]
    E --> F["4 · Live interview"]
    F --> G["Human decision"]
    classDef human fill:#dff3cc,stroke:#487732,color:#173b30
    class E,F,G human
```

Thresholds are configurable. Candidates can request a human review after rejection. Staff can override a result with a recorded reason. Round four is optional.

| Stage | What happens | What the hiring team sees |
| --- | --- | --- |
| Résumé | Compare skills, experience, projects and education with a role | Matched skills, gaps and point breakdown |
| Technical test | Answer randomized questions under a deadline. Docker adds Python test cases | Answer key, response, rubric and grade rationale |
| AI interview | Answer five role-specific topics with follow-ups when evidence is thin | Transcript, six dimension scores and model summary |
| Live interview | Confirm a time, request a change or save a calendar event | Attendance response, email status and private feedback |

### A real walkthrough with a synthetic applicant

The example below used a local Qwen model for a QA Automation Engineer application. The technical score was **85/100**. The interview averaged **71/100** across six answers. A reviewer overrode the interview cutoff to exercise the scheduling flow.

![Technical grade, model explanation and interview dimensions for the synthetic QA application](docs/images/report.png)

The model said the answer omitted logs, although the applicant had mentioned network logs. Open **Check the grade against the submission** to compare a claim like this with the answer and rubric.

![Candidate invitation with date in IST and controls to confirm, request another time or save an event](docs/images/meeting.png)

### Available roles

| Software development | Data and AI | Quality and infrastructure |
| --- | --- | --- |
| Software Engineer | Data Analyst | QA Automation Engineer |
| Frontend Developer | Data Engineer | DevOps Engineer |
| Backend Developer | AI / ML Engineer | |
| Mobile App Developer | | |

Each profile in [roles.json](roles.json) connects to assessment questions, a coding exercise and a [role prompt](prompts).

## Quick start

Install Python 3.12 and Node.js LTS with npm. Run these commands from a terminal.

```sh
git clone --branch codex/screening https://github.com/Tejas-c-0/Ai-Recruiter.git
cd Ai-Recruiter
python start.py --local
```

Open [the app](http://127.0.0.1:8000) or [interactive API docs](http://127.0.0.1:8000/docs). The launcher creates a private `.env` on first run and keeps local dependencies and SQLite data under `.local/`. Use `STAFF_KEY` from `.env` to open **Recruiter**. Keep both keys and application codes private.

1. Create a DOCX with the following synthetic text. Put each line in a separate paragraph.

   ```text
   Relay Example QA
   Built regression tests using Selenium Playwright pytest JavaScript Python Postman SQL
   QA engineer experience with pytest
   BTech
   ```

2. Upload it, grant consent and select **Compare all roles**. Choose QA Automation Engineer and submit.
3. Save the private access code. It lets you return, request review or delete the application.
4. In **Recruiter**, select **All stages** to find an application before it is recommended.

| Launch option | Storage | Assessment |
| --- | --- | --- |
| `python start.py --local` | SQLite | Multiple choice 50 points, written 50. No code execution |
| `python start.py --docker` | PostgreSQL, Redis and Celery | Multiple choice 30, written 30, sandboxed Python 40 |

Plain `python start.py` uses Docker when its CLI is available. Read the [Docker isolation notes](docs/engineering.md#docker-and-storage) before running the judge.

## Live grading

Start Ollama and make sure `ollama list` shows your chosen model. If needed, run `ollama pull qwen2.5:3b`. Edit the existing entries in `.env` and restart Relay.

```dotenv
PROVIDER=ollama
MODEL=qwen2.5:3b
QUESTION_SOURCE=bank
```

**Recruiter → Test AI grader** submits a synthetic answer and checks the returned score and explanation. With this configuration, Relay uses the question bank and sends written answers and interview turns to the local model. Setting `QUESTION_SOURCE=model` enables generated technical prompts. Validate generated questions before use.

The report records the provider, model and prompt version. A failed model call returns an error instead of a simulated score. Other supported providers include OpenAI, Anthropic and OpenAI-compatible endpoints. See [provider settings](docs/engineering.md#providers).

## Email invitations

Open **Recommended**, choose a candidate and select **Schedule live interview**. Enter the time in IST, duration and meeting link or address. Verify the recipient before publishing. A blank recipient keeps the invitation in the portal.

- **Preview** is the default. Download the email and calendar attachment as an `.eml` file. No mail leaves the app.
- **SMTP** sends the invitation when staff publish or replace a time. The message includes an `.ics` calendar event. Private application codes and assessment results stay out of the email.
- **Delivery status** distinguishes a preview, a failed attempt and acceptance by the mail server. Acceptance does not guarantee inbox delivery. Review failures before using **Send again**.

Set the [SMTP variables](docs/engineering.md#email-setup) in the private `.env` and restart. The app does not create video calls or synchronize external calendars.

## Engineering

[Architecture and API](docs/engineering.md#architecture) · [Testing and calibration](docs/engineering.md#tests-and-training) · [Privacy and deployment](docs/engineering.md#privacy-and-operations)

The repository includes automated tests, a 10,000-file synthetic intake benchmark, an offline calibration experiment and an independent group-distribution audit. Production deployment still requires identity controls, model validation and representative load testing.
