# Acceptance scenarios for optional full-article text (milestone M4).
#
# Authored before the ADR and before the code (constitution C10). They state what a reader
# gets when the tool reads the articles it selected, and what it must never do while
# reading them; they leave to the ADR which library extracts the text, how long it may be,
# and the configuration's spelling.
#
# Deliberately not claimed: that summaries become *better*. That is a judgement about LLM
# output, like relevance in reader-context.feature; these scenarios pin what the software
# controls — what reaches the model, what is fetched, and what happens when a page cannot
# or may not be read.

Feature: Summaries from the article itself
  As someone who reads the digest instead of every article
  I want summaries written from what the article says, not from the feed's teaser
  So that "why it matters" reflects the article, and a headline-only item is still summarised from substance

  Background:
    Given a configured source, LLM provider and delivery platform

  @AC-fulltext-1 @happy-path
  Scenario: With article text enabled, summaries are written from the article
    Given article text is enabled
    And an article selected for the digest whose page can be read
    When the digest is summarised
    Then the model is given the article's own text, bounded in length, alongside its title and source

  @AC-fulltext-2
  Scenario: Only the articles chosen for the digest are fetched
    Given article text is enabled
    When the run scores the fetched articles
    Then pages are fetched only for the articles that survived scoring, after scoring
    And no page is fetched for an article that did not make the digest

  @AC-fulltext-3
  Scenario: Off unless asked for
    Given a configuration that does not enable article text
    When the run fetches, scores, summarises and delivers
    Then no article page is fetched and the model sees what it saw before this change

  @AC-fulltext-4
  Scenario: A page that cannot be read falls back to the teaser
    Given article text is enabled
    And an article whose page errors, times out, is not HTML, or yields no readable text
    When the digest is summarised
    Then that article is summarised from its feed description as before
    And the run still delivers, logging that the page could not be read

  @AC-fulltext-5
  Scenario: A site that disallows it is not fetched
    Given article text is enabled
    And an article on a site whose robots.txt disallows the tool's user agent from that page
    When the digest is summarised
    Then the page is not fetched and the article is summarised from its feed description

  @AC-fulltext-6
  Scenario: A missing optional component is reported before any work
    Given article text is enabled
    But the component that extracts article text is not installed
    When the configuration is checked or a run starts
    Then it reports which optional install provides it
    And nothing is fetched or scored
