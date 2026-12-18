# Architecture Requirements Document (ARD)

## Document Metadata

- **Product/Application:** Simple To-Do List
- **Version:** 1.0

---

## 1. Architecture Summary

Deploy one Render web service that serves the React application and FastAPI API from the same HTTPS origin. Managed PostgreSQL is the system of record. One preconfigured account can add title-only tasks, see Open above Done, mark tasks done, and reopen them. Sign-in and persistence support that single feature. Production and acceptance testing use separate Render services and databases. Recovery targets are no more than one day of lost changes and restoration within one business day of detecting database loss.

## 2. Architecture Drivers

- PRD-FR-001 and PRD-NFR-001 — One preconfigured account signs in directly to the list; every task read and write requires authentication.
- PRD-FR-002 — Show Open above Done on one page, including when either section is empty. Preserve newest-added-first ordering within each section.
- PRD-FR-003 and PRD-FR-004 — Add title-only tasks as Open, reject blank input with inline feedback, and change status without leaving the page.
- PRD-FR-005 — Retain committed tasks across browser sessions. On a failed save, keep the last confirmed list visible and allow a retry without duplicate creation or retyping.
- KPI-001 — The intended user identifies every open task faster than in the current tracker, with no open tasks missed.
- CON-001, CON-002, and CON-003 — One user, one browser device, one feature, no public registration, and no fixed launch deadline, budget cap, or product-mandated tool.

## 3. Architecture Principles

1. Keep the task workflow on one page and avoid additional services that are not needed for it.
2. Use committed server state as the source of truth; do not present an unconfirmed write as saved.
3. Reuse established repository and platform patterns where appropriate.
4. Keep presentation, orchestration, domain, integration, and persistence concerns separated.

## 4. System Context

### 4.1 Actors

- **Task user** — Signs in from the intended device, manages the personal list, and manually re-enters open tasks from the current tracker.
- **Deployment administrator** — Provisions and resets the account, manages Render configuration, receives alerts, and restores service when needed.

### 4.2 External Systems

| ID | System | Purpose | Interface | Owner |
|---|---|---|---|---|
| EXT-001 | Render web hosting | Run the web service and terminate public HTTPS | HTTPS and Render management console | Render operates the platform; deployment administrator configures the service |
| EXT-002 | Render managed PostgreSQL | Store application records and provide backup and restore | PostgreSQL over TLS; provider backup and restore controls | Render operates the database service; deployment administrator configures and validates recovery |
| EXT-003 | Current task tracker | Source for manual open-task re-entry and the KPI-001 baseline | Human interaction only; no application integration | Task user for rollout and comparison |
| EXT-004 | Monitoring and alert delivery (TBD; ARC-OQ-004) | Check reachability and backup freshness; notify the administrator | HTTPS health probe, backup status signal, administrator notification | Deployment administrator |

## 5. Technology Stack

| Layer | Technology | Version/Constraint | Rationale |
|---|---|---|---|
| Frontend | React | Use the repository-supported React stack | Standard frontend technology stack for generated applications. |
| Backend | FastAPI | Use the repository-supported FastAPI stack | Standard backend API technology stack for generated applications. |
| Data | Managed PostgreSQL on Render | Supported major version and plan TBD; see ARC-OQ-002 | Transactional writes, deterministic ordering, and managed backup and restore. |
| Hosting | Render web service | One same-origin service per environment; separate production and test resources | Avoids a separate frontend deployment and cross-origin session configuration. |

## 6. Logical Architecture

### 6.1 Components

#### COMP-001 — React task page

- **Responsibility:** Render sign-in and the task list; show Open first and keep both headings visible; handle validation, pending state, and retry feedback.
- **Inputs:** Credentials, task titles, status actions, and API responses.
- **Outputs:** Same-origin requests, rendered task sections, inline validation, and save errors.
- **Dependencies:** COMP-002.
- **Repository Area:** `TBD` (ARC-OQ-001).

#### COMP-002 — FastAPI application and access control

