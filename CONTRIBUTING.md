# Contributing to pytest-html-plus

Thanks for your interest in contributing! This guide covers everything you need to go from zero to a passing PR — without leaving this file.

---

## Table of Contents

- [Getting Started](#getting-started)
- [Running Tests](#running-tests)
- [Linting and Formatting](#linting-and-formatting)
- [Making Changes](#making-changes)
- [Submitting a PR](#submitting-a-pr)
- [Changelog](#changelog)
- [Versioning](#versioning)
- [Questions](#questions)

---

## Getting Started

### Option A — Local (recommended for most contributions)

Prerequisites: Python 3.11 or newer and [Poetry](https://python-poetry.org/docs/#installation). This option does not require Docker.

```bash
git clone https://github.com/reporterplus/pytest-html-plus.git
cd pytest-html-plus

# Install all dependencies (including dev tools)
poetry install --with dev

# Verify the install worked
poetry run pytest tests/unit --reruns 1
```

Expected output on a clean install:

```
========================= X passed in Y.Zs ==========================
```

### Option B — Docker (if you prefer an isolated environment)

Prerequisites: Docker.

```bash
git clone https://github.com/reporterplus/pytest-html-plus.git
cd pytest-html-plus

# Build the dev image (only needed once, or after pyproject.toml changes)
make build

# Run the unit tests from the repository root
make test
```

Run `make test`, `make lint`, and `make fix` from the host. These targets start a container. To open an interactive shell in the container, run `make shell` from the host.

---

## Running Tests

### Unit tests (fast, no browser needed)

Local setup:

```bash
poetry run pytest tests/unit --reruns 1
```

Docker setup (after `make build`):

```bash
make test
```

### Run a single test file

```bash
poetry run pytest tests/unit/{{your-test-file}}.py
```

### Run a single test by name

```bash
poetry run pytest tests/unit -k "{{your-test-name}}"
```

### Run with xdist (parallel)

For the local setup, run this with Poetry:

```bash
poetry run pytest tests/unit --reruns 1 -n auto
```

For the Docker setup, run this from the host:

```bash
make test-with-xdist
```

### What the test output should look like

A clean run prints a summary at the end:

```
========================= X passed in Y.Zs ==========================
```

For the local setup, run `poetry install --with dev` before running tests with Poetry. For Docker, run `make build` first.

---

### Preview Similar Errors badges

The manual demo is skipped by default. Run `make demo-similar-errors` with the
development Docker image, or enable it for one local run with Poetry.

```bash
RUN_SIMILAR_ERRORS_DEMO=1 poetry run pytest tests/dummy_tests/demo_similar_errors.py \
    --plus-similar-errors=true --html-output=report_output_similar_errors --should-open-report=never
```

Expect 5 failures, 2 setup errors, 1 pass, and a nonzero exit status.
Open `report_output_similar_errors/report.html` to inspect the badges.

### Preview Similar Errors after retries

The retry demo is skipped by default. Run `make demo-similar-errors-retry` with
the development Docker image, or enable it for one local run with Poetry.

```bash
RUN_SIMILAR_ERRORS_RETRY_DEMO=1 poetry run pytest tests/unit/test_similar_errors_retry_lifecycle.py \
    --plus-similar-errors=true --html-output=report_output_retry_lifecycle --should-open-report=never
```

Expect six reruns and a nonzero exit status. Open
`report_output_retry_lifecycle/report.html` and verify that the setup, call,
and teardown failures form one group based on their matching final errors.

## Linting and Formatting

We use [ruff](https://docs.astral.sh/ruff/) for linting and formatting.

Local setup:

```bash
poetry run ruff check .       # check for issues
poetry run ruff check . --fix # auto-fix lint issues
poetry run ruff format .      # format code
```

Docker setup:

```bash
make lint    # check for issues
make fix     # auto-fix and format
```

### Pre-commit hooks (optional but recommended)

```bash
make install-formatter
```

After this, lint runs automatically on every `git commit`.

---

## Making Changes

1. **Fork** the repo and create a branch off `main`:

   ```bash
   git checkout -b your-feature-name
   ```

2. **Write your code.** Keep changes focused — one concern per PR makes review faster.

3. **Add or update tests** in `tests/unit/` for any logic you changed. We aim to keep coverage above 80%.

4. **Run the unit tests** and confirm everything passes. Use the commands in [Running Tests](#running-tests) for your setup.

5. **Run lint** and fix any issues. Use the commands in [Linting and Formatting](#linting-and-formatting) for your setup.

6. **Update the docs** in `docs/` or `README.md` if your change affects user-facing behaviour.

7. **Add a CHANGELOG entry** under `[Unreleased]` in `CHANGELOG.md`:

   ```markdown
   ## [Unreleased]

   ### Added
   - Brief description of what you added (#PR number)
   ```

---

## Submitting a PR

- **Target branch:** `main`
- Title should be clear and imperative: `Fix screenshot not attached when using xdist`, not `fixes`
- Link the related issue with `Closes #123` in the PR description

### PR checklist

Before marking as Ready for Review:

- [ ] Unit tests and lint pass using the local or Docker commands above.
- [ ] Tests added or updated for changed behaviour
- [ ] README / docs updated if user-facing behaviour changed
- [ ] Changelog entry added under `[Unreleased]` in `CHANGELOG.md`
- [ ] PR description explains what changed and why
- [ ] Issue linked with `Closes #123` (if applicable)

---

## Changelog

We follow [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). Every PR that changes behaviour, fixes a bug, or adds a feature should include an entry in `CHANGELOG.md` under `[Unreleased]`.

Use these section headings:

| Section | When to use |
|---|---|
| `Added` | New features or flags |
| `Changed` | Behaviour changes to existing features |
| `Fixed` | Bug fixes |
| `Deprecated` | Features being phased out |
| `Removed` | Removed features |
| `Security` | Security fixes |
| `Maintenance` | Dependency bumps, CI changes, refactors with no user impact |

Example:

```markdown
## [Unreleased]

### Fixed
- Screenshot not attached to report when test name contains special characters (#142)
```

---

## Versioning

We follow [Semantic Versioning](https://semver.org/):

| Type | Example | When |
|---|---|---|
| `PATCH` | `1.0.1` | Bug fixes, docs, performance, dependency bumps |
| `MINOR` | `1.1.0` | New features, backwards-compatible |
| `MAJOR` | `2.0.0` | Breaking changes |

Maintainers handle version bumps and releases — you don't need to change the version number in your PR.

---

## Questions?

- Open an [Issue](https://github.com/reporterplus/pytest-html-plus/issues) for bugs or feature ideas
- Start a [Discussion](https://github.com/reporterplus/pytest-html-plus/discussions) for questions or design ideas
