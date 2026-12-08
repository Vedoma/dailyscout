# ADR-0002: Plugin Architecture for Extensibility

## Status

superseded by [ADR-0010](0010-plugin-registry.md)

## Context

Daily Scout needs to support:
1. Multiple LLM providers (Claude, OpenAI, Gemini, etc.)
2. Multiple delivery platforms (Slack, Teams, Email, etc.)
3. Multiple data sources (RSS, HackerNews, Reddit, etc.)
4. Future premium features without modifying core

We considered:
- **Monorepo with packages**: Single repo, complex build/publish
- **Fork model**: Public → private fork, merge conflicts
- **Plugin architecture**: Core + extensions, clean separation

## Decision

We will use a **plugin architecture** with three adapter types:

### Adapter Pattern

```python
# Base classes define interface
class LLMAdapter(ABC):
    @abstractmethod
    def score_articles(self, articles, prompt) -> List[ScoredArticle]: ...
    
    @abstractmethod  
    def summarize_articles(self, articles, prompt) -> List[ArticleSummary]: ...

class DeliveryAdapter(ABC):
    @abstractmethod
    def format(self, digest: DigestContent) -> Any: ...
    
    @abstractmethod
    def send(self, message: Any) -> bool: ...

class SourceAdapter(ABC):
    @abstractmethod
    def fetch(self, hours_back: int, max_entries: int) -> List[NewsArticle]: ...
```

### Registration Pattern

```python
# Decorator-based registration
@register("claude")
class ClaudeAdapter(LLMAdapter):
    ...

@register("slack")  
class SlackAdapter(DeliveryAdapter):
    ...

# Factory functions
llm = create_llm("claude", api_key=...)
delivery = create_delivery("slack", webhook_url=...)
```

### Directory Structure

```
src/dailyscout/
├── llm/
│   ├── __init__.py      # register(), create_llm()
│   ├── base.py          # LLMAdapter ABC
│   ├── claude.py        # @register("claude")
│   └── openai.py        # @register("openai")
├── delivery/
│   ├── __init__.py      # register(), create_delivery()
│   ├── base.py          # DeliveryAdapter ABC
│   ├── slack.py         # @register("slack")
│   └── teams.py         # @register("teams")
└── sources/
    ├── __init__.py      # register(), create_source()
    ├── base.py          # SourceAdapter ABC
    ├── rss.py           # @register("rss")
    └── hackernews.py    # @register("hackernews")
```

### Premium Extensions

Future premium repository can add adapters:

```python
# In dailyscout-premium
from dailyscout.delivery import register, DeliveryAdapter

@register("premium-webhook")
class PremiumWebhookAdapter(DeliveryAdapter):
    """Premium adapter with advanced features."""
    ...
```

## Consequences

### Positive

- **Clean extensibility**: New adapters don't modify core
- **Loose coupling**: Adapters are independent
- **Easy testing**: Mock adapters for unit tests
- **Premium path**: Premium features are just more plugins
- **Community contributions**: Contributors can add adapters easily

### Negative

- **Interface lock-in**: Changing base class breaks all adapters
- **Discovery complexity**: Need to document all available adapters
- **Version compatibility**: Adapters must track core version

### Neutral

- Each adapter handles its own dependencies
- Missing dependencies fail gracefully with clear error messages
- Configuration specifies which adapters to use

## References

- [Plugin Architecture Patterns](https://martinfowler.com/articles/injection.html)
- Python entry_points for plugin discovery (future enhancement)
