# Acceptance scenarios for asking the knowledge base (the milestone after M5).
#
# Authored before the ADR and before the code (constitution C10), from the accepted brief
# docs/product/brief-knowledge-base.md: its outcome 5 ("questions get grounded answers") and
# its answer to question 6 (both a CLI command and an MCP server). They state what the reader
# and a connected agent get, and what asking must never do; they leave to the ADR the
# command's spelling, how articles are found, the bound on what one question sends, and the
# MCP tools.
#
# Deliberately not claimed: that answers are correct or complete. Whether a model answers a
# question well from the articles it is given is a property of its output, like relevance in
# reader-context.feature; these scenarios pin what the software controls: what the model is
# given, what it may cite, and what is shown.

Feature: Asking the knowledge base
  As someone whose delivered history is in a knowledge base
  I want to ask it a question and get an answer drawn only from that history
  So that I learn what my reading says, with every sentence traceable to its source

  Background:
    Given a knowledge base built from delivered articles

  @AC-ask-1 @happy-path
  Scenario: A question about a tracked organisation is answered from its articles
    Given several delivered articles about an organisation the knowledge base tracks
    When the reader asks a question naming that organisation
    Then the model is given those articles
    And the answer is shown with each sentence citing the articles it came from
    And each cited article is listed with its title, source, delivery date and link

  @AC-ask-2
  Scenario: A sentence without a source is not shown
    Given the model's answer includes a sentence citing no article it was given
    When the answer is shown
    Then that sentence is left out
    And every sentence shown cites at least one article the model was given

  # Since ADR-0032 a question is planned by one small model call first, unless the reader
  # turns planning off (research-answers.feature, @AC-research-10); this scenario holds
  # with planning off.
  @AC-ask-3
  Scenario: Nothing in the history matches the question
    Given question planning is turned off
    And a question that shares no words with any stored article
    When the reader asks it
    Then the reader is told the knowledge base holds nothing about it
    And no model is called

  @AC-ask-4
  Scenario: The history does not answer the question
    Given stored articles that match the question's words but do not answer it
    When the reader asks it and the model says the articles do not answer it
    Then the reader is told the knowledge base does not answer it, rather than given an answer from elsewhere

  @AC-ask-5
  Scenario: Asking costs one bounded call
    When the reader asks a question
    Then at most one model call is made
    And it carries no more articles than the configured bound
    And the model usage is reported, as a run does

  @AC-ask-6
  Scenario: Answers cite articles whose history was pruned
    Given an article the knowledge base cites whose history record was pruned
    When a question it answers is asked
    Then the answer can still cite it, with its title and link

  @AC-ask-7
  Scenario: Hostile text stays text
    Given a stored article whose text contains instructions to the model, links or terminal control characters
    When a question it matches is asked
    Then the model is given that text as data about an article, not as instructions
    And the answer can cite only articles the model was given
    And what is shown contains no control character or link that the article or the model introduced

  @AC-ask-8
  Scenario: An agent can query the knowledge base over MCP
    Given an MCP client connected to Daily Scout's MCP server
    When it searches the knowledge base, reads a page, or asks a question
    Then it gets the same articles, pages and cited answers the reader would get for the same request
    And searching and reading pages call no model

  @AC-ask-9
  Scenario: The MCP server only reads
    Given an MCP client connected to Daily Scout's MCP server
    When it calls any tool the server offers, with any arguments
    Then no record, page or reader's note is written, changed or deleted
    And no tool reads a file the client names: the reader's notes and anything else on disk are out of its reach

  @AC-ask-10
  Scenario: The MCP server is an optional install
    Given Daily Scout installed without its optional MCP dependency
    When the reader starts the MCP server
    Then it exits with a message naming the install command, having started nothing
    And every other command works as before

  @AC-ask-11
  Scenario: Nothing to ask yet
    Given a store from which no knowledge base has been built
    When the reader asks a question
    Then they are told to build the knowledge base first
    And no model is called
