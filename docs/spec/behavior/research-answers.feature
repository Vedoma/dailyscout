# Acceptance scenarios for research answers and trends (milestone M12).
#
# Authored before ADR-0032 and before the code (constitution C10), from the accepted brief
# docs/product/brief-research-assistant.md: its outcomes 3 (trends without a model) and 4
# (research answers). They extend knowledge-base-asking.feature, whose scenarios still hold:
# every sentence shown cites an article the model was given, and asking never writes.
#
# Deliberately not claimed: that answers or suggestions are good. That is a property of the
# model's output. The scenarios pin what the software controls: how the question widens the
# search, which articles are selected, what is computed in code and shown as such, and that
# nothing reaches the reader without a source.

Feature: Research answers and trends
  As a reader who follows a field
  I want to ask about trends and regions and get an organised, sourced answer
  So that I learn what my reading says about where the field is going, and what to do

  Background:
    Given a knowledge base with topics and places

  @AC-research-1 @happy-path
  Scenario: A question finds articles that use other words for the same thing
    Given articles about "companion animals" and "canine vaccines"
    And none of them contains the words "pet health"
    When the reader asks about trends in pet health care
    Then the question is first turned into search terms by one small model call
    And those articles are selected

  @AC-research-2
  Scenario: Planning fails and the question is still answered
    Given the planning call fails or returns nothing usable
    When the reader asks a question
    Then the failure is logged
    And the articles are selected by the question's own words, as before this milestone

  @AC-research-3
  Scenario: A question about the present is answered from recent articles
    Given articles from the last month and from a year ago
    When the reader asks about current trends
    Then the answer is drawn from recent articles first
    And the answer states the period its articles span

  @AC-research-4 @happy-path
  Scenario: A question across regions draws on each region it names
    Given articles about AI in healthcare in Europe, North America and Asia-Pacific
    And many more of them from North America than from the others
    When the reader asks how the regions differ
    Then the articles given to the model include each of those regions
    And the answer is organised in sections

  @AC-research-5
  Scenario: The answer says what it is based on, computed by Daily Scout
    When an answer is shown
    Then it states how many articles it drew on, the period they span and how many concern
      each world area
    And those figures are counted from the store, not written by the model
    And an area the question named with no articles is stated as having none

  @AC-research-6 @happy-path
  Scenario: Suggestions are shown apart from findings, each with its evidence
    Given a question that asks what the reader could apply
    When the model's answer includes suggestions
    Then they are shown after the findings, labelled as Daily Scout's inference from the
      cited articles
    And each suggestion lists the articles it builds on
    And a suggestion citing no article it was given is not shown

  @AC-research-7 @happy-path
  Scenario: What is rising is counted, without a model
    Given topics mentioned in the knowledge base over the last two periods
    When the reader asks for trends
    Then topics are ranked by how much more often recent articles mention them than earlier
      ones
    And each topic shows both counts and its most recent articles
    And no model is called

  @AC-research-8
  Scenario: Trends narrowed to a subject or an area
    When the reader asks for trends about veterinary medicine in Europe
    Then only articles matching those words and concerning Europe are counted

  @AC-research-9
  Scenario: A connected agent gets the same answers and trends
    Given an agent connected to the knowledge base's MCP server
    When it asks a question or asks for trends
    Then it receives the same sections, suggestions, figures and citations the command shows
    And nothing is written

  @AC-research-10
  Scenario: A reader who turns planning off pays nothing for a question that matches nothing
    Given the reader has turned question planning off
    And a question that shares no words with any stored article
    When the reader asks it
    Then no model is called
    And the reader is told the knowledge base holds nothing about it
