---
name: release
description: Cut a new release of mkdocs-kroki-plugin - review the changes since the last tag, suggest the next version, and run release.py. Use when asked to release, publish or cut a new version.
---

# Release

Pushing the `v*` tag publishes to PyPI. A published version number can never be reused, so nothing
is bumped, tagged or pushed before the user has approved the exact version.

## 1. Check the state

```sh
git fetch --tags origin
git switch main
git status -sb
```

- The working tree must be clean.
- If `main` is behind, run `git pull --rebase`.
- `release.py` pushes `HEAD`, so list unpushed commits with `git log origin/main..HEAD`. They become
  part of the release; name them in the proposal.
- CI must have passed for `origin/main`: `gh run list --branch main --commit "$(git rev-parse origin/main)"`.
- Run the checks from `AGENTS.md` ("Before calling a change done"). Stop if anything fails.

## 2. Review the changes

```sh
last=$(git tag --sort=-v:refname | head -1)
git log --format='%h %s%n%b' "$last"..HEAD
git diff --stat "$last"..HEAD
```

Read the diff where a subject does not say what changes for users. If nothing under `kroki/` or
`pyproject.toml` changed, say that a release is probably not needed.

## 3. Suggest the version

| Change since the last tag | Bump |
|---|---|
| Removed or incompatibly changed config key, fence option or output | major |
| `feat:`, or a dropped Python version | minor |
| Only `fix:`, `perf:` or dependency updates | patch |

A `!` in a commit subject always needs a mention, even when the bump is not major.

Present the version with its reason, the unpushed commits, and draft release notes written for users:
breaking changes first, then features, fixes and behaviour to watch out for. Leave out CI and
internal refactorings. Then ask for approval and wait.

## 4. Release

```sh
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=tag.gpgSign GIT_CONFIG_VALUE_0=true \
  python release.py <version>
```

The script bumps `kroki/__init__.py`, commits, creates the tag (signed, thanks to the variables
above), pushes both and opens the "new release" page in a browser. Do not bump or tag by hand.
If it fails part way, inspect `git log`, `git tag` and the remote before running anything again.

## 5. Publish the notes and verify

Write the approved notes to a temporary file outside the repository, then:

```sh
gh release create v<version> --verify-tag --title v<version> --notes-file <file>
gh run list --workflow publish --limit 1
gh run watch <run-id> --exit-status
```

Report the release URL and whether the `publish` workflow succeeded.
