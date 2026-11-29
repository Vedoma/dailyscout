# Acceptance scenarios for untrusted source content (technical-spec §5).
#
# Authored before the ADR and before the code (constitution C10). Feed items, Hacker News
# posts and fetched article pages are written by people the reader never chose to trust,
# and they reach both the model's prompts and, through it, the delivered message. These
# scenarios state what the software controls: how that content is presented to the model,
# what the model's answer is allowed to change, and what the reader's channel can be made to
# show. The ADR decides the delimiters, the validation rules and the per-platform escaping.
#
# Deliberately not claimed: that the model can never be steered. Whether a model follows an
# instruction hidden in an article is a property of the model; these scenarios bound what a
# steered model can do.

Feature: Untrusted source content stays data
  As someone whose channel receives the digest
  I want text from feeds and pages to be shown as text, never obeyed or rendered as markup
  So that a hostile article cannot ping my whole channel, plant a link, or reorder the digest

  Background:
    Given a configured source, LLM provider and delivery platform

  @AC-untrusted-1 @happy-path
  Scenario: Source content reaches the model marked as data
    Given an article whose title or text contains instructions to the model
    When the article is scored or summarised
    Then the prompt presents the article's fields inside markers that say they are untrusted data
    And the article's content cannot close those markers early or start a new article

  @AC-untrusted-2
  Scenario: The model's answer can only describe the articles it was given
    Given the model answers with an article number that is zero, negative, out of range or repeated
    When the answer is applied
    Then that entry is ignored and logged
    And every other article keeps the score, reason and summary that were given for it
    And no article appears in the digest more than once

  @AC-untrusted-3
  Scenario: A score outside the scale is not trusted
    Given the model answers with a score that is not a number from 0 to 10
    When the answer is applied
    Then that article is treated as unscored and left out of the digest
    And the other articles in its batch are kept

  @AC-untrusted-4
  Scenario: Delivered text cannot add link markup or mentions
    Given an article whose title or summary contains the delivery platform's link or mention syntax
    When the digest is delivered to Slack, Microsoft Teams or Google Chat
    Then that syntax is shown as text
    And no mention notifies anyone and no link markup takes effect

  @AC-untrusted-5
  Scenario: A report cannot be made to load or link anything
    Given a stored article whose title, summary or reason contains Markdown or HTML
    When a period report is rendered
    Then that text is shown literally, with no link, image, HTML or heading it introduced

  @AC-untrusted-6
  Scenario: Only web links are made clickable
    Given an article whose link is not an http or https URL
    When the digest or a report is rendered
    Then the article is shown without a clickable link
