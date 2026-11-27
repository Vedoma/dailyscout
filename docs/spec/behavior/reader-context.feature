# Acceptance scenarios for reader context (milestone M3).
#
# Authored before the implementation and before the profile ADR, for the same reason as the
# period-report scenarios: they state what a reader gets, not the shape of the configuration
# that delivers it, so the decision has to satisfy them rather than redefine them.
#
# What is and is not testable here, stated rather than glossed. Whether a stated profile
# produces *better* relevance is a judgement about an LLM's output, and how to measure it is
# the one question the brief left open (PRD Objective 3). These scenarios therefore pin what
# the software controls: that the reader's situation reaches the model, that it is the thing
# articles are judged against, and that its effect is visible and explainable. They do not
# claim the model judges well — that claim needs a measurement nobody has agreed yet.

Feature: Reader context
  As someone accountable for a sector
  I want to describe my situation once
  So that articles are judged against what I am working on, not general interest

  Background:
    Given a configured set of RSS feeds
    And a configured LLM provider and delivery platform

  @AC-context-1 @happy-path
  Scenario: Articles are judged against the reader's stated situation
    Given the reader has described their role, their sector and what interests them
    When articles are scored
    Then the reader's description is what each article is judged against

  @AC-context-2
  Scenario: The reader can say what to ignore
    Given the reader has listed topics they do not want
    When articles are scored
    Then articles about those topics are judged as not relevant to this reader

  @AC-context-3
  Scenario: Named organisations are watched
    Given the reader has named organisations they want to follow
    When an article concerns one of them
    Then the scoring treats that as relevant to this reader

  @AC-context-4
  Scenario: Without a description, articles are judged for general interest
    Given the reader has not described their situation
    When articles are scored
    Then they are judged for general interest to a professional reader
    And no particular country, region or industry is assumed
    # Pinning a correction: before M3 the unconfigured default silently judged every reader
    # as a Polish/European tech-newsletter audience and scored US-only news down.

  @AC-context-5
  Scenario: An existing configuration keeps working
    Given a configuration written before reader profiles existed
    When the digest run completes
    Then the situation it described is still what articles are judged against
    And the reader is told how to move to the newer form

  @AC-context-6
  Scenario: A malformed description is reported before anything runs
    Given a description of the reader's situation with a value of the wrong kind
    When the configuration is checked
    Then the problem is reported, naming the field
    And nothing is fetched or scored

  @AC-context-7
  Scenario: A report says why each article was selected
    Given articles were delivered with a reason for their selection
    When a report is requested
    Then each article in the report shows why it was selected
    # The reason is already produced by the scoring step and stored, but has never been
    # shown to anyone (PRD US-005). A report is where it belongs: it is a document read
    # deliberately, not a notification skimmed in a channel.

  @AC-context-8
  Scenario: A change in output can be traced to a change in the description
    Given the reader's description lives in the configuration file
    When the description is changed
    Then the change is visible wherever the configuration is versioned
