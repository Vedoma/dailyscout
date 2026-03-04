"""Data models for Daily Scout."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class NewsArticle:
    """A news article fetched from an RSS feed."""

    title: str
    link: str
    description: str
    published: str
    source: str
    region: str
    relevance_score: int = 0
    category: Optional[str] = None
    reasoning: Optional[str] = None
    summary: Optional[str] = None
