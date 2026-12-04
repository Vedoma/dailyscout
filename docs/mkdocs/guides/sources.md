# Substack, YouTube, blogs and X

Daily Scout reads newsletters, YouTube channels and blogs through the feeds they publish
(ADR-0027), and the X accounts you follow through X's official API (ADR-0028). You add each one to your feed file like any other feed. Daily Scout keeps what
matters to your profile, summarises it, and keeps each item's full text for a year, so you
can read it later without opening the platform.

## Add a source

Every Substack publication, every YouTube channel and most blogs publish an RSS or Atom
feed. `dailyscout discover` finds it from the page's address:

```bash
uv run dailyscout discover https://www.platformer.news/
```

```json
[
  {
    "name": "Platformer",
    "url": "https://www.platformer.news/rss/",
    "description": ""
  }
]
```

Paste the entry into a region of your feed file, and point `feed_path` at that file (see
[RSS feeds](../reference/configuration.md#rss-feeds)):

```json
{
  "Newsletters": [
    {"name": "Acme Weekly", "url": "https://acmeweekly.substack.com/feed", "description": ""}
  ],
  "YouTube": [
    {"name": "Acme on YouTube", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UC…", "description": ""}
  ],
  "Blogs": [
    {"name": "Acme Engineering", "url": "https://acme.example/feed.xml", "description": ""}
  ]
}
```

The region names are labels only; group sources however suits you. `discover` reads one page
and writes nothing.

### Substack

A publication's feed is its address followed by `/feed`, for example
`https://acmeweekly.substack.com/feed`. `discover` finds it for publications on their own
domain too.

Free posts arrive with their full text, so they are summarised from the whole post. A paid
post's feed carries only its preview, and by default the preview is what is summarised.

**Paid posts in full, with your own subscription.** Set `SUBSTACK_SID` to the value of your
`substack.sid` cookie, and every paid post on a `*.substack.com` publication that passes
scoring is read in full with your login:

1. Sign in at substack.com in your browser.
2. Open the developer tools, go to the cookies for `substack.com`, and copy the value of
   `substack.sid`.
3. Set it in the environment where Daily Scout runs: `export SUBSTACK_SID='…'`. Never put it
   in `config.json`.
4. Install the `fulltext` extra: `uv sync --extra fulltext`.

The cookie is sent only to `https` addresses on `*.substack.com`. Every redirect is checked
before the cookie goes with it, and a redirect anywhere else ends the read. It is never
logged. Publications on their own domain are read from their feed alone, since your
Substack cookie is not theirs. `dailyscout check` shows whether `SUBSTACK_SID` is set. Treat
the cookie like a password: it signs in as you, and signing out of Substack revokes it.

### YouTube

A channel's feed is `https://www.youtube.com/feeds/videos.xml?channel_id=UC…`. Give
`discover` the channel's `/channel/UC…` address and it builds the feed with no request:

```bash
uv run dailyscout discover https://www.youtube.com/channel/UCK8sQmJBp8GCxrOtXWBpyEA
```

!!! note "Finding a channel's ID"
    A channel's `@handle` page often shows a cookie-consent page to a program, especially
    from Europe, and then `discover` finds no feed. Open the channel in your browser, choose
    *Share channel* → *Copy channel ID* (under *About*), and use
    `https://www.youtube.com/channel/<that ID>`.

By default a video is scored and summarised from its **title and description**, at no extra
cost.

**Watching the video.** A Gemini model can watch the relevant videos and summarise what is
actually said in them:

```json
{
  "youtube_video_analysis": true,
  "youtube_video_model": "<a current Gemini model>",
  "youtube_max_videos_per_run": 3
}
```

- Only videos that pass scoring are watched, highest score first, at most
  `youtube_max_videos_per_run` per run. The rest keep their description.
- It needs `GOOGLE_API_KEY` and the `gemini` extra (`uv sync --extra gemini`), whichever
  provider you use for scoring. `dailyscout check` says if either is missing.
- There is no default model, because model names change faster than releases. Use a
  current Gemini model that accepts video; Google's model list says which.
- Only public videos can be watched. A video the model cannot watch keeps its description,
  and the run continues.
- **Cost:** a video costs tokens for every minute watched. Daily Scout asks for low media
  resolution to keep that down. The video model's usage appears in the run's log and in
  [`dailyscout cost`](../reference/cli.md#dailyscout-cost) like any other model; price it in
  [`prices`](../reference/configuration.md#cost) to see it in money.

### Blogs

Any blog with an RSS or Atom feed works; `discover` finds it from the blog's address. A blog
that publishes its posts in full in its feed is summarised from the whole post. One that
publishes only teasers is summarised from the teaser, unless you turn on
[article text](../reference/configuration.md#article-text), which reads the page.

## X

X has no feed. Daily Scout reads the accounts you name through X's official API v2, with
your own token, and X charges for every post read (ADR-0028). Reading is therefore bounded
per run and, if you set one, by a monthly budget.

1. **Get a token.** Create an app in the X developer console, buy credits (X's API is
   pay-per-use), and copy its *Bearer token*. Set it in the environment where Daily Scout
   runs: `export X_BEARER_TOKEN='…'`. Never put it in `config.json`.
2. **Add the accounts.** For each account, look it up once:

    ```bash
    uv run dailyscout discover https://x.com/acme
    ```

    ```json
    [
      {"username": "acme", "id": "1234567890"}
    ]
    ```

    The lookup is one paid read, and it says so. Runs use the id and never look the handle
    up again.
3. **Configure the source and its bounds**, and add `"x"` to `source`:

    ```json
    {
      "source": ["rss", "x"],
      "x": {
        "accounts": [{"username": "acme", "id": "1234567890"}],
        "max_posts_per_run": 100,
        "monthly_budget": 20
      },
      "prices": {"sources": {"x": {"post_read": 0.005, "user_read": 0.01}}}
    }
    ```

    The prices above are an example only. Copy the current ones from
    [X's pricing page](https://docs.x.com/x-api/getting-started/pricing).

What a run does:

- **It reads each account's posts in the run's window** (`hours_back`), with replies and
  reposts left out unless you set `include_replies` or `include_reposts`. Each post arrives
  with its full text and a link to it on X.
- **It never reads more than `max_posts_per_run`** (default 100) posts.
- **With `monthly_budget` set**, it never reads more than what is left of the budget this
  calendar month (UTC) pays for, at `prices.sources.x.post_read`. The month's spend is
  worked out from what earlier runs kept. When the budget is reached, X stops and the rest of
  the run goes on. A budget needs the `post_read` price, and `dailyscout check` says so.
- **What X cost is in the log** (`Source usage: x — 87 post_read`, `Source cost: x — …`) and in
  [`dailyscout cost`](../reference/cli.md#dailyscout-cost).
- **If X refuses or fails a request**, X's part of the run ends with one line saying so, and
  your other sources still arrive.

!!! tip "Match the window to your schedule"
    Every post in the window is paid for, relevant or not, and a post read in two runs is
    paid for twice. Run Daily Scout once a day with `hours_back` at 24 (the default) and each
    post is read about once. The budget Daily Scout keeps is its own estimate from what it
    recorded; the credits you bought from X are the hard limit.

## Reading the full text later

Every delivered or collected article keeps its text in the store: the post from its feed,
the page when article text is on, or what a video says when it was watched. It is capped at
`article_text_max_chars` (4000 by default) and kept for `retention_days` (365 by default).

```bash
uv run dailyscout report --since 7d --with-text > week.md
```

`--with-text` shows each article's text below its summary, quoted, with the link to the
original kept. The text is escaped, so it cannot add links or formatting to your report.

## What is not covered

- **LinkedIn, Facebook and Instagram** offer no feed or API open to this use, and Daily
  Scout does not scrape them.
- **X lists, search and your home timeline**: only the accounts you name are read.
- **YouTube transcripts** are not fetched: YouTube's API gives them only to a video's owner.
