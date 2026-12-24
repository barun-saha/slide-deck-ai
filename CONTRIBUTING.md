# Contributing to SlideDeck AI

Thanks for helping improve SlideDeck AI! Bug fixes, tests, documentation, and feature
contributions are welcome.

## Development setup

The project supports Python 3.10–3.13. Install the project dependencies and test tools:

```bash
python -m pip install -r requirements.txt
python -m pip install pytest pytest-asyncio pytest-cov
```

## Running tests

Run the unit test suite with coverage:

```bash
python -m pytest tests/unit --asyncio-mode=auto --cov=src/slidedeckai --cov-report=xml --cov-report=html
```

Add or update tests for changed behavior. When a change affects model providers or deck
generation, test the relevant paths where possible; testing every provider and input type
isn't expected for unrelated changes.

## Making changes

Follow the repository conventions in [`AGENTS.md`](AGENTS.md). Keep changes focused, and
update relevant documentation when behavior or usage changes.

## Commits and pull requests

Use a conventional prefix for commit messages, consistent with the project history—for
example, `feat:`, `fix:`, `docs:`, or `chore:`.

GitHub uses [the pull request template](.github/PULL_REQUEST_TEMPLATE.md) when creating
PRs in this repository. Summarize the reason for the change, what changed, key files, and
tests run. Mark checklist items that don't apply as N/A with a brief reason, and don't
claim checks that weren't performed.

Before pushing, check `git remote -v`. In the maintainer checkout, `github` is the GitHub
remote and `origin` points to the Hugging Face Space. Push PR branches with
`git push -u github <branch>`, not to `origin`. If working from a fork, push to your GitHub
fork instead. Create or update PRs against `main` in `barun-saha/slide-deck-ai` with the
GitHub CLI; see the [PR skill](.github/skills/draft-pr/SKILL.md) for the commands.
