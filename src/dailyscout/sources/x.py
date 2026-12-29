# SPDX-FileCopyrightText: 2026 Vedoma
# SPDX-License-Identifier: Apache-2.0

"""X (formerly Twitter) as a source, through the official API v2 (ADR-0028).

Pay-per-use: every post read costs money before its relevance is known, so
reading is bounded by ``x.max_posts_per_run`` and by what remains of
``x.monthly_budget`` at ``prices.sources.x.post_read``. Accounts are
configured by id, so a run never pays to look a handle up. A failed or refused
request ends X's part of the run; the other sources still arrive.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from .. import __version__
from ..helpers import run_with_deadline
from ..models import NewsArticle, SourceCheck
from .base import SourceAdapter

logger = logging.getLogger(__name__)

API_URL = "https://api.x.com/2"
POST_URL = "https://x.com/{username}/status/{id}"
SOURCE_NAME = "X · @{username}"

#: X's page size: at least 5 posts and at most 100 per request.
MIN_PAGE = 5
MAX_PAGE = 100

#: As for feeds (NFR-001): per socket operation, and per request in all.
SOCKET_TIMEOUT_SECONDS = 10
DEADLINE_SECONDS = 30

TITLE_LIMIT = 120
DESCRIPTION_LIMIT = 500


class XRequestError(RuntimeError):
    """X refused or failed a request; X's part of the run ends."""


def _title(text: str) -> str:
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if len(first) <= TITLE_LIMIT:
        return first
    cut = first[: TITLE_LIMIT - 1].rsplit(" ", 1)[0]
    return cut + "…"


class XSource(SourceAdapter):
    """Posts of the accounts in ``x.accounts`` within ``hours_back``."""

    @classmethod
    def from_env(cls) -> "XSource":
        """Build from ``X_BEARER_TOKEN``, an app-only token (ADR-0010)."""
        from ..plugins import require_env

        return cls(token=require_env("X_BEARER_TOKEN", "x"))

    def __init__(self, token: str) -> None:
        self._token = token
        self._remaining: float | None = None
        self._prices: dict[str, float] = {}
        self._read = 0
        self._checks: list[SourceCheck] = []

    def checks(self) -> list[SourceCheck]:
        """One per account; one not read, for lack of budget too, did not answer."""
        return list(self._checks)

    def set_budget(self, remaining: float | None, prices: dict[str, float]) -> None:
        self._remaining = remaining
        self._prices = prices

    def usage(self) -> dict[str, int]:
        return {"post_read": self._read} if self._read else {}

    def _allowance(self, config: dict[str, Any]) -> int:
        """How many posts this run may read: the per-run bound and the budget."""
        settings = config.get("x", {})
        allowance: int = settings.get("max_posts_per_run", 100)
        price = self._prices.get("post_read")
        if self._remaining is not None and price:
            affordable = math.floor(self._remaining / price + 1e-9)
            if affordable < allowance:
                allowance = affordable
                logger.warning(
                    "X: the monthly budget allows %d more post read(s) this month.",
                    max(0, affordable),
                )
        return max(0, allowance)

    def fetch(self, config: dict[str, Any]) -> list[NewsArticle]:
        """Read each account's posts in the window, within the allowance."""
        settings = config.get("x", {})
        accounts = settings.get("accounts", [])
        self._read = 0
        self._checks = []
        if not accounts:
            logger.warning("X: no accounts are configured in x.accounts.")
            return []
        allowance = self._allowance(config)
        if allowance < MIN_PAGE:
            logger.warning(
                "X: budget reached; no posts read (a request reads at least %d).",
                MIN_PAGE,
            )
            self._not_read(accounts, "not read: the budget was reached")
            return []
        start = datetime.now(timezone.utc) - timedelta(
            hours=config.get("hours_back", 24)
        )
        params: dict[str, Any] = {
            "start_time": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tweet.fields": "created_at,note_tweet",
        }
        excluded = [
            name
            for name, wanted in (
                ("replies", settings.get("include_replies", False)),
                ("retweets", settings.get("include_reposts", False)),
            )
            if not wanted
        ]
        if excluded:
            params["exclude"] = ",".join(excluded)
        limit: int = config.get("article_text_max_chars", 4000)

        articles: list[NewsArticle] = []
        index = 0
        try:
            for index, account in enumerate(accounts):
                if allowance - self._read < MIN_PAGE:
                    logger.warning(
                        "X: the bound of %d post read(s) was reached; %d account(s) "
                        "not read this run.",
                        allowance,
                        len(accounts) - index,
                    )
                    self._not_read(accounts[index:], "not read: the bound was reached")
                    break
                posts = self._account(account, params, allowance, limit)
                articles += posts
                name = SOURCE_NAME.format(username=account["username"])
                self._checks.append(SourceCheck(name, True, len(posts)))
        except XRequestError as exc:
            logger.error("X: %s; X's part of this run ends.", exc)
            self._not_read(accounts[index:], str(exc))
        logger.info("X: %d post(s) from %d account(s)", len(articles), len(accounts))
        return articles

    def _not_read(self, accounts: list[dict[str, str]], problem: str) -> None:
        self._checks += [
            SourceCheck(
                SOURCE_NAME.format(username=a["username"]), False, problem=problem
            )
            for a in accounts
        ]

    def _account(
        self,
        account: dict[str, str],
        params: dict[str, Any],
        allowance: int,
        limit: int,
    ) -> list[NewsArticle]:
        username, user_id = account["username"], account["id"]
        articles: list[NewsArticle] = []
        token: str | None = None
        while True:
            left = allowance - self._read
            if left < MIN_PAGE:
                break
            page = {**params, "max_results": min(MAX_PAGE, left)}
            if token:
                page["pagination_token"] = token
            body = self._get(f"/users/{user_id}/tweets", page)
            posts = body.get("data") or []
            self._read += len(posts)
            articles += [self._article(username, post, limit) for post in posts]
            token = (body.get("meta") or {}).get("next_token")
            if not token or not posts:
                break
        return articles

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self._token}",
            "User-Agent": f"dailyscout/{__version__}",
        }

        def call() -> requests.Response:
            return requests.get(
                API_URL + path,
                params=params,
                headers=headers,
                timeout=SOCKET_TIMEOUT_SECONDS,
            )

        try:
            response = run_with_deadline(call, DEADLINE_SECONDS, f"X {path}")
        except Exception as exc:
            raise XRequestError(f"request failed ({exc})") from None
        if response.status_code != 200:
            raise XRequestError(f"HTTP {response.status_code} from {path}")
        try:
            body: dict[str, Any] = response.json()
        except ValueError:
            raise XRequestError(f"an answer that is not JSON from {path}") from None
        return body

    @staticmethod
    def _article(username: str, post: dict[str, Any], limit: int) -> NewsArticle:
        text = (post.get("note_tweet") or {}).get("text") or post.get("text") or ""
        return NewsArticle(
            title=_title(text) or f"Post by @{username}",
            link=POST_URL.format(username=username, id=post.get("id", "")),
            description=" ".join(text.split())[:DESCRIPTION_LIMIT],
            published=post.get("created_at", ""),
            source=SOURCE_NAME.format(username=username),
            region="X",
            text=text[:limit] or None,
        )
