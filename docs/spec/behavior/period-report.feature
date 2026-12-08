# Acceptance scenarios for period reports (milestone M2).
#
# Authored before the implementation and before the rendering decision, which was
# deliberate on both counts:
#
#   - Before the code, because C10 requires it.
#   - Before the rendering ADR, because these describe what a reader gets, not how it is
#     formatted. A scenario that named a payload shape would have to be rewritten when the
#     ADR landed, which would make it a description of the implementation rather than an
#     agreement about behaviour — and would let the decision quietly redefine the goal.
#
# That decision is now ADR-0012 (accepted): reports render to Markdown, printed to stdout by
# default, without touching the DeliveryAdapter contract. It required **no change to any
# scenario below** — which is the evidence the ordering did its job. These constrained the
# decision; the decision did not reshape them.
#
# Two scenarios are the ones ADR-0012 has to satisfy rather than reinterpret: @AC-report-3
# (a report is reproducible, which is why rendering must be deterministic) and @AC-report-7
# (a report does not deliver a digest, which is why stdout is the default sink).
#
# The distinction that matters throughout: a *digest* answers "what is new today" and
# delivers it. A *report* answers "what happened over this period" from what has already
# been collected. The report never fetches and never delivers a digest.

Feature: Period reports
  As someone tracking a sector over time
  I want to ask what happened across a past period
  So that I can see change rather than only the last day

  Background:
    Given a store containing articles delivered over the past several months

  @AC-report-1 @happy-path
  Scenario: Reporting over a past window
    When a report is requested for the last 30 days
    Then it covers the articles delivered in that window
    And articles delivered outside the window are absent

  @AC-report-2
  Scenario: A report reads stored history and fetches nothing
    When a report is requested
    Then no source is contacted
    And no article is fetched
    # The point of memory: a period is answerable from what was already collected.
    # Re-fetching would also give a different answer each time a feed rotates.

  @AC-report-3
  Scenario: The same window over unchanged data gives the same report
    When a report is requested for a window
    And the same report is requested again with the store unchanged
    Then both reports contain the same articles in the same order
    # Reproducibility is what makes a report quotable. A report that shifts between
    # runs cannot be cited in a decision.

  @AC-report-4
  Scenario: Producing a report does not change stored history
    Given the stored history is recorded
    When a report is requested
    Then the stored history is unchanged
    And a subsequent digest delivers exactly what it would have delivered anyway
    # Reporting is a read. If it marked articles or mutated rows, asking a question
    # would change the answer to the next one.

  @AC-report-5
  Scenario: A window containing nothing says so
    When a report is requested for a window in which nothing was delivered
    Then the report states that nothing was delivered in that period
    And the request is not treated as a failure
    # An empty period is a legitimate answer — "nothing happened" is information.
    # Failing would make an honest result indistinguishable from a broken run.

  @AC-report-6
  Scenario: Reporting before anything has been delivered
    Given no articles have ever been delivered
    When a report is requested
    Then the report states that nothing was delivered in that period
    # A new user must get an explanation, not a crash or an empty screen.

  @AC-report-7
  Scenario: A report does not deliver a digest
    When a report is requested
    Then no digest is delivered to the configured platform
    # A report and a digest are different questions. Running one must never
    # post the other into somebody's channel.

  @AC-report-8
  Scenario Outline: The window is chosen by the reader
    When a report is requested for <window>
    Then it covers the articles delivered in that period

    Examples:
      | window            |
      | the last 7 days   |
      | the last 30 days  |
      | the last 90 days  |

  @AC-report-9
  Scenario: Asking beyond the retention bound reports only what was kept
    When a report is requested for a window extending before the retention bound
    Then it covers the articles still retained
    And it makes clear that earlier history was not retained
    # Otherwise a 180-day report against a 90-day retention silently understates the
    # period, and reads as though the sector went quiet.
