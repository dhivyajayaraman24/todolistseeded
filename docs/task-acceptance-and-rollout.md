# Task Acceptance And Rollout Checklist

This checklist is the functional acceptance and manual rollout record for
FEAT-001. Keep it separate from deployment, warm timing, KPI, monitoring, and
recovery evidence unless a step explicitly says to reference that evidence.

Do not put production credentials, session cookies, database URLs, or secret
values in this document. Record only environment names, dates, initials, and
evidence locations.

## Evidence Boundaries

Use separate evidence packets for:

| Evidence packet | Purpose | Owner |
|---|---|---|
| Functional acceptance | Prove the task workflow works with known sample data | Acceptance tester |
| Warm timing | Record browser-visible elapsed times in Render test | Acceptance tester |
| KPI comparison | Compare the new list against the current tracker | Task user and observer |
| Monitoring and recovery | Prove restore, reachability alerts, and backup alerts | Deployment administrator |
| Production handoff | Confirm Open-only manual re-entry and user ownership | Task user |

Functional acceptance may reference the other packets by date or storage
location, but it must not claim warm timing, KPI, monitoring, or recovery
results that were not actually executed by the responsible operator.

## Acceptance Environment Setup

Provision a separate Render acceptance test service and Render managed
PostgreSQL database before any production rollout work. The acceptance service
must use its own URL, database, secrets, account credentials, deploy history,
and administrator access. Do not copy production data into acceptance.

Set up the sample account independently from application credential seeding:

1. Apply migrations to the acceptance database.
2. Create or reset the sample account through the administrator-controlled
   account process for that environment.
3. Sign in to the acceptance URL with the sample account.
4. Clear any existing sample task state, or use the approved environment reset
   process, before each independent acceptance run.
5. Create the sample tasks through the visible task workflow or the protected
   task API after signing in. Do not bundle these titles into frontend code,
   backend startup, migrations, or account credential seed commands.

Create tasks in this order so newest-first sorting is known:

| Step | Title | Final status | Expected section order |
|---|---|---|---|
| 1 | Reply to the wholesale inquiry | Done | Done item 2 |
| 2 | Reconcile last week's receipts | Done | Done item 1 |
| 3 | Restock shipping labels | Open | Open item 3 |
| 4 | Confirm Friday's supplier delivery | Open | Open item 2 |
| 5 | Send April invoices | Open | Open item 1 |

If using the API instead of the visible workflow, authenticate through
`POST /api/session`, create each task through `POST /api/tasks`, and then set
the two Done tasks through `PUT /api/tasks/{task_id}/status`. Use unique
`creation_request_id` values for each creation attempt and preserve the
creation order shown above.

Acceptance is ready when the signed-in task page shows:

- Open, newest-first: Send April invoices; Confirm Friday's supplier delivery;
  Restock shipping labels.
- Done, newest-first: Reconcile last week's receipts; Reply to the wholesale
  inquiry.

## Functional Acceptance Run

Run these checks in the Render acceptance environment with the sample account:

1. Sign in and confirm the task list opens directly after authentication.
2. Confirm the Open section is above Done.
3. Confirm all five known sample titles are present exactly once and in the
   expected sections.
4. Add a new nonblank test task and confirm it appears at the top of Open after
   the save is visibly confirmed.
5. Submit a blank or whitespace-only title and confirm inline title feedback is
   shown and no task is created.
6. Complete an Open task and confirm it moves to Done only after the save is
   visibly confirmed.
7. Reopen a Done task and confirm it moves to Open only after the save is
   visibly confirmed.
8. Close and reopen the intended browser profile, sign in again if prompted,
   and confirm the saved list still shows the expected titles, statuses, and
   ordering.

If the browser keeps the session after restart, follow the session-restore
resolution recorded in `docs/deployment-and-recovery.md` before launch. Either
configure the intended browser profile to discard session cookies on exit or
record the explicit product and security decision that accepts the behavior.

Before another independent acceptance run, restore the known five-title sample
state above. Do not reuse mutated acceptance data when a clean run is required.

## Warm Timing Record

Measure warm browser-visible timing separately from functional acceptance. Use
the intended device, intended browser profile, Render acceptance service, and
the representative fixture size agreed under ARC-OQ-005.

Record these elapsed times from user action to visible confirmation:

| Interaction | Start event | Stop event |
|---|---|---|
| Sign-in load | Submit valid credentials | Task list is visible |
| Add task | Submit the title | Saved task is visible in Open |
| Complete task | Select the completion control | Task is visible in Done |
| Reopen task | Select the reopen control | Task is visible in Open |

Use the same sample titles and statuses for repeat timing runs unless ARC-OQ-005
selects a larger representative fixture. Keep timing notes separate from the
functional pass/fail record.

## KPI Comparison

Measure KPI-001 separately from warm timing and functional acceptance. Prepare
the same comparison titles and statuses in both trackers, with a known Open set
and a fixed test order.

For each tracker, record:

- Tracker name and environment or URL.
- Intended user.
- Test order.
- Known Open set before timing begins.
- Elapsed time for the user to identify all Open tasks.
- Open titles reported by the user.
- Missed Open titles, if any.
- Extra titles incorrectly reported as Open, if any.

The new list satisfies the KPI only when the intended user identifies every
known Open task faster than in the current tracker and misses no Open tasks.
Interpret timing alongside the test order because a second attempt may be
faster due to familiarity with the titles.

## Isolated Recovery And Alert Verification

Run recovery and alert verification in acceptance test only, or document that
it remains unexecuted. Do not claim operator-run evidence before the deployment
administrator actually performs the steps.

Before the drill:

1. Restore the known acceptance task state.
2. Record the task counts by status and the current timestamp.
3. Clear active browser sessions.
4. Reapply or verify restricted audit expiry.
5. Record the latest recoverable backup point and its age.

During the drill, measure the time from detection through authenticated read
and authenticated write:

1. Detect or simulate database loss.
2. Restore the database or connect the service to the restored database.
3. Revoke restored sessions before traffic is re-enabled.
4. Reapply audit expiry.
5. Sign in and perform an authenticated task-list read.
6. Add, complete, or reopen a task and confirm an authenticated write.
7. Record recovery point age, estimated data loss, detection time,
   authenticated read time, authenticated write time, and total elapsed time.

Also verify the foundation runbook alert paths:

- Service unreachability or failed health check alerts the deployment
  administrator.
- Stale backup or backup point older than one day alerts the deployment
  administrator.

Store this evidence with deployment and recovery records, not with the
functional acceptance packet.

## Production Open-Only Re-Entry

Production migration is manual and limited to Open work.

Before switching:

1. Confirm the production account owner and the support or handoff needs.
2. Sign in to the current tracker and identify the current Open titles.
3. Sign in to the production account.
4. Manually enter only the Open titles into production.
5. Do not enter Done comparison tasks or completed historical tasks into
   production.
6. Compare the production Open section against the current tracker Open set.
7. Resolve omissions before the user switches to the new list.
8. Give the user the handoff instructions for signing in, adding tasks,
   completing tasks, reopening tasks, and contacting the administrator for
   account reset or service issues.

Record the final reconciliation:

| Item | Record |
|---|---|
| Current tracker Open count | |
| Production Open count | |
| Titles compared by | |
| Omissions found | |
| Omissions resolved by | |
| User accepted handoff | |
| Switch date/time | |

The Done sample titles used for acceptance and KPI comparison must remain out
of production unless the user later creates new Open work with those titles.
