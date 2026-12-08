# Acceptance scenarios for what Daily Scout costs (milestone M7).
#
# Authored before the ADR and before the code (constitution C10), from the accepted brief
# docs/product/brief-social-sources.md: its third property ("the cost is known") and its
# outcome 4 ("cost is visible").
#
# llm-usage.feature deliberately reported tokens, not money, because prices differ by
# provider and contract and change without notice. That reasoning still holds, so these
# scenarios take prices from the reader: Daily Scout multiplies, it does not know prices.
# A paid source (the X API, a later milestone) is priced the same way.

Feature: Daily Scout says what it costs
  As someone who pays for the model and for paid sources
  I want every run to state what it cost, and to see a period's total
  So that I can keep the bill under control without doing the arithmetic myself

  Background:
    Given a configured source, LLM provider and delivery platform

  @AC-cost-1 @happy-path
  Scenario: A run states its cost from the reader's prices
    Given prices configured for the models a run uses
    When the run ends
    Then the log states the run's cost for each model and in total, in the configured currency

  @AC-cost-2
  Scenario: A model without a price is named, not guessed
    Given a model used by a run that has no configured price
    When the run ends
    Then the log reports that model's tokens and says it has no price
    And the total says it leaves that model out

  @AC-cost-3 @happy-path
  Scenario: Every command that calls a model is counted
    When a run, a knowledge-base build and a question to the knowledge base each call a model
    Then each one's usage is kept with the command that made it and when

  @AC-cost-4 @happy-path
  Scenario: The reader sees a period's cost
    Given usage kept from the runs and commands of the last 30 days
    When the reader asks for the cost of the last 30 days
    Then they see the total, per model and per command
    And the average per day, and what a 30-day month costs at that average

  @AC-cost-5
  Scenario: Prices can change without rewriting history
    Given usage kept while one price was configured
    When the reader changes the price and asks for the period's cost
    Then the period is costed at the prices configured now
    And the tokens kept are unchanged

  @AC-cost-6
  Scenario: Keeping usage never costs the reader their digest
    Given the usage cannot be kept
    When a run has delivered its digest
    Then the run still succeeds
    And the log warns that its usage was not kept
