# Product Requirements Document (PRD)

## Document Metadata

- **Product/Application:** Simple To-Do List
- **Version:** 1.0

---

## 1. Executive Summary

Simple To-Do List is a browser-based tracker for one person at a small business. Its single feature lets the user add and view tasks, mark them done, and reopen them. Open tasks appear first on the same page as completed tasks, so the user can see what still needs attention without reviewing completed work.

## 2. Problem Statement

The user already records tasks, but the current tracker makes it hard to tell which ones are still open. The user has noticed the confusion, but its impact has not been measured. The first release focuses on making open work easier to identify rather than replacing every function of the current tracker.

## 3. Product Vision

After signing in, the user can tell at a glance what still needs doing, update a task’s status from the same page, and pick up where they left off when they return.

## 4. Goals and Success Measures

### 4.1 Goals

- Make every open task easy to identify without reviewing completed tasks.
- Keep adding, completing, and reopening tasks in one list that retains changes across browser sessions.

### 4.2 Success Measures

| ID | Measure | Baseline | Target | Measurement Method |
|---|---|---|---|---|
| KPI-001 | Time to identify open tasks and number of open tasks missed | Not yet measured; record time and misses in the current tracker | Less time than the current tracker, with no open tasks missed in the new list | Have the intended user identify and report all open tasks in each tracker using the same task titles and statuses. Time each attempt and check the results against the known set of open tasks. |

## 5. Scope

### 5.1 In Scope

- **FEAT-001 — Personal Task Tracking:** Add title-only tasks, view Open and Done sections, mark tasks done, and reopen them.
- Sign-in for one preconfigured account, with no public registration; saved tasks and statuses persist across browser sessions on the same device.
- Manual re-entry of open tasks from the current tracker at rollout.

### 5.2 Out of Scope

- Shared lists, collaboration, multiple user accounts, and cross-device sync.
- Editing or deleting tasks, adding notes or due dates, and automating migration.
- Migrating completed tasks into the production list.

## 6. Personas and Users

### PERSONA-001 — Personal Task List User

- **Description:** One person at a small business who manages their own task list in a browser on one device.
- **Primary Need:** See what is still open and update task status as work progresses.
- **Key Pain Point:** The current tracker records tasks but makes it difficult to distinguish open work from completed work.

## 7. Assumptions and Dependencies

### Assumptions

- ASM-001 — The intended user can access the current tracker during the comparison and the manual transfer of open tasks (assumption).

### Dependencies

- DEP-001 — Provision the single user account before rollout and provide a working sample account with representative Open and Done tasks for acceptance testing.
- DEP-002 — Prepare the same task titles and statuses in both trackers for the comparison, with a known list of open tasks to score the results.

## 8. Functional Requirements

### PRD-FR-001 — Sign In and Open the List

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall allow the single preconfigured user to sign in and land directly on their task list, without offering public registration.

**Business Rationale**

The list is for one user, who should be able to get to their tasks immediately after signing in.

**Acceptance Criteria**

1. Signing in with the working sample account opens the task page with its sample tasks visible in the correct Open and Done sections.
2. The sign-in page offers no public account creation, and invalid credentials do not open the list.

---

### PRD-FR-002 — Display Open and Done Tasks

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall show Open and Done on the same page, with Open first and tasks ordered newest-added first within each section.

**Acceptance Criteria**

1. A list with both open and completed tasks shows Open above Done, and every task appears only in the section that matches its saved status.
2. With older and newer tasks in either section, the newer task appears first. Completing or reopening a task does not change its original add order.
3. Both section headings remain visible when either section is empty.

### PRD-FR-003 — Add a Task

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall accept a task title as the only task input, create the task as Open, and allow submission attempts with a blank or whitespace-only title so it can show inline feedback.

**Acceptance Criteria**

1. Submitting a nonblank title creates a task at the top of Open without requiring any other input.
2. With an empty or whitespace-only title, the Add button remains active. Submitting shows a message next to the title field, and no task is created.

### PRD-FR-004 — Complete and Reopen a Task

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall let the user mark an Open task as Done and reopen a Done task without leaving the list page.

