# Daily Scout: Action Plan

## Quick Start

### Step 1: Create Repository

```bash
# Create private repo (will make public at launch)
gh repo create vedoma/dailyscout --private --clone
cd dailyscout
```

### Step 2: Copy Initial Files

Download and unzip `dailyscout-init.zip`, then:

```bash
# Copy all files to repo
cp -r /path/to/dailyscout-init/* .
cp -r /path/to/dailyscout-init/.* . 2>/dev/null || true

# Verify structure
ls -la
```

### Step 3: Copy Existing Code

```bash
# From your Vedoma/utils repo
cp /path/to/Vedoma/utils/daily-scout/runner.py .
cp /path/to/Vedoma/utils/daily-scout/feed.json feeds/default.json
mkdir -p tests
cp /path/to/Vedoma/utils/daily-scout/tests/* tests/
```

### Step 4: Initial Commit

```bash
git add .
git commit -m "chore: initial repository structure"
git push -u origin main
```

### Step 5: Start Claude Code

```bash
claude
```

Then say:
> "I want to start Phase 0 - decomposing runner.py into the package structure. Let's begin with extracting models. Please read CLAUDE.md and AGENTS.md first."

---

## Phase 0: Foundation (PRs #1-10)

| PR | Title | Agent | Description |
|----|-------|-------|-------------|
| #1 | `chore: initial repository structure` | - | You did this in Step 4 |
| #2 | `feat(core): extract models from runner.py` | Core Developer | NewsArticle, ScoredArticle, etc. |
| #3 | `feat(core): extract helpers from runner.py` | Core Developer | strip_html, _call_with_retry |
| #4 | `feat(core): extract config from runner.py` | Core Developer | load_config, validation |
| #5 | `feat(core): extract pipeline orchestration` | Core Developer | main logic |
| #6 | `feat(llm): add LLM base class` | Adapter Developer | LLMAdapter ABC |
| #7 | `feat(llm): extract ClaudeAdapter` | Adapter Developer | From runner.py |
| #8 | `feat(delivery): add delivery base class` | Adapter Developer | DeliveryAdapter ABC |
| #9 | `feat(delivery): extract SlackAdapter` | Adapter Developer | From runner.py |
| #10 | `test(core): migrate existing tests` | QA Engineer | Adapt 18 tests |

### Verification After Phase 0

```bash
# Pipeline still works
python runner.py --dry-run

# Tests pass
pytest tests/ -v

# Linting passes
ruff check src/
```

---

## Phase 1: Multi-LLM Support (PRs #11-15)

| PR | Title | Agent |
|----|-------|-------|
| #11 | `docs(adr): add ADR-0003 LLM adapter pattern` | Architect |
| #12 | `feat(llm): add OpenAI adapter` | Adapter Developer |
| #13 | `feat(llm): add LiteLLM adapter` | Adapter Developer |
| #14 | `feat(llm): add Gemini adapter` | Adapter Developer |
| #15 | `test(llm): add adapter unit tests` | QA Engineer |

---

## Phase 2: Multi-Platform Delivery (PRs #16-20)

| PR | Title | Agent |
|----|-------|-------|
| #16 | `docs(adr): add ADR-0004 delivery adapter pattern` | Architect |
| #17 | `feat(delivery): add Teams adapter` | Adapter Developer |
| #18 | `feat(delivery): add Google Chat adapter` | Adapter Developer |
| #19 | `feat(delivery): add Email adapter` | Adapter Developer |
| #20 | `test(delivery): add adapter unit tests` | QA Engineer |

---

## Claude Code Commands

### Starting a Session

```bash
# Open project
cd /path/to/dailyscout
claude
```

### Common Commands

```
# Create atomic commit
/commit feat core add NewsArticle dataclass

# Create PR
/pr "feat(core): add NewsArticle dataclass"

# Create ADR
/adr 0003 "LLM Adapter Pattern"
```

### Example Session

```
You: Let's extract the models from runner.py

Claude: ## Agent: Core Developer
## Task: Extract models from runner.py
## Status: In Progress

I'll extract the following to src/dailyscout/models.py:
- NewsArticle (lines 63-82)
- ScoredArticle
- ArticleSummary
- DigestContent

[creates file, shows diff]

### HITL Checkpoint
- [ ] Not Required (standard code extraction)

Ready to commit?

You: Yes

Claude: [runs /commit feat core add data models]
Created commit: abc1234 feat(core): add data models

Ready to create PR?

You: Yes, create the PR

Claude: [runs /pr "feat(core): add data models"]
Created draft PR #2: https://github.com/vedoma/dailyscout/pull/2
```

---

## File Structure After Phase 0

```
dailyscout/
├── CLAUDE.md
├── AGENTS.md
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── LICENSE
├── README.md
├── .gitignore
│
├── .claude/
│   ├── settings.json
│   └── commands/
│       ├── commit.md
│       ├── pr.md
│       └── adr.md
│
├── docs/
│   └── adr/
│       ├── 0000-template.md
│       ├── 0001-apache2-licensing.md
│       ├── 0002-plugin-architecture.md
│       └── README.md
│
├── src/dailyscout/
│   ├── __init__.py
│   ├── models.py          ← PR #2
│   ├── helpers.py         ← PR #3
│   ├── config.py          ← PR #4
│   ├── pipeline.py        ← PR #5
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── base.py        ← PR #6
│   │   └── claude.py      ← PR #7
│   └── delivery/
│       ├── __init__.py
│       ├── base.py        ← PR #8
│       └── slack.py       ← PR #9
│
├── tests/                  ← PR #10
│   ├── __init__.py
│   ├── test_models.py
│   └── ...
│
├── feeds/
│   └── default.json
│
├── runner.py
└── pyproject.toml
```

---

## Premium Repository (Future)

When ready, create:

```bash
gh repo create vedoma/dailyscout-premium --private
```

Structure:
```
dailyscout-premium/
├── CLAUDE.md              # Premium-specific instructions
├── src/dailyscout_premium/
│   ├── portal/            # Astro web portal
│   ├── plugins/           # Premium plugins
│   └── ...
├── pyproject.toml         # Depends on dailyscout>=1.0.0
└── ...
```

---

## Support

- **Bug?** Open GitHub issue
- **Question?** Start GitHub discussion
- **Contributing?** Read CONTRIBUTING.md