- **Responsibility:** Serve the React build; authenticate the single account; route protected requests; provide administrator-only account commands outside the public API.
- **Inputs:** Browser requests, session identifiers, and authorized administrator actions.
- **Outputs:** Static assets, session cookies, task responses, safe errors, and account audit events.
- **Dependencies:** COMP-003, COMP-004, EXT-001.
- **Repository Area:** `TBD` (ARC-OQ-001).

#### COMP-003 — Task logic

- **Responsibility:** Validate titles, create Open tasks, apply explicit status changes, and preserve creation order.
- **Inputs:** Authenticated account context, titles with creation request IDs, and requested task statuses.
- **Outputs:** Ordered task records, committed write results, and typed failures.
- **Dependencies:** COMP-004.
- **Repository Area:** `TBD` (ARC-OQ-001).

#### COMP-004 — PostgreSQL persistence

- **Responsibility:** Store tasks and access-control records; enforce uniqueness for creation retries; execute transactional writes and audit retention cleanup.
- **Inputs:** Account-scoped queries, record changes, and retention operations.
- **Outputs:** Saved records or persistence errors.
- **Dependencies:** EXT-002.
- **Repository Area:** `TBD` (ARC-OQ-001).

### 6.2 Data Flow

1. The browser loads the React page over HTTPS. FastAPI verifies credentials and sets a session cookie; the browser then loads the list without a separate navigation step.
2. FastAPI checks the session and account before each task operation. The task layer reads the account’s records in immutable creation order, and React renders them in Open and Done sections.
3. An add carries a client-generated request ID. A status update sends the desired state, not a toggle. PostgreSQL commits the change before the API confirms it; React updates the visible list only on confirmation.
4. On a save or connection failure, React keeps the last confirmed list visible and retains the pending title or status action for retry. If a response was lost after commit, retrying the same action does not create a second task or reverse the status. If authentication expires, the UI hides task data and requires sign-in before further access.

## 7. Architecture Decisions

### ARD-DEC-001 — Single-origin Render deployment with isolated test

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-NFR-001

**Decision**

FastAPI serves the React build and API on one Render web service. Production and test use separate services, databases, credentials, and configuration; the test environment contains only sample data.

**Rationale**

Same-origin hosting simplifies browser session handling. An isolated test deployment supports realistic acceptance and restore verification without exposing production tasks.

**Consequences**

- UI and API deploy together and share one public origin per environment.
- The administrator operates two isolated environments.

**Alternatives Considered**

- Separate frontend and API origins would add cross-origin configuration without a need for independent scaling.

### ARD-DEC-002 — Transactional saves with safe retries

- **Status:** Proposed
- **Related Requirements:** PRD-FR-002, PRD-FR-003, PRD-FR-004, PRD-FR-005

**Decision**

Use PostgreSQL transactions, an immutable creation sequence, a unique creation request ID per account, and explicit target-status updates. Keep Done tasks indefinitely. Restore from managed backups using the selected plan’s default retention only if it meets the recovery targets.

**Rationale**

Stable ordering and repeatable writes preserve the user’s view and prevent duplicate tasks after an uncertain save result.

**Consequences**

- Task history grows over time; performance needs verification against a representative list.
- The chosen database plan and restore procedure must be verified before launch.

**Alternatives Considered**

- Browser-only storage would not meet the selected authenticated cloud architecture. Optimistic updates or toggle endpoints make failures and retries harder to interpret safely.

### ARD-DEC-003 — Administrator-managed account and browser-session sign-in

- **Status:** Accepted
- **Related Requirements:** PRD-FR-001, PRD-FR-005, PRD-NFR-001

**Decision**

The deployment administrator provisions the sole account and resets its password when needed. There is no self-service reset or public registration. Use a nonpersistent browser-session cookie and validate actual browser restart behavior on the intended device.

**Rationale**

The application needs one account, not an identity provider integration or an account-management feature.

**Consequences**

