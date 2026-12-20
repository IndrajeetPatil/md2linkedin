---
name: update-deps
description: Update dependencies and ensure the codebase is compatible with the latest versions
---

# Update Dependencies and Refactor Codebase

Run `make update-deps` to refresh `uv` dependencies and `prek` hook revisions,
then iterate until `make check-package` and `make hooks` pass.

Fix any breaking API changes, type errors, lockfile drift, coverage regressions,
or lint failures introduced by the upgrades.

Bump the minimum bounds in `pyproject.toml` for updated dependencies and keep
all dependency lists alphabetically sorted.

If the `uv` version changes, keep its hardcoded versions in sync:
`required-version` and the `uv_build` bounds in `pyproject.toml`, and the
minimum in `tests/benchmarks/README.md`.

`make update-deps` runs `prek update --freeze`, which refreshes each prek hook to
its latest tag and records the resolved commit SHA in `rev` with a
`# frozen: <tag>` comment. Match hook versions (such as `ruff`, `ty`, and `unref`)
in `prek.toml` to their versions in `pyproject.toml`, and never rewrite a frozen
`rev` back to a bare mutable tag. Only bump `minimum_prek_version` in `prek.toml`
when `prek.toml` relies on features introduced in a newer `prek` release, since CI
runners may execute a bundled release older than the latest PyPI package.

Check the latest release in `IndrajeetPatil/workflows` (`gh release view --repo IndrajeetPatil/workflows`) and update every reusable workflow call in `.github/workflows/` to that release's full commit SHA with a `# vX.Y.Z` comment, alongside any standalone actions. Never leave any workflow or action unpinned or on `@main`. Run `make actions-lock` after changing any workflow `uses:` reference so `.github/workflows/actions.lock` stays in sync.

Once the dependency update is green, review relevant changelogs and current
documentation for upgraded libraries and CLIs. Apply small compatibility
simplifications only when they reduce local complexity or remove a workaround,
and rerun the affected checks after each change. Keep `AGENTS.md`,
`.github/prompts/`, and `.agents/skills/` aligned whenever upgraded CLIs or
dependencies change tool flags, behaviors, or capabilities.

## Pull request

In the PR body, summarise dependency groups changed, compatibility fixes made,
validation commands that passed, and any key refactorings as list items.
