Feature: FEAT-001 Personal Task Tracking

  @FEAT-001 @FAC-001
  Scenario: Provisioned sign-in opens the seeded task list
    Given the provisioned sample account has the saved personal task list
    When the user signs in with the provisioned sample account
    Then Your task list opens directly
    And Open shows Send April invoices, Confirm Friday's supplier delivery, and Restock shipping labels
    And Done shows Reconcile last week's receipts and Reply to the wholesale inquiry

  @FEAT-001 @FAC-002
  Scenario: Mixed task sections show newest tasks first
    Given the saved list has Open and Done tasks added at known times
    When the user opens Your task list
    Then Open appears above Done
    And Open shows Send April invoices before Confirm Friday's supplier delivery before Restock shipping labels
    And Done shows Reconcile last week's receipts before Reply to the wholesale inquiry
    And each saved task title appears once

  @FEAT-001 @FAC-002
  Scenario: Empty sections keep their headings and messages
    Given the saved list has no Open tasks and no Done tasks
    When the user opens Your task list
    Then the Open heading remains visible with its empty message
    And the Done heading remains visible with its empty message

  @FEAT-001 @FAC-003
  Scenario: A title-only submission adds one Open task
    Given the saved list already shows the representative task titles
    When the user adds Call Morgan about the spring catalog
    Then Call Morgan about the spring catalog appears once at the top of Open
    And the user is not asked for any other task details

  @FEAT-001 @FAC-003
  Scenario: Blank titles show inline feedback and add nothing
    Given the saved list already shows the representative task titles
    When the user submits an empty title
    Then inline title feedback asks for a task title
    And the saved list is unchanged
    When the user submits a title made only of spaces
    Then inline title feedback asks for a task title
    And the saved list is still unchanged

  @FEAT-001 @FAC-004
  Scenario: Complete and reopen keep title and destination order
    Given the saved list shows Send April invoices at the top of Open
    When the user marks Send April invoices done
    Then Send April invoices moves to Done only after the change is confirmed
    And Send April invoices keeps its title and appears ahead of the older Done tasks
    When the user reopens Send April invoices
    Then Send April invoices moves back to Open only after the change is confirmed
    And Send April invoices keeps its title and returns ahead of the older Open tasks

  @FEAT-001 @FAC-005
  Scenario: Saved task changes survive browser restart
    Given the user is signed in to the saved list
    When the user adds Pick up the cleaned table linens
    And the user marks Pick up the cleaned table linens done
    And the user reopens Pick up the cleaned table linens
    And the browser is closed and reopened
    And the user signs in again if prompted
    Then Your task list shows Pick up the cleaned table linens in Open
    And the representative saved titles keep their sections and newest-first order

  @FEAT-001 @FAC-006
  Scenario: Failed add keeps the entered title for retry
    Given the saved list is unchanged because the add request cannot be confirmed
    When the user tries to add Schedule the May printer service
    Then Schedule the May printer service remains available to submit again
    And the confirmed Open and Done lists are unchanged
    When the user retries the add
    Then Schedule the May printer service appears exactly once at the top of Open

  @FEAT-001 @FAC-006
  Scenario: Add retry confirms one committed task after a lost response
    Given Schedule the May printer service was saved but the confirmation response was lost
    When the user retries the add
    Then Schedule the May printer service is confirmed exactly once in Open
    And the entered title is no longer shown as an unconfirmed draft

  @FEAT-001 @FAC-007
  Scenario: Failed complete keeps the task in its last confirmed section until retry
    Given Confirm Friday's supplier delivery is confirmed in Open
    And the completion request cannot be confirmed
    When the user marks Confirm Friday's supplier delivery done
    Then Confirm Friday's supplier delivery remains in Open
    When the user retries marking it done
    Then Confirm Friday's supplier delivery moves to Done without reloading the page

  @FEAT-001 @FAC-007
  Scenario: Failed reopen keeps the task in its last confirmed section until retry
    Given Reconcile last week's receipts is confirmed in Done
    And the reopen request cannot be confirmed
    When the user reopens Reconcile last week's receipts
    Then Reconcile last week's receipts remains in Done
    When the user retries reopening it
    Then Reconcile last week's receipts moves to Open without reloading the page

  @FEAT-001 @FAC-007
  Scenario: Status retry accepts a committed change after a lost response
    Given Restock shipping labels was moved to Done but the confirmation response was lost
    When the user retries marking Restock shipping labels done
    Then Restock shipping labels is confirmed in Done without appearing back in Open
    Given Reply to the wholesale inquiry was moved to Open but the confirmation response was lost
    When the user retries reopening Reply to the wholesale inquiry
    Then Reply to the wholesale inquiry is confirmed in Open without appearing back in Done

  @FEAT-001 @FAC-008
  Scenario: Retry after failed first list load shows saved tasks
    Given the first list read cannot be completed
    When the user opens Your task list
    Then a retriable load error is shown instead of saved empty sections
    When the user retries loading the list
    Then Open and Done show the saved representative task titles
