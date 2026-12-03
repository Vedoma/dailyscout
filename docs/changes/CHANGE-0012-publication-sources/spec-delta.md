# Spec delta - CHANGE-0012

The decision is ADR-0027; this records where it lands in the living spec.

## MODIFIED - §2.3 Sources

**After:** the RSS source keeps an entry's content as `text`, capped. Substack posts on
`*.substack.com` are read in full with `SUBSTACK_SID` after scoring.

## MODIFIED - §2.2 Configuration; api-contracts §2

**After:** `youtube_video_analysis`, `youtube_video_model`, `youtube_max_videos_per_run`;
`retention_days` defaults to 365.

## MODIFIED - §2.4 LLM adapters; api-contracts §3.2

**After:** `describe_video(url, config)`, non-abstract, implemented by Gemini.

## MODIFIED - §2.6 Orchestration

**After:** after scoring, relevant videos up to the bound are described, then summarised
from the account.

## MODIFIED - §2.1 CLI, §2.7 Reporting; api-contracts §1

**After:** `dailyscout discover URL`; `report --with-text`.

## MODIFIED - §4.3; data-model

**After:** schema version 5 stores `text` on delivered and collected articles.

## MODIFIED - §5 Security; api-contracts environment table

**After:** `SUBSTACK_SID` and its host rule; a video's account is untrusted text.
