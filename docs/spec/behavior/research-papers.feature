# Acceptance scenarios for research papers as a source.
#
# Authored before the ADR and before the code (constitution C10), from the owner's answers
# of 2026-12-12 (issue #502): the first delivery reads catalogs that publish feeds plus
# Crossref; the reader picks disciplines from a list Daily Scout ships; papers are mixed
# into the normal digest. They leave to the ADR which catalogs serve which discipline,
# how they are queried, and the bound's default.
#
# A busy discipline announces hundreds of papers a day, and every article fetched is
# scored by the model. These scenarios pin that the reading is bounded, that a revised
# paper is not news, and that every paper in the digest links to the paper itself.

Feature: Research papers as a source
  As someone who follows the research in their field
  I want Daily Scout to read the new papers of the disciplines I pick
  So that the relevant ones reach me with the news, without my watching preprint servers

  Background:
    Given a configured LLM provider and delivery platform

  @AC-paper-1 @happy-path
  Scenario: The picked disciplines' new papers become articles
    Given research papers are a configured source with the disciplines "ai" and "chemistry"
    When a run fetches papers
    Then each paper those disciplines' catalogs listed in the run's window becomes an article
    And it carries the paper's title, its abstract, the catalog's name and a link to the paper

  @AC-paper-2
  Scenario: An unknown discipline is refused, naming the valid ones
    Given research papers are a configured source with a discipline Daily Scout does not ship
    When the reader checks the configuration
    Then the check fails, naming the unknown discipline and listing the valid ones

  @AC-paper-3
  Scenario: Papers without disciplines are refused
    Given research papers are a configured source with no disciplines
    When the reader checks the configuration
    Then the check fails, saying at least one discipline is needed

  @AC-paper-4 @happy-path
  Scenario: Papers compete with the news for the same digest
    Given research papers and a news feed are both configured sources
    When a run scores what it fetched
    Then papers and news stories are judged against the same reader profile
    And the digest holds whichever are most relevant, in its usual layout

  @AC-paper-5
  Scenario: A paper is summarised from its abstract
    Given a paper that made the digest
    When its summary is written
    Then it is written from the paper's abstract
    And the paper's page is not fetched for it

  @AC-paper-6
  Scenario: A revised paper is not news again
    Given a catalog that lists a new version of a paper it listed before
    When a run fetches papers
    Then the new version does not become an article

  @AC-paper-7
  Scenario: A paper listed late is still read
    Given a catalog that lists a paper a day or more after the date the paper carries
    When a run fetches papers within the run's window of the listing
    Then the paper becomes an article

  @AC-paper-8 @happy-path
  Scenario: Reading is bounded per run and shared between catalogs
    Given a bound on papers read per run
    And the picked disciplines' catalogs listed more papers than the bound in the window
    When a run fetches papers
    Then no more papers than the bound become articles
    And each catalog contributes before any contributes a second share
    And the log says how many papers were left out

  @AC-paper-9
  Scenario: A catalog that fails does not stop the run
    Given one of the picked disciplines' catalogs does not answer
    When a run fetches papers
    Then the other catalogs' papers still become articles
    And the log names the catalog that failed

  @AC-paper-10
  Scenario: Catalogs are read within their published limits
    Given a catalog that publishes a rate limit
    When a run fetches papers from it
    Then its requests stay within that limit
    And the contact address the reader configured for it, if any, is sent to that catalog only

  @AC-paper-11
  Scenario: The digest names the catalog and links to the paper
    Given a paper that made the digest
    When the digest is delivered
    Then the paper's item shows its summary and the catalog's name
    And it links to the paper's own page, where its abstract and full text are
