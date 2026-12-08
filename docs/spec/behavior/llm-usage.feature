# Acceptance scenarios for reporting what a run used (technical-spec §6, PRD NFR-008).
#
# Authored before the ADR and before the code (constitution C10). No runtime or cost target
# has ever been set, and none can be until a run's cost is visible. These scenarios make it
# visible from the run's own log; the ADR decides the interface that carries the numbers.
#
# Deliberately not claimed: a cost in money. Prices differ by provider, model and contract
# and change without notice; the log reports tokens, which the reader prices.

Feature: A run reports what it used
  As someone who schedules the digest and pays for the model
  I want each run to say how many model calls and tokens it used, and how long it took
  So that I can set a budget from real runs instead of guesses

  Background:
    Given a configured source, LLM provider and delivery platform

  @AC-usage-1 @happy-path
  Scenario: A run reports its model usage
    When a run scores and summarises articles
    Then the log reports, for each model used, the number of calls and the input and output tokens

  @AC-usage-2
  Scenario: A dry run reports what scoring used
    When a dry run scores articles and stops before summarising
    Then the log reports the model usage of the scoring calls

  @AC-usage-3
  Scenario: A provider that does not report usage still runs
    Given an LLM adapter that does not report its usage
    When a run completes
    Then the log says the adapter reported no usage
    And the run's outcome is unchanged

  @AC-usage-4
  Scenario: A run reports how long it took
    When a run ends, whether it delivered a digest or stopped early
    Then the log reports the run's elapsed time
