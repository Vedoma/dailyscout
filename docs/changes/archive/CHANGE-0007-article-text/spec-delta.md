# Spec delta - CHANGE-0007

## MODIFIED - §2.2 Configuration

**Before:** no article-text keys.

**After:** `fetch_article_text` (bool, default `false`) and `article_text_max_chars` (int
500–20000, default 4000). With the first true and the `fulltext` extra missing, `check`
reports a problem naming the extra and `run` refuses before fetching.

## MODIFIED - §2.4 LLM adapters

**Before:** prompts carry title, source, region and description only — an accepted
limitation.

**After:** when `fetch_article_text` is on, the articles that survived filtering — at most
`top_n_stories` — have their pages fetched after filtering and before summarising, and the
summarising prompt includes each article's extracted text, capped at
`article_text_max_chars`. Scoring is unchanged. Fetching honours `robots.txt` for user agent
`dailyscout`, reads only `text/html` up to 2 MB, and bounds each page at 10 seconds per
socket operation and 30 overall; any failure leaves the article on its description.

## MODIFIED - §6 Performance

**After:** with article text on, at most `top_n_stories` pages are fetched sequentially, each
bounded to 30 seconds.

## ADDED - data-model `NewsArticle.text`

`text: Optional[str] = None` — the article's extracted text, set only by the article-text
step, held in memory, never stored.

## MODIFIED - api-contracts §2 Configuration Schema

**After:** documents `fetch_article_text` and `article_text_max_chars`, and the `fulltext`
extra.