- Recovery depends on the administrator. A password reset revokes existing sessions but does not change tasks.
- Browser session restore can preserve session cookies; browser configuration or an agreed adjustment may be needed to meet the restart expectation.

**Alternatives Considered**

- Google or Microsoft sign-in would delegate recovery but add an identity-provider dependency. Persistent cookies do not match the requested sign-in behavior.

## 8. API and Integration Architecture

### ARD-API-001 — Sign in

- **Type:** REST
- **Operation/Topic:** `POST /api/session`
- **Provider:** COMP-002
- **Consumers:** COMP-001
- **Authentication:** Credentials for the single provisioned account; same-origin request verification.
- **Versioning:** Internal API, released with the React client; no external versioned contract.

**Request/Input Contract**

JSON with account identifier and password.

**Response/Output Contract**

On success, set the session cookie and return a success status so the UI can load the list. Do not return credentials or session tokens in the JSON body.

**Error Handling**

Reject invalid credentials with a generic error and no session. Throttle repeated failures and record each sign-in outcome without logging credentials.

### ARD-API-002 — Read task list

- **Type:** REST
- **Operation/Topic:** `GET /api/tasks`
- **Provider:** COMP-002 via COMP-003
- **Consumers:** COMP-001
- **Authentication:** Valid session for the provisioned account.
- **Versioning:** Internal API, released with the React client.

**Request/Input Contract**

No request body or user-supplied account identifier.

**Response/Output Contract**

JSON task records with ID, title, status, and immutable creation order, returned newest-added first. An empty list is valid. Do not allow browser or shared caches to store task responses.

**Error Handling**

Unauthenticated requests receive no task data. On a load failure, show an error rather than presenting an empty list as successfully loaded; a read can be retried.

### ARD-API-003 — Add task

- **Type:** REST
- **Operation/Topic:** `POST /api/tasks`
- **Provider:** COMP-002 via COMP-003
- **Consumers:** COMP-001
- **Authentication:** Valid session and same-origin write protection.
- **Versioning:** Internal API, released with the React client.

**Request/Input Contract**

JSON with title and a client-generated creation request ID. Title is the only user-entered task field. Both client and server reject blank or whitespace-only titles; the Add control remains active for inline validation.

**Response/Output Contract**

Return the committed task record in Open. Replaying the same request ID with the same title returns the existing task’s current saved record without creating another task.

**Error Handling**

Return a field validation error for a blank title and a conflict if a request ID is reused for a different title. On a failed or uncertain save, keep the confirmed list and entered title available; retry an unchanged submission with the same request ID.

### ARD-API-004 — Complete or reopen task

- **Type:** REST
- **Operation/Topic:** `PUT /api/tasks/{task_id}/status`
- **Provider:** COMP-002 via COMP-003
- **Consumers:** COMP-001
- **Authentication:** Valid session and same-origin write protection.
- **Versioning:** Internal API, released with the React client.

**Request/Input Contract**

Task ID in the path and desired status (`open` or `done`) in JSON.

**Response/Output Contract**

Return the committed task record with unchanged title and creation order. Sending the same desired status again does not toggle the task.

**Error Handling**

Reject invalid status or an unknown task. On a failed or uncertain save, leave the task in its last confirmed section and offer a retry of the same desired status without a page reload.

### ARD-API-005 — Service health

- **Type:** REST
- **Operation/Topic:** `GET /health`
- **Provider:** COMP-002
- **Consumers:** EXT-001, EXT-004
- **Authentication:** None; public response contains no internal detail.
- **Versioning:** Stable operational endpoint, with no public data contract.

**Request/Input Contract**

No request body.

**Response/Output Contract**

Basic availability status derived from service readiness and database connectivity; no task, account, or dependency detail.

**Error Handling**

Report a non-success status when not ready. Monitoring also treats a connection failure as unavailable. Probe settings are TBD under ARC-OQ-004.

## 9. Data Architecture

### DATA-001 — Task

