# Configuration and shared code

## Intention

This guide explains the shared settings and modules the demo scripts rely on. Their purpose is to make execution explicit, reproducible, bounded, and safe to publish. Configuration should describe expected behavior; application code must still enforce security and budgets.

## Project configuration files

| File | Purpose | Good practice represented |
|---|---|---|
| `pyproject.toml` | Python metadata, supported versions, dependencies, build/test configuration | One canonical dependency declaration |
| `uv.lock` | Exact resolved package graph and hashes | Repeat installs with reviewed versions |
| `.python-version` | Project interpreter selection (`3.12`) | Align local runtime with tested version |
| `.env.example` | Safe list of configuration keys and defaults | Never store real secrets in the template |
| `.gitignore` | Excludes secrets, envs, caches and local data | Prevent accidental publication of machine state |
| `.env` | Optional local values, ignored by Git | Local convenience, not a secure secrets vault |

### `pyproject.toml`

- `[project]` gives package identity and `requires-python = ">=3.12,<3.14"`.
- `dependencies` lists runtime packages: OpenAI client/Agents SDK for paid inference, Pydantic for contracts, HTTPX/Beautiful Soup for constrained retrieval, and python-dotenv for local config.
- `[dependency-groups].dev` holds pytest tooling, keeping test dependencies distinct from runtime requirements.
- `[build-system]` and Hatchling describe package build behavior so imports work from the managed environment.
- `[tool.pytest.ini_options]` configures test discovery and async behavior.
- Version floors in this file are not exact pins; the lockfile contains the resolved versions.

### `uv.lock` and `.python-version`

Do not hand-edit the lockfile. After an intentional dependency change, update project metadata with uv, run `uv lock`, inspect the lock diff, then verify using `uv sync --locked`. The locked flag fails rather than silently changing the lock. The lock can be large because it records transitive dependencies/platform markers.

### Environment variables and `.env.example`

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | Credential for paid hosted modes; blank in example |
| `OPENAI_MODEL` | Explicit model selection, default `gpt-6-luna` |
| `OPENAI_REASONING_EFFORT` | Model reasoning setting; default `low` |
| `APP_DATA_DIR` | Local database root, default `.local/data` |
| `LOG_LEVEL` | Diagnostic verbosity, default `INFO` |

Copy `.env.example` to `.env` only for local use. `load_dotenv(override=False)` means an already-set process environment variable wins over `.env`. Never commit or print a real key. Dotenv improves convenience; production secrets should use an appropriate secret manager.

### `.gitignore`

This repository ignores `.env`, virtual environments, caches, SQLite files, logs, outputs, and local working data. Before committing, inspect `git status`; ignore rules are defense in depth, not a substitute for checking staged files.

## Shared code map

| Module / symbol | Purpose | Control lesson |
|---|---|---|
| `common/cli.py: add_mode_flags` | Adds mutually exclusive execution flags | Mode selection is explicit |
| `selected_mode` | Defaults to offline; maps explicit mode flags to their execution modes | No silent fallback |
| `ModelConfig` | Immutable model and runtime settings | Pass config as data |
| `load_model_config` | Loads dotenv, checks credentials/endpoint/model/reasoning | Fail early with actionable errors |
| `make_agent` | Selects Responses API, disables hosted tracing, sets output/reasoning options | SDK setup is centralized |
| `common/schemas.py` enums | Legal modes, routes, workers, statuses, decisions | Reject unknown categories |
| `ResearchRequest` / `ResearchPlan` / task models | Request and plan contracts | Validate before dispatch |
| `SourceRecord` / `EvidenceRecord` / `Claim` / `ResearchBrief` | Evidence and report contracts | Trace claim references to stored sources |
| `Evaluation` / `RunState` | Feedback decisions and checkpoint state | Persist workflow progress explicitly |
| `RuntimeCounters` / `RuntimeLimits` | Counts and caps for execution | Models cannot raise limits |
| `RuntimeBudget` | Enforces elapsed time and request/tool caps | Runtime controls live outside prompts |
| `BudgetExceeded` | Deterministic stop signal | Not a transient error to retry blindly |
| `estimate_cost_usd` | Estimates cost only when usage is known | Estimate is not an invoice; unknown is not zero |
| `RedactingFilter` / `configure_logging` | Local run diagnostics with basic defensive redaction | Log stable IDs/codes, not secrets/payloads |
| `common/model_backend.py: run_typed` | Small typed SDK adapter | Provider boundary; not used by all demos |

### Important configuration terms

- **Dependency:** package this project needs; **transitive dependency:** package required by another dependency.
- **Lockfile:** exact resolved dependency graph used for repeatable setup.
- **Environment variable:** process-level configuration; useful for secrets and deployment-specific values.
- **Responses API:** OpenAI API surface used by the SDK configuration.
- **Hosted tracing:** SDK/provider trace transmission; disabled here in favor of local logs.
- **Concurrency limit:** maximum work running at once.
- **Deadline:** total workflow time. **Operation timeout:** maximum wait for one action.
- **Retry / revision / research round:** technical retry, quality improvement, and additional evidence gathering are separate counters.
- **Checkpoint:** saved workflow state used to resume.
- **Tenant isolation:** protection between customers; a local run ID is not enterprise tenant isolation.

## Commands and every flag

Run from repository root in PowerShell or POSIX shell:

| Command | Explanation |
|---|---|
| `uv sync --locked` | Install exact locked graph; fail if lock and project declarations disagree |
| `uv run --no-sync python demos/00_baseline.py --offline` | Run baseline with fixtures; `--no-sync` skips installation after setup; `--offline` avoids inference/network |
| `uv run --no-sync python -m pytest -q` | Run pytest as a module; `-q` prints concise output |
| `uv run --no-sync python -m deep_research.main --offline --help` | Show app flags; `-m` runs module by package name |
| `uv run --no-sync python -m deep_research.main --offline --scenario partial-failure` | Inject a fixture worker failure |
| `uv run --no-sync python -m deep_research.main --offline --question "Compare two observability platforms"` | Pass one custom question; shell quotes preserve spaces |
| `uv run --no-sync python -m deep_research.main --offline --run-id learner-01` | Set explicit checkpoint/evidence scope |
| `uv run --no-sync python -m deep_research.main --offline --run-id learner-01 --resume` | Resume matching saved run; `--resume` does not intentionally reset stored counters |
| `uv run --no-sync python demos/06_autonomous_agent.py --openai` | Optional paid inference/tool-choice comparison |

Do not combine mode flags. `--openai` is paid GPT-6 Luna inference using fixture research data. `--live` is intended to add permitted free public-source calls, but the integrated CLI currently validates paid configuration and stops without running the workflow; see [Full application walkthrough](full-application.md). There is no Ollama or other local-model mode.

## Safe config-change workflow

1. Add a dependency only when a concrete feature needs it.
2. Update project metadata with uv, run `uv lock`, review the diff.
3. Run `uv sync --locked` and the relevant checks in the supported Python version.
4. Add non-secret settings to `.env.example`; keep credentials blank.
5. Keep generated files under ignored `.local/` and inspect Git status.
