# Acceptance scenarios for alerts and for looking more often (milestone M13).
#
# Authored before ADR-0035 and before the code (constitution C10), from the accepted brief
# docs/product/brief-impact.md: its outcome 3 (rare, single alerts).
# scheduled-delivery.feature still holds: the reader's scheduler is the only clock, and a
# missed run loses nothing.

Feature: Alerts when something the reader has at stake is affected
  As a reader accountable for not being surprised
  I want to be interrupted only by what directly affects a stake
  So that an alert is worth reading when it comes

  Background:
    Given a reader with stakes and a delivery destination

  @AC-alert-1 @happy-path
  Scenario: A direct impact is sent at once
    Given a run that finds a confirmed direct impact, with no digest due
    When the run ends
    Then an alert names the stake, says how it is affected, and gives the quote and the link
    And it says how many articles report the event

  @AC-alert-2
  Scenario: Nothing less than a direct impact interrupts
    Given a run that finds possible impacts and relevant articles
    When the run ends without a digest being due
    Then nothing is sent
    And they are kept for the next digest

  @AC-alert-3
  Scenario: Alerts stop at the reader's limit
    Given a limit of 3 alerts a day, and 3 alerts already sent today
    When another direct impact is found
    Then no alert is sent
    And the impact opens the next digest, marked as a direct impact

  @AC-alert-4
  Scenario: An impact is told once
    Given an impact that was sent as an alert
    When the next digest is delivered
    Then the digest does not repeat it

  @AC-alert-5 @error
  Scenario: An alert that could not be sent is not lost
    Given the destination refuses the alert
    When the next run starts
    Then the impact still counts as not told
    And the next run sends it

  @AC-alert-6
  Scenario: Alerts can be switched off
    Given a limit of 0 alerts a day
    When a direct impact is found
    Then it opens the next digest

  @AC-alert-7
  Scenario: Alerts can go somewhere other than the digest
    Given a digest delivered by email and alerts sent to Slack
    When a run finds a direct impact
    Then the alert goes to Slack
    And the digest still goes to email

  @AC-alert-8 @happy-path
  Scenario: Looking every hour still delivers one digest a day
    Given a schedule of once a day, and a run every hour
    When a day has passed
    Then the reader received one digest covering the whole day
    And each direct impact was sent by the run that found it

  @AC-alert-9
  Scenario: Looking often does not pay for the same article twice
    Given an article an earlier run scored as irrelevant
    And neither the reader's description nor the model has changed since
    When the next run fetches it again
    Then it is not sent to the model again

  @AC-alert-10
  Scenario: A preview sends nothing
    Given a run with --dry-run that finds a direct impact
    When the run ends
    Then the impact is printed as what would be sent
    And nothing is sent or recorded

  @AC-alert-11
  Scenario: An alert and a digest due together are one message
    Given alerts and the digest go to the same destination
    When a run finds a direct impact and its digest is due
    Then the impact opens the digest, marked as a direct impact
    And no separate alert is sent
