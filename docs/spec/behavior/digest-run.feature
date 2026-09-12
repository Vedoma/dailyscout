# Characterization scenarios for the v0.4.0 digest run.
#
# HONEST NOTE ON C10. The constitution requires behaviour to be specified *before* it is
# built. These scenarios do not meet that bar and cannot: the behaviour shipped at v0.4.0,
# before SDD was adopted. They are characterization scenarios — they pin what the system
# already does, verified against the source, so that future deltas have a baseline to change
# deliberately rather than by accident.
#
# C10 applies in full to NEW behaviour from here on: scenarios first, then the code.
#
# Every scenario below was confirmed against the v0.4.0 source. Where the behaviour is
# surprising it is pinned anyway, with a comment — pinning a wart is how a later change to
# it becomes visible in review instead of silent.

Feature: Daily digest run
  As someone tracking a sector
  I want one command to fetch, filter and deliver a curated digest
  So that I do not have to read every source myself

  Background:
    Given a configured set of RSS feeds
    And a configured LLM provider and delivery platform

  @AC-digest-1 @happy-path
  Scenario: Delivering a digest end to end
    Given the feeds return articles published within the recency window
    And the LLM scores some of them at or above the minimum relevance score
    When the digest run completes
    Then the surviving articles are summarised
    And the digest is delivered to the configured platform
    And the run reports success

  @AC-digest-2
  Scenario: Only sufficiently relevant articles reach the digest
    Given the LLM scores one article above the minimum relevance score
    And it scores another below that threshold
    And it categorises a third as "Skip"
    When the digest run completes
    Then only the article scoring above the threshold appears in the digest

  @AC-digest-3
  Scenario: The digest is capped and ordered by relevance
    Given more articles survive filtering than the configured story limit
    When the digest run completes
    Then the digest contains no more articles than the configured limit
    And the articles appear in descending order of relevance score

  @AC-digest-4
  Scenario: Every delivered article carries its source link
    Given at least one article survives filtering
    When the digest is rendered for delivery
    Then each article in the digest links to the article it came from
    # Constitution C12: a generated claim carries its source. Verified for all four
    # delivery adapters. A change that dropped these links would breach C12.

  @AC-digest-5
  Scenario: A dry run previews without delivering
    Given the run is started in dry-run mode
    When filtering completes
    Then the filtered articles are printed for review
    And no digest is delivered
    And no summarisation is performed
    # Dry-run also skips construction of the delivery adapter, so it runs without
    # delivery credentials present.

  @AC-digest-6
  Scenario Outline: Reporting failure without delivering a partial digest
    Given <condition>
    When the digest run completes
    Then the run reports failure
    And no digest is delivered

    Examples:
      | condition                                              |
      | the feeds return no articles                           |
      | no article survives filtering                          |
      | a required credential for the chosen adapter is missing |
      | the delivery platform rejects the digest               |

  @AC-digest-7
  Scenario: Duplicate articles are collapsed within a run
    Given two feeds publish the same article at the same link
    And a third feed publishes it under an identically worded title
    When the articles are fetched
    Then the article is considered only once
    # Deduplication state is per-invocation only. Across two runs over overlapping
    # windows the same article WILL be delivered again — pinned in @AC-digest-8.

  @AC-digest-8 @superseded
  Scenario: Articles recur across overlapping runs
    Given a digest run has already delivered an article
    And the tool keeps no state between runs
    When another run covers a window that still includes that article
    Then the article is delivered again
    # SUPERSEDED by @AC-memory-1 (TASK-008, milestone M1).
    #
    # This scenario was written to pin a known v0.4.0 limitation precisely so that a
    # later change to it would have to surface in review rather than pass unnoticed.
    # That is what happened: PRD US-006 contradicts it, and the memory work reverses it.
    #
    # It is kept, not deleted, with its precondition made explicit — it remains true of
    # a build with no store, and the record of what changed is worth more than a tidy
    # file. Once persistence ships it applies to no supported configuration.

  @AC-digest-9
  Scenario: One failing feed does not abort the run
    Given one configured feed is unreachable
    And the remaining feeds return articles normally
    When the articles are fetched
    Then the run continues with the articles from the reachable feeds
