# Acceptance scenarios for Substack, YouTube and blogs as sources (milestone M8).
#
# Authored before the ADR and before the code (constitution C10), from the accepted brief
# docs/product/brief-social-sources.md: its second and fourth properties ("the original
# stays available", "only allowed access"), its outcomes 3 and 5, and its answers to
# questions 2, 3, 5 and 6. They leave to the ADR how a source is configured, how a video
# is watched, how a paid post is read, and how text is bounded.
#
# Deliberately not claimed: that a video model's account of a video is accurate. Like a
# summary, it is model output about third-party content; these scenarios pin what is
# called, what is bounded and what is kept.

Feature: Substack, YouTube and blogs as sources
  As someone who follows their market in newsletters, videos and blogs
  I want Daily Scout to read the publications, channels and blogs I name
  So that I get what matters from them without opening those apps

  Background:
    Given a configured LLM provider and delivery platform

  @AC-pub-1 @happy-path
  Scenario: A Substack publication's posts are read with their text
    Given a Substack publication among the configured feeds
    When a run fetches it
    Then each new post becomes an article whose text is what the feed carries
    And the post is scored and summarised from that text

  @AC-pub-2
  Scenario: A paid Substack post without a login is read as its preview
    Given a paid Substack post and no Substack login configured
    When a run reads it
    Then it is scored and summarised from the preview the feed carries

  @AC-pub-3 @happy-path
  Scenario: With the reader's own login, paid posts are read in full
    Given the reader's Substack login is configured
    When a run reads a post from a substack.com publication that passed scoring
    Then the post's full text is read with that login and summarised
    And the login is never sent to any other host

  @AC-pub-4 @happy-path
  Scenario: A YouTube channel's videos are read from their title and description
    Given a YouTube channel among the configured feeds
    When a run fetches it
    Then each new video becomes an article with its title, description and link
    And no video model is called

  @AC-pub-5 @happy-path
  Scenario: With video analysis on, a relevant video is watched
    Given video analysis is enabled with a configured Gemini model
    When a video passes scoring
    Then the model is given the video's address and asked what it says
    And its account becomes the video's text, from which the video is summarised
    And the model's usage is reported like any other

  @AC-pub-6
  Scenario: Video analysis is bounded per run
    Given video analysis is enabled with a bound of videos per run
    When more videos than the bound pass scoring
    Then only the highest-scored are watched
    And the rest are summarised from their description

  @AC-pub-7
  Scenario: A video that cannot be watched keeps its description
    Given video analysis is enabled
    When the model fails or refuses for one video
    Then that video is summarised from its description
    And the run continues

  @AC-pub-8 @happy-path
  Scenario: A page's feed is found from its address
    Given the address of a blog, a Substack publication or a YouTube channel
    When the reader asks Daily Scout to find its feed
    Then it prints the feed entry to add to the configuration
    And nothing is written

  @AC-pub-9
  Scenario: A page without a feed is reported
    Given the address of a page that announces no feed
    When the reader asks Daily Scout to find its feed
    Then it says the page has no feed and exits with an error

  @AC-pub-10 @happy-path
  Scenario: An item's full text is kept and can be read later
    Given an article delivered or collected with its text
    When the reader produces a period report with text
    Then each article in it shows its stored text below its summary, as plain text
    And each still links the original

  @AC-pub-11
  Scenario: Kept text is bounded and pruned
    Given the configured bound on article text and the retention period
    When text is kept
    Then no article keeps more than the bound
    And text is removed with its article when the retention period ends, one year by default
