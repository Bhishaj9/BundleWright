# bundlewright

[![ci](https://github.com/Bhishaj9/BundleWright/actions/workflows/ci.yml/badge.svg)](https://github.com/Bhishaj9/BundleWright/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![python: 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

Build a **deployable release bundle** from a service repository: application
source, `docker-compose.yml`, optional observability stack, optional bundled
Postgres+pgvector, `.env`/`.env.example`, optional embedded credential,
launchers, manifests, `SHA256SUMS`, and a `.tar.gz` whose size in KB and
SHA-256 are printed for handoff.

`bundlewright` packages bundles; it does not deploy them or contact the network.

- stdlib only, no runtime dependencies
- deterministic output: unchanged repo, profile and env inputs produce a
  byte-identical archive (fixed `mtime`, sorted walks, LF newlines, no BOM)
- rejects recorded-invalid model/location pairs and missing prerequisites
- refuses unfilled `<...>` profile placeholders, unknown profile keys, path
  escapes and secret-shaped keys in literal env sections
- `--self-test` builds a temporary fixture repo, checks 28 invariants and
  writes nothing outside a temp directory

**Scope.** The builtin compose renderer writes a LiteLLM/Vertex AI model-matrix
env contract (`LITELLM_*`, `VERTEXAI_LOCATION`, `GEMINI_LIVE_*`,
`GOOGLE_APPLICATION_CREDENTIALS`). For other providers or stacks, supply a
custom `compose_template` or use the profile env sections to pass your own keys.
The skill and example profile are project-agnostic.

## Requirements

Host:

- Python ≥ 3.9 (stdlib only)
- Docker with Compose v2 (`docker compose`, not `docker-compose`) to verify a bundle
- `curl` for the POSIX readiness probe; PowerShell 5.1+ and `tar.exe`
  (Windows 10+) or Git Bash/WSL on Windows

Target repository:

- configured `python_source` directory (default `src/`)
- `Dockerfile`, `pyproject.toml`, `uv.lock` (a uv-managed Python project)
- a carrier env file (default `<repo>/.env`, or `--env-file`); every key listed
  in `required_env` must be present and non-empty there
- `observability_source` directory (default `deployment/observability`) while
  observability is enabled — observability is **on by default**, pass
  `--no-observability` when the repo has no stack
- a service exposing `GET /ready` on the configured port (the compose
  healthcheck and `verify.sh`/`verify.ps1` probe it)
- when Postgres is bundled: a `postgres_migrations` directory and a non-empty
  `POSTGRES_PASSWORD` in the carrier env file
- a credential file if the bundle mounts secrets: `secrets/<secret_name>`
  (default `secrets/service-creds.json`), embedded with `--embed-secrets` or
  placed by the operator before deploy

## Install

Zero-install (run from the bundlewright checkout root):

```bash
python -m bundlewright --self-test
```

Install to get the `bundlewright` command:

```bash
uv tool install .        # or: pipx install .
bundlewright --tool-version
```

`--version` is the **bundle version**, not the tool version. The packaged
`skills/bundlewright/` directory (`SKILL.md` and `bundle.example.json`) ships in
the source checkout, not inside the installed wheel — copy the example profile
from a checkout.

## Quick start

Copy [skills/bundlewright/bundle.example.json](skills/bundlewright/bundle.example.json)
to `<repo>/bundle.json`, replace every `<...>` placeholder and example value
(including disabled sections and `cors_origins`), then build:

```bash
REPO=/path/to/project
python -m bundlewright \
  --repo "$REPO" \
  --config "$REPO/bundle.json" \
  --version vX.Y.Z \
  --image-tag app:vX.Y.Z \
  --out-dir /path/to/artifacts
```

PowerShell equivalent (single line):

```powershell
py -m bundlewright --repo C:\src\project --config C:\src\project\bundle.json --version v1.0.0 --image-tag app:v1.0.0 --out-dir C:\artifacts
```

- Run from the bundlewright checkout (`python -m bundlewright`) or use the
  installed `bundlewright` command.
- `bundlewright` does **not** auto-discover `bundle.json`; always pass
  `--config`. `--config` resolves against the current directory. Relative path
  values in the profile (`python_source`, `env_file`, `observability_source`,
  `postgres_migrations`, `secret_path`, `compose_template`, `out_dir`) and the
  `--out-dir`, `--embed-secrets` and `--compose-template` flags resolve against
  `--repo`. Prefer absolute paths.
- `--out-dir` defaults to `<repo>/dist/bundles` and must not equal the repo root.
- `version` and `image_tag` may live in `bundle.json` instead of the command
  line; `--version`/`--image-tag` override the profile.
- Do this first for a new profile: `--dry-run` prints the plan and writes
  nothing. It skips only the `version`/`image-tag` requirement; all other
  validation (source files, env file, `required_env` keys, observability
  source, migrations, template) still applies.
- With `--config`, do not pass contradicting `--model`, `--location`,
  `--live-model`, `--live-location` or `--cors-origin` flags; CLI flags win
  silently and duplicate the profile.

Profile contract (full reference in [SKILL.md](skills/bundlewright/SKILL.md)):

- Required unless supplied by CLI flag: `models.provider`, `models.primary`,
  `locations.text`; set `models.live` and `locations.live` together, or both
  empty.
- A remaining `<...>` placeholder anywhere in the profile (even in keys of a
  disabled feature such as `postgres_db` while `include_postgres` is false),
  an unknown key, or a wrong value type exits `2` with `ERROR:` on stderr
  before any file is written.
- Example values such as `cors_origins: ["https://app.example.com"]`,
  `required_env: ["APP_API_KEY"]` and the example `compose_passthrough` keys are
  not placeholders — replace them with your project's real values/keys.
- Merge order is built-in defaults ← `bundle.json` ← CLI flags. Objects merge
  key-by-key; lists are replaced, not appended. `$` in literal compose values
  is escaped as `$$`.

Flag-only mode (no profile) is for local experiments. Defaults are provider
`vertex_ai` (there is no `--provider` flag), `python_source=src`, `port=7500`,
`env_file=.env`, `out_dir=dist/bundles`, `service_name=app`, observability on,
`observability_source=deployment/observability`, and empty models/locations:

```bash
python -m bundlewright --repo . --version v1.0.0 --image-tag app:v1.0.0 \
  --model gemini-3.5-flash --location asia-south1 --no-observability
```

For any real handoff, use a profile. `--live-model` and `--live-location` must
be passed together or not at all.

### Profile env wiring

The container never receives the bundle-root `.env`; runtime env keys must be
declared in one of these profile sections:

| Section | Emits in `docker-compose.yml` | Value source | Rejects |
|---|---|---|---|
| `extra_env` | literal `KEY=value` (also written to bundle `.env`) | `bundle.json` | credential-shaped keys, collisions with pinned keys |
| `required_env` | `${KEY}` (no default) | carrier `.env` at build time; must be non-empty | duplicates, keys that must stay literal |
| `compose_passthrough` | literal `KEY=value` | resolved bundle `.env`; missing/empty keys omitted | credential-shaped keys, already-pinned keys |
| `compose_interpolated` | `${KEY:-default}` | deployer supplies at `docker compose up`; empty default resolves to empty | collisions with pinned keys |

Model, location and configured `features` values are always literal in compose.
`features` is an optional legacy map (`improve_second_pass`,
`consolidated_analyze`); prefer `extra_env` for new feature flags.

### Bundled Postgres (optional)

`--with-postgres` (or `"include_postgres": true` in the profile) adds a `db`
service using `postgres_image` (default `pgvector/pgvector:pg16`), copies
`postgres_migrations` to `db/migrations`, wires
`DATABASE_URL=postgresql://<user>:${POSTGRES_PASSWORD}@db:5432/<db>`, and makes
the app wait for the database healthcheck. It requires a non-empty
`POSTGRES_PASSWORD` in the carrier env file (kept deterministic across rebuilds)
and an existing migrations directory. Use `--no-postgres` to override a profile
that enables it.

Migrations mount at `/docker-entrypoint-initdb.d`, so they run only when the
`db-data` volume is first initialised. Adding migrations later requires
`docker compose down -v` (destroys data) or applying the SQL manually. Use
bundled Postgres for internal/self-contained testing; production deployments
should ship the database separately.

## Outputs and bundle layout

The tool writes `<out-dir>/<bundle>/` (the **staging directory** — a build
artifact, not for handoff) and `<out-dir>/<bundle>.tar.gz` (the artifact to
verify and hand off), then prints `size_kb`, `sha256` and `files`. `<bundle>` is
`name` in `bundle.json`, `--name`, or the repo directory basename.

```
<bundle>/
  application/          # <python_source>/ (default src/), templates/ (empty if absent),
                        # Dockerfile, pyproject.toml, uv.lock, generated .dockerignore
  observability/        # loki/, alloy/, grafana/ + provisioning (unless --no-observability)
  secrets/              # embedded credential with --embed-secrets; else README.md
  db/migrations/        # when Postgres is bundled
  .env  .env.example
  docker-compose.yml    # builtin: <service_name> + optional db + loki/alloy/grafana;
                        # custom --compose-template replaces this wiring
  deploy.sh deploy.ps1 launcher.sh launcher.cmd verify.sh verify.ps1
  VERSION.txt RELEASE_MANIFEST.md SECURITY.md SHA256SUMS
```

- `.env` is a copy of the carrier env file with profile overrides applied.
  `.env.example` redacts keys ending in `_API_KEY`, `_PASSWORD`, `_SECRET` or
  `_TOKEN` to `your_<key>_here`; values such as project IDs, regions and model
  names remain visible.
- `--embed-secrets PATH` copies that file to `secrets/<secret_name>` (default:
  basename of `PATH`). Without it, only `secrets/README.md` is written and
  compose still mounts `./secrets/<secret_name>` (default
  `service-creds.json`) at `/run/secrets/<secret_name>` — **the stack will not
  start until that file exists**.
- Source copying always skips cache dirs, `.env`/`.env.*`, `secrets/`,
  `id_rsa*`, `*.pem`, `*.key`, `*.p12`, and the output directory itself;
  `exclusions` defaults to `["tests/", "postman/"]` and adds project patterns.
- Default `launcher.* up` starts only the app service (plus `db` when bundled)
  and waits for health/readiness. `./deploy.sh full` also starts observability;
  `deploy.ps1` has no `full` action (use `docker compose up -d --build` on
  Windows for the full stack). `verify.*` only probes `/ready`; it never starts
  containers.
- Observability containers publish fixed loopback ports `127.0.0.1:3100`,
  `127.0.0.1:12345`, `127.0.0.1:3000`; Grafana defaults to `admin`/`admin`
  unless `GRAFANA_ADMIN_PASSWORD` is set; Alloy mounts
  `/var/run/docker.sock:ro`.

### CLI flags

Run `bundlewright --help` for the complete list. Common flags:

- Profile/build: `--repo PATH`, `--config PATH`, `--version VER`,
  `--image-tag TAG`, `--out-dir DIR`, `--name NAME`
- Target repo: `--service-name NAME`, `--python-source DIR`, `--env-file PATH`,
  `--compose-template PATH|builtin`, `--port N`, `--project-name NAME`,
  `--container-name NAME`, `--embed-secrets PATH`
- Features: `--include-observability` / `--no-observability` (alias
  `--no-include-observability`), `--with-postgres` / `--no-postgres`,
  `--cors-origin ORIGIN` (repeatable; replaces the profile list)
- Flag-only model matrix: `--location REGION`, `--live-location REGION`,
  `--model NAME`, `--live-model NAME`
- Validation/inspection: `--dry-run`, `--allow-unverified-models`, `--json`,
  `--self-test`, `--tool-version`

`--json` prints one JSON object on success: `dry_run`, `bundle`, `staging_dir`,
`archive`, `plan` for dry runs; plus `size_bytes`, `size_kb`, `sha256`, `files`,
`models`, `locations` for real builds. Failures print `ERROR: ...` to stderr
with exit code `2` and no JSON.

## Security

A bundle always contains a copy of the carrier env file (default `.env`), which
may hold provider and service credentials. `--embed-secrets` additionally
places a credential file under `secrets/`.

- Never commit `*.tar.gz`, `.env`, `secrets/` or embedded secrets to a repo.
  Hand off the archive over a private channel; rotate credentials if it leaks.
- Verify the archive hash printed by the tool and run `sha256sum -c SHA256SUMS`
  from the extracted bundle before deploying.
- Treat the staging directory like the archive: it contains plaintext `.env`
  and any embedded credential.

See [SECURITY.md](SECURITY.md) for credential handling and disclosure.

## Invariants

1. **Literal compose values (builtin renderer).** Model, location, feature,
   `extra_env` and `compose_passthrough` values are literal; only
   `required_env`, `compose_interpolated`, `HOST_PORT`, `COMPOSE_PROJECT_NAME`,
   `POSTGRES_PASSWORD` (when Postgres is bundled) and `GRAFANA_ADMIN_PASSWORD`
   are interpolated. A custom `compose_template` replaces this wiring and must
   carry its own env block.
2. **Checksums last.** Files → `SHA256SUMS` → `tar.gz` → archive hash.
3. **Executable bits explicit.** `0755` for `.sh`/`.cmd` and directories,
   `0644` otherwise.
4. **Single-command deploy.** Both `launcher.sh up` and `launcher.cmd up` start
   the app (plus bundled `db` when enabled); `deploy.sh full` adds
   observability.
5. **Model reality is enforced narrowly.** Only the recorded `KNOWN_INVALID`
   pairs are rejected; any other model/location pair is accepted verbatim.
   `--allow-unverified-models` is the explicit escape hatch.
6. **Live config is verified from the artifact.** Check pinned live
   model/location/voice in the extracted `.env` and compose file before deploy.

Full skill workflow and failure table: [skills/bundlewright/SKILL.md](skills/bundlewright/SKILL.md).

## Verify a bundle

```bash
OUT=/path/to/artifacts
BUNDLE=project
sha256sum "$OUT/$BUNDLE.tar.gz"        # must equal the sha256 printed by the tool
rm -rf /tmp/verify && mkdir -p /tmp/verify
tar -xzf "$OUT/$BUNDLE.tar.gz" -C /tmp/verify
cd "/tmp/verify/$BUNDLE"
sha256sum -c SHA256SUMS                # expect all OK, no FAILED; exit 0
# macOS: shasum -a 256 -c SHA256SUMS
```

On Windows extract with `tar -xzf <archive> -C $env:TEMP\verify`, compare the
archive hash with `(Get-FileHash -Algorithm SHA256 <archive>).Hash.ToLower()`,
and run the POSIX checksum/grep commands in Git Bash or WSL (or compare each
`SHA256SUMS` entry with `Get-FileHash -Algorithm SHA256`, lowercasing both).

Before starting the stack, place the credential file if it was not embedded:

```bash
cp /path/to/credential.json secrets/service-creds.json   # or the profile's secret_name
```

Start and probe (default launchers exclude observability; `deploy.sh full`
includes it):

```bash
./launcher.sh up      # app (+ db), waits for healthy
./deploy.sh up        # app (+ db), then runs ./verify.sh
./deploy.sh full      # everything incl. loki/alloy/grafana
./verify.sh           # polls GET /ready on ${HOST_PORT:-<port>}
# Windows: launcher.cmd up, .\verify.ps1; for the full stack use docker compose up -d --build
```

Check the pinned values in the extracted artifact:

```bash
PORT=$(grep -E '^HOST_PORT=' .env | cut -d= -f2)   # fallback: configured port (default 7500)
grep -E '^(LITELLM_|VERTEXAI_LOCATION=|GEMINI_LIVE_|DEFAULT_INFERENCE_REGION=|CONVERSATION_)' .env
grep -nE '^[[:space:]]*- (LITELLM_|VERTEXAI_LOCATION=|GEMINI_|DEFAULT_INFERENCE_REGION=)' docker-compose.yml
```

The compose grep applies to the builtin renderer only; a custom
`compose_template` supplies its own env block. A `GEMINI_LIVE_MODEL` line left in
`.env` from the carrier file is not passed to the container unless configured
in the profile; trust the compose grep and the profile.

Checklist:

- Archive SHA-256 matches the tool output; `sha256sum -c SHA256SUMS` exits `0`
  with no `FAILED` lines.
- `.env` and `docker-compose.yml` pin primary/reasoning/fallback/vision/live
  models, text/live locations, thinking level, `extra_env`, CORS and pinned
  runtime values from the profile.
- `required_env` emits `${KEY}`; `compose_interpolated` emits `${KEY:-...}`;
  `compose_passthrough` emits literal lines; only declared keys are
  interpolated.
- Observability files exist when enabled; `db` service and `db/migrations`
  exist when Postgres is enabled; launchers are executable.
- Never edit files inside a bundle to fix a deployment — change the profile or
  source and rebuild so `SHA256SUMS` stays true.

Then exercise the endpoints listed in `VERSION.txt` (`endpoints` in
`bundle.json`, a list of `{method, path, purpose}`; defaults are `GET /health`
and `GET /ready`). A test collection in the source repo is not packaged
(`tests/` and `postman/` are excluded by default) — run it from the source repo
against `http://127.0.0.1:$PORT`. A hosted CI runner cannot reach your local
`127.0.0.1`.

### Model/location facts

The tool rejects only pairs recorded in `KNOWN_INVALID` in
`bundlewright/cli.py` — currently `gemini-3.8-flash` and
`gemini-live-2.5-flash-native-audio` in `asia-south1` (404 and WebSocket 1008
respectively; Live works in `us-central1`, `europe-west4`, `us-east4`).
`KNOWN_INVALID` is code, not a `bundle.json` key. Any other model/location pair
is accepted verbatim, so verify availability against the provider's current
model list for the target region and record the verified matrix in that
project's `bundle.json`; do not copy another project's matrix.

## Failure table

Validation failures print `ERROR: ...` to stderr and exit `2`; a failing
`--self-test` exits `1`. Full table: [SKILL.md](skills/bundlewright/SKILL.md#failure-table).

| Symptom | Cause | Fix |
|---|---|---|
| `503 PROVIDER_UNAVAILABLE` after ~80s (healthcheck window: 20s start period + 6 × 10s retries) | model absent in that location | pin a model/location confirmed available in that region in `bundle.json` and rebuild |
| `include_postgres requires a non-empty POSTGRES_PASSWORD` | Postgres enabled without password in carrier env | add `POSTGRES_PASSWORD` to the carrier env file (or use `--no-postgres`) |
| `still contains an example placeholder` / `unknown config key` / `must be a ...` | copied example not filled, typo, wrong type | replace every `<...>` value (including disabled sections), use documented keys/types |
| `credential ... compose_passthrough` | secret-shaped key in a literal section | move it to `compose_interpolated` (or `required_env` if required at build time) |
| `config file not found` / `env file not found` / `required source file not found` | wrong relative path or missing target prerequisite | pass an absolute `--config`; create the env file; check the target repo prerequisites |
| env key missing in compose | key only in carrier `.env` (the container never sees the root `.env`) or not listed in a profile env section | add it to `extra_env`, `compose_passthrough`, `required_env` or `compose_interpolated` and rebuild |
| `./launcher.sh: Permission denied` | `.sh` lost exec bit | rebuild with bundlewright |
| archive fails `SHA256SUMS` | sums generated before final edits | rebuild (ordering is enforced) |
| browser WebSocket `403` | origin not allowlisted or missing auth query parameters | add the origin to `cors_origins`, rebuild, and send the auth parameters the service expects |

## Development

```bash
git clone https://github.com/Bhishaj9/BundleWright.git
cd BundleWright
python -m pip install -e ".[dev]"     # or: python -m pip install pytest
python -m bundlewright --self-test    # expect: SELF-TEST PASSED (28 checks)
python -m bundlewright --tool-version # expect: bundlewright 1.0.0
python -m pytest                      # expect: 5 passed
```

CI runs the self-test, `--tool-version` and pytest on Python 3.9, 3.12 and 3.13
and builds an sdist + wheel. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
gate and invariants, and [CHANGELOG.md](CHANGELOG.md) for changes (the profile
and Postgres features are currently under `Unreleased` on `main`; released
1.0.0 predates them).

## See also

- [skills/bundlewright/SKILL.md](skills/bundlewright/SKILL.md) — full profile
  schema, invariants, verification checklist and agent failure table
- [skills/bundlewright/bundle.example.json](skills/bundlewright/bundle.example.json) — starter profile
- [SECURITY.md](SECURITY.md) — credential handling and disclosure
- [CONTRIBUTING.md](CONTRIBUTING.md) — development gate and invariants
- [CHANGELOG.md](CHANGELOG.md) — version history
- [LICENSE](LICENSE) — MIT
