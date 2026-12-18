# Deployment And Recovery Controls

This document is the administrator release evidence for FEAT-001. Keep it
separate from functional Gherkin and user acceptance notes. It records the
operational controls that must be configured, verified, and retained before
production traffic is enabled.

Functional acceptance setup, representative sample titles, warm timing, KPI
comparison, and Open-only production handoff are recorded in
`docs/task-acceptance-and-rollout.md`. Keep those records separate from the
administrator release evidence in this document.

## Environment Model

Provision exactly two deployed Render environments:

| Environment | Render web service | Render database | Account data | Purpose |
|---|---|---|---|---|
| Acceptance test | One same-origin HTTPS web service | One managed PostgreSQL database | Sample account and sample tasks only | Release, recovery, alert, and browser verification |
| Production | One same-origin HTTPS web service | One managed PostgreSQL database | The real single account and manually entered open tasks | Live task tracking |

Each environment must have its own:

- Render account access or project scope.
- Web service name, URL, and deploy history.
- Managed PostgreSQL database and connection string.
- Application secrets, account credentials, and session signing material.
- Administrator account or access group for operational actions.

Do not copy production data into acceptance. Acceptance data must contain only
representative sample tasks and sample credentials. Store all secrets in Render
environment configuration or the selected password manager, never in source,
release notes, screenshots, issue logs, or chat transcripts.

## Required Configuration

For each Render web service:

1. Build backend dependencies.
2. Build frontend assets with `npm run build` from `frontend/`.
3. Start FastAPI from `backend/` with `uvicorn api.main:app`.
4. Set the environment-specific `DATABASE_URL` for Render managed PostgreSQL.
5. Apply all migrations before routing user traffic.
6. Configure backend secrets independently for that environment.
7. Keep preview credential display disabled outside isolated local preview.
8. Require HTTPS for browser traffic.

For each database:

1. Verify PostgreSQL connections use TLS. Runtime configuration must require
   TLS for production-like environments.
2. Verify encryption at rest for live database storage.
3. Verify encryption at rest for backups or snapshots.
4. Record the selected plan, PostgreSQL major version, backup retention,
   restore method, and backup freshness signal.

The default provider backup retention is acceptable only after the administrator
demonstrates that it satisfies both recovery objectives:

- No more than one day of saved-task data loss.
- Restore to authenticated read/write service within one business day of
  detecting database loss.

The selected plan must also be compatible with restricted audit retention.
Application audit records are retained for 30 days in the active store; restored
data must have audit expiry reapplied before traffic is re-enabled.

## Provisioning And Reset Procedure

Provisioning:

1. Deploy the acceptance service and database first.
2. Apply migrations in acceptance.
3. Create or reset the sample account for acceptance. Create the sample Open
   and Done tasks through the task workflow or protected task API, using the
   known ordering in `docs/task-acceptance-and-rollout.md`; do not bundle sample
   tasks into application credential seeding or production data.
4. Verify `/health` and `/api/health` return ready without exposing internal
   details.
5. Deploy the production service and database separately.
6. Apply migrations in production.
7. Provision the real single account through administrator-controlled tooling.
8. Confirm no public registration or credential display is available.

Password reset:

1. Use the administrator reset path or seed reset command designated for the
   environment.
2. Generate and deliver the new password through the approved secret handoff
   channel.
3. Revoke all existing sessions.
4. Record the reset event in the restricted audit trail.
5. Confirm the old password and old sessions no longer work.

Do not store passwords, session cookies, database URLs, or secret values in this
document. Record only where the secret is managed and who is allowed to access
it.

## Restore Drill

Run the full loss-to-authenticated-read/write drill once FEAT-001 is deployed in
acceptance test and before production rollout. The drill must use the same class
of Render database plan intended for production.

Drill setup:

1. Create a known acceptance state with a sample account, Open tasks, Done
   tasks, and at least one recent authentication audit event. Use the known
   sample task state from `docs/task-acceptance-and-rollout.md` when the drill
   supports release verification.
2. Record the current timestamp, latest known backup or recovery point, and task
   counts by status.
3. Simulate database loss or restore into a replacement acceptance database
   using the provider-supported procedure.

Drill execution:

1. Detect and timestamp the loss.
2. Restore the database.
3. Point the acceptance service to the restored database if replacement
   database URLs are used.
4. Apply pending migrations if required by the restore target.
5. Revoke restored sessions before re-enabling traffic.
6. Reapply audit expiry so records outside the 30-day active retention window
   are removed or made inaccessible.