**Acceptance Criteria**

1. After a completion saves, the task disappears from Open and appears in Done.
2. After reopening saves, the task disappears from Done and appears in Open with the same title and original add order.

### PRD-FR-005 — Retain Saved Work and Recover From Save Failures

- **Priority:** Must
- **Feature:** FEAT-001
- **Persona:** PERSONA-001

**Requirement**

The system shall retain saved tasks and statuses across browser sessions and, when a save fails, show an error, keep the last saved list visible, and let the user retry the attempted action.

**Acceptance Criteria**

1. After adding, completing, and reopening tasks, closing and reopening the browser on the same device and signing in if prompted shows the saved titles, statuses, and ordering.
2. When an add fails to save, an error appears, the list remains unchanged, and the entered title is available to retry without retyping. A successful retry creates one task.
3. When completing or reopening a task fails to save, an error appears and the task remains in its last saved section. A successful retry moves it to the intended section without requiring a page reload.

## 9. Non-Functional Requirements

### PRD-NFR-001 — Protect the Task List

- **Category:** Security
- **Priority:** Must

**Requirement**

The system shall restrict access to task data and task updates to the authenticated single account.

**Acceptance Criteria**

1. While signed out, opening the task page directly does not reveal any task data.
2. Requests made without a valid session cannot read tasks, add tasks, or change task status; the saved list remains unchanged.

## 10. User Journeys

### JOURNEY-001 — Review and Update Open Work

1. The user signs in and lands on the task page, with Open above Done.
2. The user adds a task by entering its title and sees it at the top of Open.
3. The user completes the task and sees it move to Done. If more work is needed, the user reopens it and sees it return to Open.
4. The user closes and reopens the browser and finds the same saved list after signing in if prompted.

**Related Requirements:** PRD-FR-001, PRD-FR-002, PRD-FR-003, PRD-FR-004, PRD-FR-005, PRD-NFR-001

## 11. Feature Breakdown

### FEAT-001 — Personal Task Tracking

- **Summary:** One private, persistent browser list for adding title-only tasks, seeing what is open, completing tasks, and reopening them.
- **Priority:** Must
- **Related Requirements:** PRD-FR-001, PRD-FR-002, PRD-FR-003, PRD-FR-004, PRD-FR-005, PRD-NFR-001

## 12. Constraints

- CON-001 — The first release supports one user in a web browser on one device, with no public registration.
- CON-002 — The product specifies one feature. Sign-in and persistence support that feature rather than expanding the product scope.
- CON-003 — No fixed launch deadline, budget cap, or mandated tool was specified.

## 13. Risks

| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| RISK-001 | An open task is missed during manual re-entry. | Open work may be absent from the new list. | Not assessed | Compare the new Open section against the current tracker before switching. |
| RISK-002 | Seeing the same tasks twice makes the second comparison attempt faster regardless of the tracker. | The comparison may overstate the improvement. | Not assessed | Record the test order and interpret the timing alongside the missed-task count. |

## 14. Open Questions

| ID | Question | Owner | Status | Decision/Due Date |
|---|---|---|---|---|
| OQ-001 | How will the production account be provisioned and recovered if the user loses access? | TBD | Open | TBD |
| OQ-002 | What task set and test order will be used for the timed comparison? | TBD | Open | TBD |
| OQ-003 | What short handoff or support instructions, if any, does the user need? | TBD | Open | TBD |

## 15. Release and Rollout Considerations

- **Target Release:** Initial single-feature release; no fixed launch date.
- **Rollout Approach:** Release to the single intended user (assumption). Use the populated sample account for acceptance testing and compare the two trackers before switching.
- **Migration Considerations:** Manually re-enter only open tasks. Keep completed tasks out of the production migration; the comparison can use separate representative Open and Done data.
- **Training/Support Considerations:** TBD; see OQ-003.

## 16. Definition of Product Success

The product is successful when:

- The intended user identifies all open tasks in less time than in the current tracker, with no open tasks missed.
- All Must-priority requirements are accepted.
- Required quality, security, and compliance outcomes are evidenced.