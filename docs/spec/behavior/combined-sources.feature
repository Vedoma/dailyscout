# Acceptance scenarios for combining sources in one run (milestone M4, #224).
#
# Authored before ADR-0015 and before the code (constitution C10). They say what a reader
# gets when a digest draws on more than one source, never how the configuration spells the
# list or where the merging happens, so the ADR has to satisfy them rather than redefine
# them. The examples use RSS and Hacker News because those are the sources that exist; the
# behaviour must hold for any registered source, a third-party one included.

Feature: Several sources in one run
  As someone tracking a sector
  I want one digest drawn from every source I follow
  So that the press and what technical readers are discussing reach me together, ranked against each other

  Background:
    Given a configured LLM provider and delivery platform

  @AC-sources-1 @happy-path
  Scenario: Articles from every configured source compete for the same digest
    Given RSS feeds and Hacker News are both configured as sources
    When the run fetches, scores and delivers
    Then articles from both sources are scored together
    And the digest holds the highest-scoring articles whichever source they came from

  @AC-sources-2
  Scenario: A story reported by two sources appears once
    Given an RSS feed and Hacker News both carry the same story, under the same link or the same title
    When the run fetches articles
    Then the story is kept once, as the first-listed source reported it

  @AC-sources-3
  Scenario: One failing source does not cost the reader the others
    Given RSS feeds and Hacker News are both configured as sources
    And Hacker News cannot be reached
    When the run fetches, scores and delivers
    Then the digest is built from the RSS articles
    And the run logs that Hacker News could not be fetched

  @AC-sources-4
  Scenario: Every source failing ends the run without a digest
    Given every configured source fails or yields nothing
    When the run fetches articles
    Then no digest is delivered and the run ends with a failing exit status

  @AC-sources-5
  Scenario: A configuration naming one source behaves exactly as before
    Given a configuration that names a single source in the existing form
    When the run fetches articles
    Then only that source is fetched, as before this change

  @AC-sources-6
  Scenario: A wrong source list is caught before any network call
    Given the configured sources include an unknown name, the same name twice, or no name at all
    When the configuration is checked
    Then the problem is reported naming the offending entry
    And nothing is fetched
