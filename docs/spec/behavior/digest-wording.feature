# Acceptance scenarios for how a delivered digest names itself.
#
# Authored before the code (constitution C10), with CHANGE-0015. A digest used to be headed
# "Daily Tech & Business Digest" whatever the reader follows, and Slack's footer said
# "🤖 Curated by Daily Scout". The reader now describes their own field, so the heading
# names Daily Scout and the period instead of a topic.
#
# The section headings inside the digest name the model's categories and are not covered
# here.

Feature: A digest is headed with Daily Scout and the period it covers
  As someone who follows a field that may be neither tech nor business
  I want my digest headed with Daily Scout and its date
  So that the heading never names a topic my digest does not cover

  @AC-wording-1 @happy-path
  Scenario: A daily digest is headed with Daily Scout and the day
    Given no delivery schedule is configured
    When the digest is delivered on 10 December 2026
    Then it is headed "Daily Scout digest — 10 December 2026"
    And an emailed digest has that heading as its subject

  @AC-wording-2
  Scenario Outline: A scheduled digest is headed with its schedule and period
    Given a <schedule> delivery schedule
    When the digest covering <start> to <end> is delivered
    Then it is headed "<heading>"

    Examples:
      | schedule | start            | end              | heading                                                      |
      | weekly   | 24 November 2026 | 30 November 2026 | Daily Scout weekly digest — 24–30 November 2026              |
      | weekly   | 24 November 2026 | 1 December 2026  | Daily Scout weekly digest — 24 November – 1 December 2026    |
      | monthly  | 1 December 2026  | 1 January 2027   | Daily Scout monthly digest — 1 December 2026 – 1 January 2027 |

  @AC-wording-3
  Scenario: The Slack footer says Daily Scout reported the digest
    Given a digest of 2 stories from 1 region
    When it is delivered to Slack
    Then its footer reads "Reported by Daily Scout • 2 stories from 1 region"
