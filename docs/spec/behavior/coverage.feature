# Acceptance scenarios for coverage and for impact on request (milestone M13).
#
# Authored before ADR-0036 and before the code (constitution C10), from the accepted brief
# docs/product/brief-impact.md: its outcomes 4 (accountable silence) and 5 (on request).
# Every number here is counted by code; none is written by a model.

Feature: What Daily Scout checked, and what it found for a stake
  As a reader who relies on not being told
  I want to see what was checked when nothing is reported
  So that I can tell "all quiet" from "not looking"

  Background:
    Given a reader with stakes

  @AC-coverage-1 @happy-path
  Scenario: A quiet period says what was checked
    Given 312 articles read from 46 sources since the last digest, none affecting a stake
    When the digest is due and there is nothing to deliver
    Then a short note says that nothing affected the reader's stakes
    And it gives the number of articles read and of sources that answered

  @AC-coverage-2
  Scenario: A source that failed is named
    Given 2 of 46 sources did not answer in any run since the last digest
    When a digest or a quiet note is delivered
    Then it says that 44 of 46 sources answered and names the 2

  @AC-coverage-3 @error
  Scenario: Quiet is never reported when Daily Scout could not look
    Given no source answered, or no article could be scored
    When the digest is due
    Then the note says that Daily Scout could not check
    And it does not say that nothing happened
    And the run ends as failed

  @AC-coverage-4
  Scenario: Near misses are counted and can be read
    Given 3 articles that seemed to concern a stake and were judged not to affect it
    When a digest or a quiet note is delivered
    Then it says that 3 articles came close
    And the reader can list them, each with the reason it was set aside

  @AC-coverage-5
  Scenario: What was left out is stated
    Given more articles to judge than the run's limit
    When the digest is delivered
    Then it says how many were not judged

  @AC-coverage-6
  Scenario: A quiet run is a successful run
    Given a run that read its sources and found nothing for the reader
    When the run ends
    Then it succeeds

  @AC-coverage-7 @happy-path
  Scenario: The reader asks what has affected a stake
    Given impacts recorded for "Clinic app in Germany" since March
    When the reader asks what has affected it since March
    Then they are listed newest first, each with its level, its quote and its links
    And no model is called

  @AC-coverage-8
  Scenario: The knowledge base keeps a page for each stake
    Given impacts recorded for a stake
    When the knowledge base is built
    Then the stake has a page listing them by date
    And every entry links the articles it rests on

  @AC-coverage-9
  Scenario: A question can name a stake
    Given a question that mentions "Clinic app in Germany"
    When the knowledge base is asked
    Then the search uses what the stake depends on, not only its name

  @AC-coverage-10
  Scenario: A connected agent can ask too
    Given an agent connected to the MCP server
    When it asks what has affected a stake
    Then it receives the impacts and what was checked, as data
    And nothing is changed