- **Purpose:** Store the task ID, title, status, creation order, and creation request ID.
- **System of Record:** Render managed PostgreSQL in the corresponding environment.
- **Classification:** Internal; titles are for routine work reminders without customer, employee, or regulated data.
- **Retention:** Keep Open and Done tasks indefinitely; no automatic expiry or application deletion workflow.
- **Key Relationships:** Every task belongs to DATA-002. Creation request IDs are unique per account and ordering does not change when status changes.

### DATA-002 — Account

- **Purpose:** Store the preconfigured account identifier and password hash.
- **System of Record:** Render managed PostgreSQL.
- **Classification:** Restricted (assumption).
- **Retention:** Keep while the account remains provisioned (assumption); decommission handling is TBD under ARC-OQ-007.
- **Key Relationships:** Owns DATA-001 and DATA-003. Password reset changes access credentials, not task ownership.

### DATA-003 — Authentication session

- **Purpose:** Store revocable server-side session records; the browser holds an opaque identifier in a nonpersistent cookie.
- **System of Record:** Render managed PostgreSQL (proposed implementation).
- **Classification:** Restricted (assumption).
- **Retention:** Invalidate on administrator reset and after a database restore. Server-side expiry and cleanup settings are TBD under ARC-OQ-003.
- **Key Relationships:** Belongs to DATA-002. Store a verifier rather than the raw cookie token.

### DATA-004 — Authentication and administrator audit event

- **Purpose:** Record sign-in success and failure, account provisioning, and administrator password resets.
- **System of Record:** Environment-specific restricted PostgreSQL audit table (proposed implementation).
- **Classification:** Confidential (assumption).
- **Retention:** 30 days in the active audit store. Restores must reapply expiry before the store is made accessible. Verify that backup retention and access restrictions are compatible with the audit retention decision under ARC-OQ-002.
- **Key Relationships:** References DATA-002 when known; never references tasks or records task titles.

### Data Migration

- **Required:** Yes, manual re-entry of open tasks only. No automated import or completed-task migration.
- **Approach:** The task user re-enters open titles into the production list and reconciles it with the current tracker before switching. Representative Open and Done records for acceptance are created separately in test.

## 10. Security Architecture

### ARD-SEC-001 — Enforce authenticated single-account access

- **Related Requirements:** PRD-FR-001, PRD-NFR-001

The implementation must:

- Verify a valid session and the provisioned account on the server before each task read or write. Do not rely on the React route to enforce access.
- Use secure password hashing, throttle repeated failed sign-ins, and verify the origin of browser requests that change state. Mark the nonpersistent session cookie `Secure`, `HttpOnly`, and `SameSite`.
- Keep provisioning and password reset outside public routes; revoke existing sessions on reset. Clear protected UI state when the session is rejected.
- Use HTTPS for browser traffic, TLS for PostgreSQL connections, and verified encryption at rest for the database and backups.

The implementation must not:

- Offer public registration or self-service password reset, or expose tasks in static assets or unauthenticated responses.
- Store plaintext passwords or place tasks and session tokens in browser local storage. Do not log task titles, task activity, passwords, cookie values, or connection secrets.

### Security Controls

- **Authentication:** Administrator-provisioned credentials and revocable browser-session cookie; validate restart behavior as specified in ARC-OQ-003.
- **Authorization:** Account-scoped server-side checks on all task operations; access to administrator commands is limited to the deployment administrator.
- **Secrets Management:** Use environment-specific Render secret configuration. Keep credentials out of source, browser bundles, and logs; use separate production and test credentials.
- **Encryption:** HTTPS and database TLS in transit; verify plan support for encryption at rest for database storage and backups (ARC-OQ-002).
- **Audit Logging:** Retain sign-in outcomes, provisioning, and administrator password resets for 30 days; restrict access to the administrator and omit all task activity and titles.
- **Dependency/CVE Scanning:** Enforced by BuildIQ's build checks
- **SBOM:** Not in scope for now

## 11. Reliability, Performance, and Scalability

### ARD-OPS-001 — Database recovery

