Feature: FEAT-000 Foundation

  @FEAT-000 @FAC-001
  Scenario: Provisioned sign-in opens the workspace
    Given the provisioned account is available for sign-in
    When the user signs in with the provisioned account
    Then the workspace opens directly from Sign in

  @FEAT-000 @FAC-002
  Scenario: Invalid sign-in attempts keep account creation unavailable
    Given the user is on Sign in
    When the user submits missing, malformed, and incorrect sign-in details
    Then inline feedback and a generic failure message are shown while Sign in remains visible
    And no registration option is offered

  @FEAT-000 @FAC-003
  Scenario: Sample account card follows backend preview availability
    Given the user is on Sign in
    When preview login details are enabled by the backend
    Then the Sample account card shows the backend-provided initial login details
    When preview login details are disabled by the backend
    Then the Sample account card is absent
