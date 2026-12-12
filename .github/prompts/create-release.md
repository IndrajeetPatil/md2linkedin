---
name: create-release
description: Create and publish a patch, minor, or major release
---

# Create a Release

Ask the user once before starting release work:

> Which release type should I create: patch, minor, or major?

Accept only `patch`, `minor`, or `major` (case-insensitive); do not infer the
release type from the repository state, and repeat the question until the user
supplies one of those values.

## Prepare the release

Read `AGENTS.md`, `.github/workflows/release.yml`, `pyproject.toml`, and the
latest entries in `CHANGELOG.md`. Publication happens only through the
trusted-publishing flow in `.github/workflows/release.yml`: never run
`uv publish` or `gh release create` locally, and do not upload distributions
from the developer's machine.

1. Verify `gh` authentication, fetch and prune `origin`, and inspect the working
   tree. Preserve unrelated local changes. If necessary, use a clean worktree.

2. Start from the latest `origin/main`. Confirm that the version in
   `pyproject.toml`, the latest GitHub release tag, and the latest PyPI release
   describe the expected current stable version. Versions and tags use the
   unprefixed `x.y.z` form; do not add a `v` prefix.

3. Preview the requested semantic version bump with:

   ```bash
   uv version --bump <patch|minor|major> --dry-run
   ```

4. Create a `release-x.y.z` branch for the computed version.

5. Apply the bump with `uv version --bump <patch|minor|major>`. Keep the project
   entry in `uv.lock` synchronized; never edit the lockfile by hand.

6. Review commits and merged pull requests since the latest release. Add a dated
   version section at the top of `CHANGELOG.md` using its existing Keep a
   Changelog categories and style. Include every user-facing change and do not
   invent entries.

7. Prepare release notes matching the new `CHANGELOG.md` entry, excluding only
   the changelog heading when used for the GitHub release body.

8. Check open code-scanning alerts. Fix legitimate findings before release;
   dismiss an alert only when repository evidence proves the documented
   dismissal reason. List alerts with
   `gh api repos/IndrajeetPatil/md2linkedin/code-scanning/alerts` and dismiss with
   `gh api -X PATCH repos/IndrajeetPatil/md2linkedin/code-scanning/alerts/<number> -f state=dismissed -f dismissed_reason="..."`
   (`false positive`, `won't fix`, or `used in tests`).

## Validate and merge the release pull request

Run the complete local gate, which also builds the wheel and source
distribution, and inspect the built artifacts:

```bash
make check-package
git diff --check
```

Confirm that artifact filenames contain the new version, then remove the built
artifacts. Inspect the final diff and commit only the intended version,
lockfile, and changelog changes. Push the release branch and open a pull request
against `main` whose title identifies the version and whose body lists the
release notes and validation.

Follow the pull request rules in `AGENTS.md` to merge the release PR, then
verify that `origin/main` contains the release commit before publishing.

## Publish and verify

Dispatch the trusted-publishing workflow from the merged `main` branch:

```bash
gh workflow run release.yml --ref main
```

Find the resulting run, watch it to completion, and inspect logs if it fails.
Do not retry blindly after a tag or package version may already have been
published.

After a successful run:

- verify the exact version exists on PyPI by installing it in an isolated `uv`
  environment and checking its installed metadata;

- verify the GitHub release tag and target commit;

- replace generated GitHub release notes with the prepared notes so that they
  match `CHANGELOG.md` exactly; and

- view the release to confirm its title, tag, body, and assets.

Report the pull request, merge commit, workflow run, GitHub release, PyPI
version, and all validations. Do not claim publication succeeded until both
GitHub and PyPI are verified.
