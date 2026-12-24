# Repository guidance

These instructions apply to AI coding agents working in this repository. Follow nearby code
patterns and the guidance below.

## Python style

- Use single quotes for strings unless double quotes are necessary. Use triple double quotes
  for docstrings.
- Add type hints to function parameters and return values. Use f-strings for formatting,
  except in logs.
- Use Google-style docstrings for new modules, functions, and classes.
- Keep lines within the project's 100-character limit. Wrap long expressions, strings, and
  argument lists across multiple lines, following existing code style.
- Use two blank lines before top-level functions and classes, and one blank line between
  methods in a class.

## Writing and commits

- Use Oxford commas in prose.
- When writing commit messages, use a conventional prefix consistent with repository history,
  such as `feat:`, `fix:`, `docs:`, or `chore:`.

## Pull requests

- Use `.github/PULL_REQUEST_TEMPLATE.md` for pull request descriptions.
- Follow `.github/skills/draft-pr/SKILL.md` when preparing a pull request, even if your agent
  does not automatically discover repository skills.
- Check remote URLs before pushing. In the maintainer checkout, push PR branches to the
  `github` remote, not `origin`, which points to the Hugging Face Space. For fork-based work,
  push to the contributor's GitHub fork.
