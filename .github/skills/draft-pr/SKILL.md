---
name: draft-pr
description: Draft or update a pull request title and description for this repository.
---

# Drafting pull requests

Use `.github/PULL_REQUEST_TEMPLATE.md` as the source of truth for the PR description.

- Review the changes and summarize their motivation, behavior, implementation, and key files.
- Check the request and branch/commit context for a related issue. If no issue number is clear,
  ask the PR author for the issue number or confirmation that `N/A` is appropriate; don't
  silently assume there is no issue.
- Reference related issues as `#123`. Use `Closes #123` only when the author confirms the PR
  resolves that issue.
- Report only tests and integrations actually run. If relevant checks were not run, say so.
- Complete checklist items only when supported by the changes or test results. Mark
  non-applicable items `N/A` with a brief reason.
- Run the full unit test suite from `CONTRIBUTING.md` before the PR. For generation or provider
  changes, add or run relevant integration checks for prompt/chat-message construction, deck
  generation, cloud models (Gemini, GPT, Haiku, Azure OpenAI), Ollama models (Gemma, Qwen),
  and PDF input as applicable; do not imply every combination was tested.
- Aim for ~100% patch coverage on new or changed logic, but report measured coverage
  honestly and explain gaps.
- Keep the description concise and welcoming to contributors. Do not add boilerplate or
  claim documentation, tests, or acceptance criteria are complete without evidence.

## GitHub workflow

- Check `git status --short` and `git remote -v` before pushing. In the maintainer checkout,
  `github` points to `barun-saha/slide-deck-ai`; `origin` points to the Hugging Face Space.
  Push PR branches to `github`, never to the Hugging Face `origin`. For a fork, push to the
  contributor's GitHub fork instead.
- Confirm GitHub CLI authentication with `gh auth status`. Check for an existing PR before
  creating one:

  ```sh
  gh pr list --repo barun-saha/slide-deck-ai --head <branch> --state open
  ```

- Push a branch from the maintainer checkout with:

  ```sh
  git push -u github <branch>
  ```

- Create a PR against `main`, or update the existing PR. Pass the completed description with
  `--body-file <path>` (store temporary files outside the repository and remove them afterward)
  or `--body-file -` to read it from standard input:

  ```sh
  gh pr create --repo barun-saha/slide-deck-ai --base main --head <branch> \
    --title "<title>" --body-file <body-file>
  gh pr edit <number> --repo barun-saha/slide-deck-ai --title "<title>" \
    --body-file <body-file>
  ```

- For a fork, push the branch to the contributor's GitHub fork and run `gh pr create` from
  that fork checkout. If the CLI cannot identify an organization-owned fork, use the GitHub
  web interface's **Compare & pull request** flow instead of guessing an owner-qualified head.
- Verify the result with `gh pr view <number> --repo barun-saha/slide-deck-ai`; remove the
  temporary body file afterward if used. If authentication or permissions prevent the
  operation, report that instead of pushing to a different remote.
