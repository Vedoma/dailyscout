# Acceptance scenarios for what the knowledge base learns from (milestone M12).
#
# Authored before ADR-0031 and before the code (constitution C10), from the accepted brief
# docs/product/brief-research-assistant.md: its outcomes 1 (coverage) and 2 (key
# information). They state which articles reach the knowledge base, what is kept about each,
# and what must not change for a reader who opts out; they leave to the ADR the setting's
# spelling, the bound, the schema and the page layout.
#
# Deliberately not claimed: that the topics and places a model names are correct. As in
# knowledge-base.feature, the scenarios pin what the software controls: what the model is
# given, what is accepted from its answer, and what is stored and rendered.

Feature: What the knowledge base learns from
  As a reader who asks the knowledge base about a field
  I want it to learn from everything a run judged relevant, and to keep what each article
  is about and where it happens
  So that answers about trends and regions rest on more than the digest

  @AC-kbinfo-1 @happy-path
  Scenario: Relevant articles the digest left out reach the knowledge base
    Given the reader has chosen that the knowledge base learns from every relevant article
    And a daily run scores more articles as relevant than its digest holds
    When the run delivers its digest
    Then the relevant articles the digest left out are kept, up to the run's bound
    And no summary is written for them
    And the next knowledge-base build extracts them as well as the delivered articles

  @AC-kbinfo-2
  Scenario: By default the knowledge base learns from the digest alone
    Given the reader has not chosen otherwise
    When a daily run delivers its digest and the knowledge base is built
    Then only the delivered articles are extracted, as before this milestone

  @AC-kbinfo-3
  Scenario: An article kept for the knowledge base never reaches a digest
    Given articles kept for the knowledge base but never delivered
    When later runs deliver, daily or on a schedule
    Then none of those articles appears in a digest
    And none is reported as delivered

  @AC-kbinfo-4 @happy-path
  Scenario: Each article's topics and places are kept, each with what it says
    Given an article about a new diagnostic test for dogs approved in Germany
    When the knowledge base is built
    Then the article's topics are stored, each with one sentence of what it says about it
    And the places it concerns are stored, each with one sentence of what happens there

  @AC-kbinfo-5
  Scenario: A place belongs to a world area
    Given articles whose places are a country, a group of countries and the whole world
    When the knowledge base is built
    Then each known place is assigned its world area by Daily Scout, not by the model
    And a place Daily Scout does not know is kept under its own name, in no area

  @AC-kbinfo-6
  Scenario: A malformed topic or place is ignored and the rest still counts
    Given the model's answer names a topic of several hundred characters
    When the answer is validated
    Then that topic is ignored and logged
    And the article's other topics, places and organisations are kept

  @AC-kbinfo-7
  Scenario: Topics and areas get pages
    Given a topic mentioned by at least as many articles as the page threshold
    And articles concerning places in Europe
    When the knowledge base is built
    Then a page lists that topic's articles, newest first, with what each says
    And a page for Europe lists its places and their articles
    And the index links both

  @AC-kbinfo-8
  Scenario: A knowledge base built before this milestone keeps working
    Given a store whose knowledge base was built by an earlier version
    When it is opened by this version
    Then it is migrated in place
    And every earlier extraction, citation and page is kept
    And articles already extracted are not sent to the model again

  @AC-kbinfo-9
  Scenario: Kept articles are pruned like history, and what the knowledge base cites stays
    Given articles kept for the knowledge base older than the retention period
    When a run prunes history
    Then those articles are pruned
    And the citations of the ones already extracted remain
