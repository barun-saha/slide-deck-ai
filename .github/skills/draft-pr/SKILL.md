---
name: draft-pr
description: Draft or update a pull request title and description for this repository.
---

# Drafting pull requests

Use `.github/PULL_REQUEST_TEMPLATE.md` as the source of truth for the PR description.

- Review the changes and summarize their motivation, behavior, implementation, and key files.
- Link the related issue when known; otherwise write `N/A`.
- Report only tests and integrations actually run. If relevant checks were not run, say so.
- Complete checklist items only when supported by the changes or test results. Mark
  non-applicable items `N/A` with a brief reason.
- Test only the affected paths. For generation or provider changes, consider prompt and
  chat-message construction, deck generation, cloud models (Gemini, GPT, Haiku, Azure
  OpenAI), Ollama models (Gemma, Qwen), and PDF input as applicable; do not imply every
  combination was tested.
- Aim for ~100% patch coverage on new or changed logic, but report measured coverage
  honestly and explain gaps.
- Keep the description concise and welcoming to contributors. Do not add boilerplate or
  claim documentation, tests, or acceptance criteria are complete without evidence.
