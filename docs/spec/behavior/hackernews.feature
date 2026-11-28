# Acceptance scenarios for the Hacker News source (milestone M4, #214).
#
# Authored before ADR-0014 and before the code (constitution C10). They say what a reader
# gets from a Hacker News digest, never which API or endpoint provides it, so the ADR has
# to satisfy them rather than redefine them. "Popular" stands for whatever selection
# threshold the ADR fixes; the scenarios pin that one exists and is the reader's to set.
#
# Combining Hacker News with RSS in one run is the next M4 deliverable and is deliberately
# absent here: in these scenarios Hacker News is the run's only source.

Feature: Hacker News as a source
  As someone tracking a sector
  I want Hacker News stories to be a source of my digest
  So that what technical readers are discussing reaches me alongside the press

  Background:
    Given Hacker News is the configured source
    And a configured LLM provider and delivery platform

  @AC-hn-1 @happy-path
  Scenario: Popular recent stories become articles
    Given stories were posted to Hacker News within the run's time window
    When the run fetches articles
    Then the stories that reached the popularity threshold are fetched, most popular first
    And stories posted before the window, or below the threshold, are not

  @AC-hn-2
  Scenario: The reader sets how popular a story must be, and how many to take
    Given the reader has configured a popularity threshold and a maximum number of stories
    When the run fetches articles
    Then no story below that threshold is fetched
    And no more than that number of stories is fetched

  @AC-hn-3
  Scenario: Every article links to what it is about
    Given a story that links to an external page
    And a text post with no external page, such as "Ask HN"
    When both become articles
    Then the linked story's article links to the external page
    And the text post's article links to its Hacker News discussion
    # C12: a generated claim carries its source. No article may be link-less.

  @AC-hn-4
  Scenario: The model sees more than a headline
    Given a story becomes an article
    When it is scored and summarised
    Then the model is told how many points and comments it drew on Hacker News
    And a text post's own text is included

  @AC-hn-5
  Scenario: Hacker News being unreachable is reported, not a crash
    Given Hacker News cannot be reached or answers with an error
    When the run fetches articles
    Then the run logs that Hacker News could not be fetched
    And it ends without a digest and with a failing exit status, as when no feed yields articles

  @AC-hn-6
  Scenario: A malformed Hacker News setting is caught before any network call
    Given the reader has set the popularity threshold or the story count to a value of the wrong type or out of range
    When the configuration is checked
    Then the problem is reported naming the setting
    And nothing is fetched
