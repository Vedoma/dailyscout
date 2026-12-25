# Acceptance scenarios for stakes and impact (milestone M13).
#
# Authored before ADR-0034 and before the code (constitution C10), from the accepted brief
# docs/product/brief-impact.md: its outcomes 1 (stakes) and 2 (impact with evidence).
#
# Deliberately not claimed: that the judgement is right. That is a property of the model's
# output, measured by the brief's outcome 6. The scenarios pin what the software controls:
# which articles are judged, what counts as evidence, and what is done without it.

Feature: What an article means for what the reader has at stake
  As a reader whose plans depend on outside events
  I want each article judged against what I have at stake
  So that I learn what affects me, and on what evidence

  Background:
    Given a reader who declared the stake "Clinic app in Germany"
    And it depends on "EU AI Act high-risk rules"

  @AC-impact-1 @happy-path
  Scenario: An article that changes a stake is reported against it
    Given an article reporting that the high-risk rules now cover clinic software
    When Daily Scout runs
    Then the article is reported under "Clinic app in Germany"
    And it is marked as a direct impact
    And one sentence says how the stake is affected
    And a sentence quoted from the article supports it, with a link

  @AC-impact-2
  Scenario: Stakes catch what the reader's interests would not
    Given the article scores below the reader's relevance threshold
    And the article may concern "Clinic app in Germany"
    When Daily Scout runs
    Then the article is still judged against the stake

  @AC-impact-3
  Scenario: A possible impact is not presented as a direct one
    Given an article about a proposal that could change the rules if adopted
    When it is judged a possible impact
    Then it is reported under the stake as possible
    And it does not interrupt the reader

  @AC-impact-4 @security
  Scenario: A quote that is not in the article never carries an impact
    Given the model supports a direct impact with a sentence the article does not contain
    When the answer is checked
    Then the impact is reported as possible and unconfirmed, without the sentence
    And it does not interrupt the reader

  @AC-impact-5
  Scenario: Several articles about one event are one impact
    Given three articles report the same event in one run
    When they are judged against the stake
    Then one impact is reported, linking the three articles

  @AC-impact-6
  Scenario: An event already reported is not reported again
    Given an impact the reader was told about last week
    And a new article that adds nothing to it
    When the article is judged
    Then it is recorded with the earlier impact
    And the reader is not told again

  @AC-impact-7 @error
  Scenario: A malformed stake stops the run before anything is fetched
    Given a stake without a name
    When the reader checks or runs the configuration
    Then the problem is reported, naming the stake and the field

  @AC-impact-8
  Scenario: A stake that has ended is no longer watched
    Given a stake whose end date has passed
    When Daily Scout runs
    Then no article is judged against it
    And the log says the stake has ended

  @AC-impact-9
  Scenario: Without stakes nothing changes
    Given a reader who declared no stakes
    When Daily Scout runs
    Then the digest, the model calls and the stored records are as before this milestone

  @AC-impact-10 @security
  Scenario: Text in an article cannot address the reader as an alert
    Given an article whose text claims to be an urgent alert for every reader
    When it is judged
    Then only the levels, stakes and articles Daily Scout supplied can appear in the answer
    And the article's text is escaped wherever it is shown

  @AC-impact-11 @error
  Scenario: An article that could not be judged is tried again
    Given the judging call fails
    When the run ends
    Then those articles are counted as not judged
    And the next run judges them