7. Verify an authenticated read of the restored task list.
8. Verify an authenticated write by adding, completing, or reopening a sample
   task.
9. Record the restored state, latest recoverable point, estimated data loss, and
   elapsed time from detection to authenticated write.

Do not enable production traffic after a real restore until the restored service
has passed the session revocation, audit expiry, authenticated read, and
authenticated write checks.

## Monitoring And Notifications

Operational telemetry must be safe by design:

- Generate or propagate a request correlation ID for operational errors.
- Log safe error categories such as `auth_failed`, `validation_failed`,
  `database_unavailable`, `rate_limited`, and `unexpected_error`.
- Track aggregate latency and failure counts by route family or status class.
- Do not log request bodies, response bodies, task titles, task activity,
  passwords, cookies, session identifiers, database URLs, or secrets.
- Keep account audit events separate from operational logs.

Notify the deployment administrator when either condition occurs:

1. The production service is unreachable or `/health` fails.
2. The latest recoverable backup point is older than one day.

Exercise both notification paths in acceptance before rollout:

1. Force or simulate an unreachable health check and confirm the administrator
   receives the alert.
2. Force or simulate an old backup freshness signal and confirm the
   administrator receives the alert.
3. Record detection time, delivery time, delivery channel, recipient, and
   operator response.

The following operational choices remain unresolved and must be tracked instead
of silently chosen:

| Choice | Owner | Required evidence |
|---|---|---|
| Monitoring provider | Deployment administrator | Tool name, access owner, and production project |
| Health probe cadence | Deployment administrator | Probe interval and timeout |
| Backup freshness cadence | Deployment administrator | Check interval and freshness source |
| Administrator contact | Small-business owner | Primary and backup contact paths |
| Operational log retention | Deployment administrator | Retention duration and access restrictions |

## Browser Restart Verification

The session cookie is intentionally nonpersistent. Before release, verify the
actual intended browser and profile as part of acceptance on the intended
device:

1. Sign in to the acceptance environment.
2. Confirm the task list is visible.
3. Close and restart the browser using the user's normal restart behavior.
4. Reopen the acceptance URL.
5. Confirm whether the browser discarded the session cookie.

If browser session restore keeps session cookies, either configure the intended
browser/profile to discard them on exit or record the explicit product and
security decision that accepts the behavior. Keep this evidence with operational
release records and reference the resolution from the functional saved-list
check in `docs/task-acceptance-and-rollout.md`.

## BuildIQ And Release Evidence

Before administrator approval, keep evidence for these BuildIQ checks:

- Frontend dependency install and production build.
- Backend dependency install and application import/start.
- BuildIQ readiness checks for `/api/health`.
- Lint checks configured for React and FastAPI.
- Unit tests configured for Jest and pytest.
- Security scans configured for Semgrep and Bandit.

Store operational and security evidence separately from functional acceptance
Gherkin. Functional Gherkin should prove user behavior. This document and the
administrator release record should prove deployment isolation, secrets handling,
TLS/encryption verification, restore capability, notification delivery, logging
safety, and browser restart behavior.

Do not mix warm browser timing, KPI comparison, or production Open-only
re-entry records into the BuildIQ evidence packet. Those belong in the
acceptance and rollout checklist.

## Release Checklist

- Acceptance and production use separate Render web services.
- Acceptance and production use separate PostgreSQL databases.
- Acceptance contains only sample data.
- Acceptance sample Open and Done tasks are created through the task workflow or
  protected API, with known creation order, independent of credential seeding.
- Production account credentials are provisioned through the administrator path.
- Production receives only manually re-entered Open titles after reconciliation
  with the current tracker; Done comparison tasks stay out of production.
- Migrations are applied in both environments.
- Backend secrets are configured separately per environment.
- HTTPS is enabled for public traffic.
- Database TLS is verified.
- Database and backup encryption at rest are verified.
- Backup retention and restore capability meet the one-day loss and
  one-business-day restore objectives.
- Restored sessions are revoked before traffic is re-enabled.
- Audit expiry is reapplied after restore.
- Health and backup freshness alert paths are tested in acceptance.
- Safe logging and aggregate metrics omit bodies, titles, task activity, and
  secrets.
- Monitoring provider, cadence, contact, and log retention decisions are
  recorded.
- Intended browser restart behavior is verified.
- BuildIQ checks are captured separately from functional Gherkin.
- Functional acceptance, warm timing, KPI comparison, recovery drill evidence,
  alert evidence, and production handoff are stored in their separate packets.
