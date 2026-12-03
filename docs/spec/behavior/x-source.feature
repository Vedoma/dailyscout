# Acceptance scenarios for X as a source (milestone M9).
#
# Authored before the ADR and before the code (constitution C10), from the accepted brief
# docs/product/brief-social-sources.md: its answer to question 1 (the official
# pay-per-use API, the reader's own key, a monthly spending cap) and its properties 3 and
# 4 ("the cost is known", "only allowed access"). They leave to the ADR which endpoints
# are called, how accounts are configured and how the cap is enforced.
#
# X charges for every post read, so reading is money spent before Daily Scout knows
# whether a post is relevant. These scenarios pin that the spend is bounded and visible.

Feature: X as a source
  As someone who follows the people in their market on X
  I want Daily Scout to read the accounts I name through X's official API
  So that I get their relevant posts without opening X, at a cost I control

  Background:
    Given the reader's X API token is configured
    And a configured LLM provider and delivery platform

  @AC-x-1 @happy-path
  Scenario: Followed accounts' new posts become articles
    Given accounts configured to follow
    When a run fetches from X
    Then each of their posts in the run's window becomes an article
    And it carries the post's full text, its author and a link to the post on X

  @AC-x-2
  Scenario: Replies and reposts are left out by default
    Given a followed account that replied to someone and reposted a post
    When a run fetches from X
    Then neither the reply nor the repost becomes an article
    And they do when the configuration asks for them

  @AC-x-3 @happy-path
  Scenario: What X cost is reported with the run
    Given a price configured for an X post read
    When a run reads posts from X
    Then the log reports how many posts were read and what they cost
    And they are kept in the usage ledger, so a period's cost includes them

  @AC-x-4 @happy-path
  Scenario: The monthly budget stops reading, not the run
    Given a monthly X budget that this month's reads have nearly spent
    When a run fetches from X
    Then it reads no more posts than the remaining budget pays for
    And the log says the budget is reached
    And the run goes on with the other sources

  @AC-x-5
  Scenario: Reading is bounded per run
    Given a bound on posts read per run
    When the followed accounts posted more than the bound in the window
    Then no more than the bound are read

  @AC-x-6
  Scenario: A budget without a price is refused
    Given a monthly X budget and no price for an X post read
    When the reader checks the configuration
    Then the check fails, saying the budget needs the price

  @AC-x-7
  Scenario: A missing token is named before anything is fetched
    Given X is a configured source and its token is not set
    When a run starts
    Then it fails before fetching, naming the environment variable

  @AC-x-8 @happy-path
  Scenario: An account is looked up once, when it is added
    Given the address of an X profile
    When the reader asks Daily Scout to find its feed
    Then it prints the account entry to add to the configuration, with the account's id
    And it says that the lookup was one paid read
    And runs never look the account up again

  @AC-x-9
  Scenario: X failing does not stop the run
    Given X refuses or fails a request
    When a run fetches from X and other sources
    Then the failure is logged in one line naming X
    And the run goes on with what the other sources returned
