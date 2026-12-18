# Relay · Interview & Screening

## Build plan

1. Encrypted application records and an append-only decision history.
2. Parse once and compare against one or all job profiles.
3. Timed assessments followed by structured interviews.
4. Offline calibration and disparity analysis.
5. Candidate and recruiter workspaces, integration and capacity checks.

React → FastAPI → PostgreSQL. Redis carries application IDs to Celery.
A separate Docker worker handles untrusted submissions. Only job evidence goes to
model providers. Recruiters own final dispositions.
