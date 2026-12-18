# Acceptance scenarios for bundled feed collections (milestone M12).
#
# Authored before ADR-0033 and before the code (constitution C10), from the accepted brief
# docs/product/brief-research-assistant.md: its outcome 5 (sources for the field). They
# state how a reader picks the collections Daily Scout ships and how that combines with
# their own feed file; they leave to the ADR the setting's spelling and the collections'
# names.
#
# Deliberately not claimed: that a bundled feed stays alive. Feeds were checked on the day a
# collection shipped; a dead feed is logged and skipped, as for any feed.

Feature: Bundled feed collections
  As a reader who follows a field other than tech and business
  I want to pick checked feeds for my field by name
  So that I need not find, check and maintain every feed myself

  @AC-feeds-1 @happy-path
  Scenario: The reader picks collections by name
    Given the reader names the health-AI and veterinary collections
    When a run fetches
    Then the feeds of both collections are read, each under its region
    And a feed listed in both is read once

  @AC-feeds-2
  Scenario: Without a choice, nothing changes
    Given the reader names no collection
    When a run fetches
    Then the bundled default feeds are read, or the reader's own feed file if they set one

  @AC-feeds-3
  Scenario: Collections and the reader's own feed file together
    Given the reader names a collection and sets their own feed file
    When a run fetches
    Then the feeds of both are read

  @AC-feeds-4
  Scenario: An unknown collection is refused before anything is fetched
    Given the reader names a collection Daily Scout does not ship
    When the configuration is checked
    Then the check fails naming the unknown collection and the ones that exist

  @AC-feeds-5
  Scenario: Every bundled collection is well formed
    Then every collection Daily Scout ships has at least one region
    And every feed in it has a name, a description and an https address
