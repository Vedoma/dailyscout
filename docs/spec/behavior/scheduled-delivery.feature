# Acceptance scenarios for collecting continuously and delivering on a schedule
# (milestone M7).
#
# Authored before the ADR and before the code (constitution C10), from the accepted brief
# docs/product/brief-social-sources.md: its first property ("collect continuously, deliver
# on a schedule"), its outcome 2 ("nothing important is lost between reports") and its
# answer to question 4 (the schedule is configurable, daily by default). They leave to the
# ADR the configuration's spelling, where collected articles are kept, and how many a
# scheduled delivery holds.
#
# The run is still started by the reader's scheduler (cron, a CI schedule); Daily Scout
# does not become a service. "A run" below is one such start.

Feature: Collecting every run, delivering on the reader's schedule
  As someone who wants their market's news weekly or monthly, not every day
  I want every run to collect what is relevant and keep it until my delivery is due
  So that a weekly or monthly digest covers the whole period, not one day of it

  Background:
    Given a configured source, LLM provider and delivery platform

  @AC-schedule-1 @happy-path
  Scenario: Without a schedule, nothing changes
    Given a configuration that sets no delivery schedule
    When a run finds relevant articles
    Then it delivers a digest of them, as before
    And it records them as delivered, as before

  @AC-schedule-2 @happy-path
  Scenario: A run before the delivery is due collects without delivering
    Given a weekly schedule whose delivery is not yet due
    When a run finds relevant articles
    Then it scores and summarises them and keeps them as collected
    And it delivers nothing
    And the log says when the next delivery is due

  @AC-schedule-3 @happy-path
  Scenario: The first run on or after the delivery day delivers the period
    Given articles collected by runs since the last delivery
    When a run starts after the schedule's delivery time
    Then it delivers one digest drawn from everything collected since the last delivery
    And the digest says which period it covers
    And the articles it delivers are recorded as delivered

  @AC-schedule-4
  Scenario: A missed run delays the delivery but does not skip it
    Given a weekly schedule whose delivery day passed with no run
    When the next run starts, a day late
    Then it delivers the period's digest
    And the following delivery is due on the next scheduled day, not a week after the late one

  @AC-schedule-5
  Scenario: An article is collected once
    Given an article collected by an earlier run of the same period
    When a later run fetches it again
    Then it is not scored, summarised or kept a second time

  @AC-schedule-6
  Scenario: Articles left out of a scheduled digest are not lost
    Given more collected articles in the period than one digest holds
    When the period's digest is delivered
    Then the digest holds the highest-scored of them
    And a period report covering those days includes every article collected in them
    And an article left out of the digest is not delivered in the next period's digest

  @AC-schedule-7
  Scenario: A failed delivery keeps the period for the next run
    Given a period's digest is due
    When its delivery fails
    Then nothing is recorded as delivered
    And the next run delivers the same period, together with what it collected since

  @AC-schedule-8
  Scenario: Nothing collected in a period
    Given a delivery is due and no relevant article was collected since the last one
    When a run starts
    Then no digest is delivered
    And the log says the period had nothing to deliver

  @AC-schedule-9
  Scenario: The reader checks when the next delivery is
    Given a configuration with a schedule
    When the reader runs the configuration check
    Then it shows the schedule and the date of the next delivery

  @AC-schedule-10
  Scenario: A schedule the store cannot support is refused before fetching
    Given a store adapter that cannot keep collected articles
    And a schedule other than daily
    When a run starts
    Then it fails before fetching, naming the store and the schedule
