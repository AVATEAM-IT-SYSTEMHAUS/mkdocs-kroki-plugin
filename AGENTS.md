# AGENTS.md

Usage, configuration and development setup are in [README.md](README.md), the contribution process and
AI policy in [CONTRIBUTING.md](CONTRIBUTING.md). This file only covers what is easy to get wrong.

## Side effects

- Pushing any non-dependabot branch publishes a snapshot to TestPyPI
  (`.github/workflows/python-publish-test.yml`).
- Do not bump `__version__` or run `release.py` unless asked: it commits, tags and pushes.
- The default server is the public `kroki.io`. For real rendering run `docker compose up` and set
  `KROKI_SERVER_URL=http://localhost:8080`.

## Before calling a change done

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy kroki
uv run pytest
```

- Pre-commit runs only ruff and file hygiene checks, not mypy or the tests.
- CI tests every supported Python version, so avoid APIs newer than `requires-python` in `pyproject.toml`.
- Commit subjects use prefixes such as `feat:`, `fix:`, `perf:`, `docs:` and `chore:`.

## Tests

- Real requests are blocked in `tests/conftest.py`. Mock them with the `kroki_dummy`, `kroki_timeout`
  or `kroki_bad_request` fixtures.
- `mock_kroki_diagram_types` uses an empty fence prefix: write `mermaid` fences, not `kroki-mermaid`.
- End-to-end tests use `MkDocsHelper` (`tests/utils.py`) with a project from `tests/data/`. Call
  `set_http_method("POST")` if the test needs requests.

## Common changes

- **New diagram type:** `kroki/diagram_types.py`, `kroki/styles.py` (if styleable, including aliases),
  the support matrix or unsupported list in the README, `playground/docs/` and tests.
- **New per-diagram option:** add it to `PLUGIN_OPTIONS` in `kroki/common.py`, otherwise it is sent to
  Kroki.
- **New plugin config key:** `kroki/config.py`, wiring in `kroki/plugin.py` and the README config table.

## Design

- Flow: `plugin.py` -> `parsing.py` (fences, style injection) -> `render.py` (HTML) -> `client.py`
  (with `cache.py`).
- `GET` (the default) only builds URLs. `POST` downloads, caches and writes files next to the page.
  Test rendering changes with both.
- Expected failures are returned as `Result` (`Ok` / `Err`). `fail_fast` turns them into `PluginError`.
- Run async work through `KrokiClient.run`, not `asyncio.run`, so the shared HTTP client keeps working.
- The cache key ignores the server URL. When debugging output, use a fresh `cache_dir`.