- **Target:** Lose no more than one day of saved changes after database loss. Restore a usable list within one business day of detecting the loss.
- **Validation Method:** In the isolated test environment, restore a backup with known task states. Compare the latest recoverable state to the simulated loss time and measure from detection through a successful authenticated read and write. Verify against the chosen production plan’s backup and restore capabilities before launch.

### ARD-OPS-002 — Warm-service response time

- **Target:** On the intended device in Render test, with the service already running, display the list and confirm each add, complete, and reopen save within 2 seconds.
- **Validation Method:** Use browser-visible timings from sign-in submission through list display and from each save action through visible confirmation. Use the representative test data agreed under ARC-OQ-005; record test conditions and results.

### ARD-OPS-003 — Durable writes and retry recovery

- **Target:** Committed records and order remain intact across browser sessions. Retrying an add after a definite failure or lost response produces one task for that request ID; retrying a status update leaves the task in the requested state.
- **Validation Method:** Restart the intended browser and sign in again. Simulate a failed commit and a response lost after commit in test; compare displayed and saved state before and after each retry.

### ARD-OPS-004 — Open-task identification

- **Target:** Identify every open task faster than in the current tracker, with no open tasks missed (KPI-001).
- **Validation Method:** Time the intended user in both trackers with the same task titles and statuses. Compare each reported set with the known open-task set and record test order to make the practice effect visible.

## 12. Observability

- **Logging:** Record structured operational errors with request correlation IDs and safe error categories. Keep account audit events distinct from operational logs. Do not record individual task actions in the audit trail.
- **Metrics:** Observe aggregate request latency and failures, service reachability, and age of the latest recoverable backup point. Use the browser timing method in ARD-OPS-002 for the user-visible target.
- **Tracing:** Use request correlation within the single web service; no distributed tracing is proposed.
- **Alerting:** Notify the deployment administrator when production is unreachable or the latest recoverable point exceeds one day. Validate both notification paths in test; monitoring provider, probe timing, and delivery setup are TBD under ARC-OQ-004.
- **Sensitive Data Restrictions:** Omit titles, task contents, credentials, session identifiers, and secrets from telemetry. Do not capture request or response bodies in operational logs.

## 13. Deployment Architecture

- **Environments:** Separate Render production and acceptance test environments. Each has its own web service, PostgreSQL database, credentials, and single account. Seed test with representative Open and Done tasks, never with production data. Local developer setup is TBD under ARC-OQ-001; no separate staging environment is specified.
- **Deployment Model:** Build the React assets and serve them with FastAPI alongside the same-origin API. Each service connects to its own PostgreSQL instance. The administrator maintains the restore and password reset procedures.
- **Configuration Management:** Keep environment settings and secrets in Render configuration and keep schema definitions versioned with the application. Before launch, verify database plan capabilities and perform a restore drill. Validate recovery of the task list, clear restored sessions, and reapply audit expiry before making a restored service available.
- **Rollback:** Not in scope for now
- **Infrastructure as Code:** Not in scope for now

## 14. Testing Architecture

Required test levels:

- Unit tests — Validate empty and whitespace-only titles, immutable creation ordering, and explicit status changes.
- Integration tests — Verify PostgreSQL durability, account provisioning and reset, read/write authorization, audit expiry, and retries after failed or uncertain writes.
- Contract tests — Verify request and response shapes, error handling, and idempotency for the internal API.
- End-to-end tests — Using the Render sample account, sign in, inspect both sections, add, complete, reopen, retry a failed save, and verify persistence after browser restart. Check that direct signed-out access exposes no tasks.
- Security tests — Verify session enforcement on every protected operation, rejection of untrusted-origin writes, reset invalidation, audit content, and exclusion of secrets and titles from telemetry.
- Performance tests, where applicable — Measure the warm-service browser target and run the timed open-task comparison separately. Exercise the database restore and both alert paths in test.

Minimum quality expectations:

- **Coverage Threshold:** Enforced by BuildIQ's build checks
- **Blocking Security Severity:** Enforced by BuildIQ's build checks
- **Required Build/Lint Checks:** Enforced by BuildIQ's build checks

