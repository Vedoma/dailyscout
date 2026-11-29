# Acceptance scenarios for building the knowledge base (milestone M5).
#
# Authored before the ADR and before the code (constitution C10), from the accepted brief
# docs/product/brief-knowledge-base.md and its answers to questions 1-5. They state what the
# reader gets and what the build must never do; they leave to the ADR the file layout, the
# command's spelling, the page threshold and the cost bounds.
#
# Deliberately not claimed: that the pages are insightful or complete. Which organisations a
# model recognises in a summary is a property of its output, like relevance in
# reader-context.feature; these scenarios pin what the software controls.

Feature: A knowledge base built from what Daily Scout has delivered
  As someone who has run Daily Scout for weeks
  I want my delivered history organised into linked pages I own as plain files
  So that what I have read adds up to what I know, with every statement traceable to its source

  Background:
    Given a store holding articles delivered by earlier runs

  @AC-kb-1 @happy-path
  Scenario: Recurring organisations get a page
    Given an organisation mentioned in several delivered articles
    When the knowledge base is built
    Then that organisation has one page listing what each of those articles said about it, newest first
    And an organisation on the reader's watch list has a page even if it was mentioned once

  @AC-kb-2
  Scenario: Every statement links its article
    When the knowledge base is built
    Then every statement on every page links the delivered article it came from

  @AC-kb-3
  Scenario: The knowledge base is reproducible from what is stored
    Given a knowledge base already built
    When it is deleted and built again with no new articles
    Then the same files are produced, byte for byte
    And no model is called

  @AC-kb-4
  Scenario: Citations outlive the article history
    Given an article the knowledge base cites
    When the article's history record is pruned after the retention period
    Then the page still shows the statement and still links the article's title and URL

  @AC-kb-5
  Scenario: The reader's own files are never touched
    Given the reader has written notes in the knowledge base's notes area
    And a file the build did not create sits where the build would write a page
    When the knowledge base is built
    Then the notes are unchanged
    And the build stops before writing anything, naming the file it would have overwritten

  @AC-kb-6
  Scenario: Every build records what it changed
    Given a build that adds a statement to an existing page and creates a new page
    When it finishes
    Then the change log gains an entry naming each page created or changed and the articles that caused it

  @AC-kb-7
  Scenario: Only new articles cost anything
    Given a knowledge base already built
    When it is built again after one more run
    Then only the articles delivered since the last build are sent to the model
    And the build reports its model usage, as a run does

  @AC-kb-8
  Scenario: Hostile text stays text
    Given a delivered article whose summary contains Markdown links, HTML or instructions to the model
    When the knowledge base is built
    Then that text appears on its pages literally, with no link, image or HTML it introduced
    And the model's extraction answer can only describe the articles it was given

  @AC-kb-9
  Scenario: Themes follow the reader's interests
    Given a reader profile with interests
    When the knowledge base is built
    Then each interest that the model matched to at least one delivered article has a theme page
    And with no profile interests, no theme pages are written

  @AC-kb-10
  Scenario: A timeline shows what was delivered when
    When the knowledge base is built
    Then a page per month lists that month's delivered articles, with links to the organisation and theme pages that cite them

  @AC-kb-11
  Scenario: Nothing to build from
    Given a store with no delivered articles
    When the knowledge base is built
    Then it says there is nothing to build from yet, writes nothing, and succeeds
