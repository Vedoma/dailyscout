# Acceptance scenarios for memory (TASK-008, milestone M1).
#
# These are authored BEFORE the store exists, which is the point (constitution C10).
# Unlike digest-run.feature — characterization scenarios written after the fact, because
# that behaviour shipped before SDD was adopted — these define what the implementation
# must satisfy. TASK-010 and TASK-011 are written against them, not the reverse.
#
# Deliberately declarative: they say what a reader observes, never which storage engine
# is used. That decision is TASK-009's, and a scenario that named SQLite would have to be
# rewritten if the ADR chose otherwise — which would make it a description of the code
# rather than an agreement about behaviour.

Feature: Memory across runs
  As someone tracking a sector over time
  I want the tool to remember what it has already shown me
  So that each digest tells me what is new, and a period can be reported on

  Background:
    Given a configured set of RSS feeds
    And a configured LLM provider and delivery platform

  @AC-memory-1 @happy-path
  Scenario: An article delivered once is not delivered again
    Given a digest run has delivered an article
    When a later run covers a window that still includes that article
    Then that article is not delivered again
    And any article not previously delivered still is
    # Supersedes the v0.4.0 behaviour pinned as @AC-digest-8, which recorded the opposite
    # as accepted. PRD US-006.

  @AC-memory-2
  Scenario: Only delivered articles count as seen
    Given a run fetched an article but failed before delivering it
    When a later run covers a window that still includes that article
    Then that article is delivered
    # "Seen" must mean delivered, not merely fetched. Otherwise a failed delivery
    # silently loses stories no one ever read — a far worse failure than a duplicate.

  @AC-memory-3
  Scenario: A first run on an empty store behaves as it always did
    Given no previous run has been recorded
    When a digest run completes
    Then every relevant article is delivered
    # Adding memory must not change the experience of a first-time user.

  @AC-memory-4
  Scenario: Within-run deduplication still holds
    Given two feeds publish the same article at the same link
    When the articles are fetched
    Then the article is considered only once
    # The guarantee @AC-digest-7 already makes; memory must not weaken it.

  @AC-memory-5
  Scenario: A run's articles, scores and summaries are retained
    Given a digest run has completed
    When the stored history is inspected
    Then the articles it delivered are present with their scores and summaries
    # What makes period reporting possible at all (milestone M2).

  @AC-memory-6
  Scenario: History older than the retention bound is removed
    Given stored history containing records older than the retention bound
    When a digest run completes
    Then those records are no longer retained
    And records inside the bound are still retained
    # A 90-day default means nothing unless something enforces it; an unattended
    # install must not grow without limit. PRD NFR-009.

  @AC-memory-7
  Scenario: A pruning failure does not fail an otherwise successful run
    Given stored history that cannot be pruned
    When a digest run otherwise succeeds
    Then the digest is still delivered
    And the run reports success
    # Housekeeping must never cost the user their digest.

  @AC-memory-8
  Scenario: A store that cannot be used fails the run loudly
    Given the configured store location cannot be written to
    When a digest run is attempted
    Then the run reports failure
    And the reason names the store
    # The alternative — silently continuing without memory — would re-deliver
    # everything and look like a bug in deduplication rather than a storage problem.