## 15. Architecture Constraints

- ARC-CON-001 — The implementation must follow the mandated technology stack in Section 5: React for the frontend and FastAPI for the backend.
- ARC-CON-002 — Support one user on one browser device. Do not add public registration, multi-account workflows, or cross-device sync. The cloud service does not require device binding.
- ARC-CON-003 — FEAT-001 is the only product feature. Do not add editing, deletion, notes, due dates, collaboration, or automated migration.
- ARC-CON-004 — Use one same-origin Render web service and managed PostgreSQL per environment; keep production and test isolated.
- ARC-CON-005 — Scope task titles to routine internal work reminders; no customer, employee, or regulated data is expected. No additional compliance regime was specified.
- ARC-CON-006 — Use the selected plan’s default backup retention only if verified against ARD-OPS-001; retain application audit records for 30 days.
- ARC-CON-007 — No fixed launch deadline or budget cap was specified.

## 16. Risks and Trade-offs

| ID | Risk/Trade-off | Impact | Mitigation |
|---|---|---|---|
| ARC-RISK-001 | A Render plan’s default backup capabilities may not meet the recovery objectives. | More than one day of work could be lost or recovery could exceed one business day. | Verify the plan and rehearse restoration before launch; select a qualifying plan if needed. |
| ARC-RISK-002 | Browser restore settings may preserve session cookies after restart. | The browser may reopen the list without prompting for sign-in. | Test the intended browser and profile; require a verified configuration that discards the session on exit or resolve the behavior explicitly before launch. |
| ARC-RISK-003 | Indefinite Done retention grows the single-page list. | Rendering time may increase over time. | Keep list rendering simple and measure performance with a representative task history. |
| ARC-RISK-004 | Manual re-entry can omit an open task. | Work can be missed after launch. | Reconcile the production Open section against the current tracker before switching. |
| ARC-RISK-005 | Reusing the same comparison tasks may favor the second attempt. | The timed comparison could overstate the benefit. | Record and consider test order alongside timing and missed-task results. |
| ARC-RISK-006 | Account recovery depends on the deployment administrator. | The user may be locked out until that administrator is available. | Document ownership and verify the password reset and session-revocation procedure in test. |

## 17. Open Architecture Questions

| ID | Question | Owner | Status | Decision/Due Date |
|---|---|---|---|---|
| ARC-OQ-001 | Confirm repository paths for each component and the local developer setup. | Implementation lead | Open | TBD |
| ARC-OQ-002 | Confirm Render plans, PostgreSQL major version, default backup retention, encryption, and availability of a backup-freshness signal. Verify compatibility with recovery and audit retention, including how older audit records in backups are handled. | Deployment administrator | Open | TBD |
| ARC-OQ-003 | Verify that the intended browser and profile discard the session on restart, including session restore settings. Set server-side session expiry and cleanup settings. | Implementation lead and task user | Open | TBD |
| ARC-OQ-004 | Select monitoring and delivery tooling; confirm administrator contact, health and backup check schedules, and operational log retention. | Deployment administrator | Open | TBD |
| ARC-OQ-005 | Confirm the comparison task set, expected Open set, test order, and representative performance fixture size. | Task user and acceptance lead | Open | TBD |
| ARC-OQ-006 | Confirm who will serve as deployment administrator and what handoff or support instructions the user needs. | Small-business owner | Open | TBD |
| ARC-OQ-007 | Define how account and stored data will be handled if the application is decommissioned. | Small-business owner and deployment administrator | Open | TBD |

## 18. Feature Mapping

| Feature | Relevant Components | Decision IDs | Interface IDs | Security IDs |
|---|---|---|---|---|
| FEAT-001 | COMP-001, COMP-002, COMP-003, COMP-004 | ARD-DEC-001, ARD-DEC-002, ARD-DEC-003 | ARD-API-001, ARD-API-002, ARD-API-003, ARD-API-004, ARD-API-005 | ARD-SEC-001 |