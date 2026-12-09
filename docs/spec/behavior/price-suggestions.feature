# Acceptance scenarios for suggesting prices from a community price list.
#
# Authored before the ADR and before the code (constitution C10). ADR-0026 has the reader
# set every price, and its first negative consequence is that someone must look them up:
# no provider publishes its per-token prices through an API. A community list does
# collect them, but a third party can be late or wrong.
#
# These scenarios keep ADR-0026's guarantee - a price Daily Scout uses is one the reader
# chose - and remove only the looking-up. The suggestion is shown, never applied, and only
# a command the reader runs goes to the network.

Feature: Daily Scout suggests prices for the configured models
  As someone who wants each run to state its cost
  I want Daily Scout to look up current prices for the models I configured
  So that I can set my prices without searching each provider's pricing page

  Background:
    Given a configuration naming the models a run uses

  @AC-prices-1 @happy-path
  Scenario: The configured models get a suggested prices block
    Given the community price list has a price for each configured model
    When the reader asks for suggested prices
    Then they see a prices block for those models, ready to paste into the configuration
    And it names the list it came from and when it was read
    And the configuration is not changed

  @AC-prices-2
  Scenario: A model the list does not know is named, not guessed
    Given a configured model the community price list has no price for
    When the reader asks for suggested prices
    Then that model is named as having no suggestion
    And it is left out of the block

  @AC-prices-3
  Scenario: A configured price that differs from the list is pointed out
    Given a configured model whose price differs from the community price list
    When the reader asks for suggested prices
    Then they see their price beside the suggested one

  @AC-prices-4
  Scenario: An unreachable or unreadable list is a clear failure
    Given the community price list cannot be read
    When the reader asks for suggested prices
    Then the command fails and says why
    And no prices are suggested

  @AC-prices-5
  Scenario: A run never looks up prices
    Given prices are missing for a model the run uses
    When a run ends
    Then it has made no request to the community price list
    And it reports that model as unpriced
