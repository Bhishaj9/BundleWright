# bundlewright

[![ci](https://github.com/Bhishaj9/BundleWright/actions/workflows/ci.yml/badge.svg)](https://github.com/Bhishaj9/BundleWright/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![python: 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

Build a **deployable, self-verifying release bundle** from a repository: source
context, `docker-compose.yml`, optional observability stack, optional bundled
Postgres, embedded credentials, launchers, manifest, `SHA256SUMS`, and a
`.tar.gz` whose size and SHA-256 are printed for handoff.

A *wright* is a maker. `bundlewright` makes bundles — nothing else.

- stdlib only, no dependencies
- deterministic output (byte-reproducible archives with fixed config/env inputs)
- refuses recorded-invalid model/location pairs and missing prerequisites
- writes `SHA256SUMS` after every file and verifies its own self-test fixtures

## Install

Zero-install (works from the repo root):

```bash
python -m bundlewright --self-test
```

Install to get the `bundlewright` command:

```bash
uv tool install .        # or: pipx install .
bundlewright --tool-version
```

`--version` is the **bundle version**, not the tool version.

## Quick start

Per-project values live in a profile (`bundle.json`) at the target repo root.
Copy `skills/bundlewright/bundle.example.json` to `<repo>/bundle.json`, fill in
the project's values, then build:

```bash
python -m bundlewright \
  --repo <path-to-project> \
  --config <path-to-project>/bundle.json \
  --version vX.Y.Z \
  --image-tag <image>:<tag> \
  --out-dir <artifact-dir>
```

`bundle.json` is the source of truth for models, locations, service name,
env wiring and features. Merge order is built-in defaults ← `bundle.json` ← CLI
flags. See `skills/bundlewright/SKILL.md` for the full profile reference and
verification workflow.

Output: `<out-dir>/<bundle>/` and `<out-dir>/<bundle>.tar.gz`, printing
`size_kb` and `sha256` of the archive.

Flag-only runs (no profile) are still supported for quick experiments; supply
`--location`, `--model` (and `--live-location`, `--live-model` when used) plus
the run-specific flags.

Common flags:

```
--repo --config --name --version --image-tag --out-dir
--service-name --python-source --env-file --compose-template --port
--project-name --container-name --no-observability
--with-postgres --no-postgres
--embed-secrets PATH
--location --live-location --model --live-model --cors-origin
--dry-run --json --allow-unverified-models
--self-test --tool-version
```

`--dry-run` prints the plan and writes nothing (it does not require
`--version` or `--image-tag`). `--json` prints a machine-readable result.

## What the bundle contains

```
<bundle>/
  application/          # source context: src/, templates/, Dockerfile, pyproject.toml, uv.lock, .dockerignore
  observability/        # loki/, alloy/, grafana/ + provisioning (unless --no-observability)
  secrets/              # embedded credentials when --embed-secrets is used, else README.md
  db/migrations/        # when --with-postgres / include_postgres is enabled
  .env  .env.example
  docker-compose.yml    # <service_name> + optional db + loki/alloy/grafana
  deploy.sh deploy.ps1 launcher.sh launcher.cmd verify.sh verify.ps1
  VERSION.txt RELEASE_MANIFEST.md SECURITY.md SHA256SUMS
```

## Invariants (each one exists because a release broke without it)

1. **Literal compose values.** Model, location, feature and profile env values
   (`extra_env`, `compose_passthrough`) are written as literal strings, not
   `${VAR:-default}`. A stray host environment variable otherwise overrides the
   bundle `.env` and produces `503 PROVIDER_UNAVAILABLE` in production. Only
   declared deployer-owned keys (`required_env`, `compose_interpolated`,
   `HOST_PORT`, `COMPOSE_PROJECT_NAME`, `POSTGRES_PASSWORD`,
   `GRAFANA_ADMIN_PASSWORD`) are interpolated.
2. **Checksums last.** Write every file → `SHA256SUMS` → `tar.gz` → hash the
   archive. Generating sums before final edits makes the archive fail its own
   integrity check.
3. **Executable bits are explicit.** Windows has no exec bit to copy, so the
   packager sets `0755` for `.sh`/`.cmd` and `0644` otherwise. Without it,
   `./launcher.sh up` fails with *Permission denied* on Linux.
4. **Single-command deploy.** Both `launcher.sh up` (Linux/macOS) and
   `launcher.cmd up` (Windows) exist; they start the app (plus bundled DB when
   present) and wait for readiness. `deploy.sh full` includes observability.
5. **Model reality is enforced.** The recorded `KNOWN_INVALID` pairs are
   rejected; `--allow-unverified-models` is the explicit escape hatch. Other
   model/location names are accepted verbatim, so the profile author must verify
   availability.

## Model/location facts

Enforced by `KNOWN_INVALID` (recorded production failures):

| Model | Location | Why |
|---|---|---|
| `gemini-3.8-flash` | `asia-south1` | 404 — model not published there |
| `gemini-live-2.5-flash-native-audio` | `asia-south1` | WebSocket close 1008 — works in `us-central1`, `europe-west4`, `us-east4` |

Reference only (not enforced automatically): `asia-south1` publishes
`gemini-3.5-flash`, `gemini-3.5-flash-lite`, `gemini-2.5-flash`. Text/vision
location and `GEMINI_LIVE_LOCATION` are independent settings. Record each
project's verified matrix in that project's `bundle.json`; do not copy them from
another project.

## Verify a bundle

```bash
mkdir -p /tmp/verify && tar -xzf <bundle>.tar.gz -C /tmp/verify
cd /tmp/verify/<bundle>
sha256sum -c SHA256SUMS          # 0 bad
grep -E '^(VERTEXAI_LOCATION|GEMINI_LIVE_MODEL|GEMINI_LIVE_LOCATION)=' .env
grep -nE '^[[:space:]]*- (GEMINI_|VERTEXAI_LOCATION=)' docker-compose.yml
docker compose up -d --build
curl -s localhost:7500/ready
```

Then exercise the endpoints listed in `VERSION.txt` (`endpoints` in
`bundle.json`). If the target project ships an API test collection, export it
and run it against `http://127.0.0.1:${HOST_PORT}` — cloud-hosted runners cannot
reach `127.0.0.1`.

## How the bundle behaves when broken

| Symptom | Cause | Fix |
|---|---|---|
| `503 PROVIDER_UNAVAILABLE` after 80s+ | model absent in that location, or host env overrode compose | use a published model/location in `bundle.json`; keep compose literal |
| `./launcher.sh: Permission denied` | `.sh` not `0755` in the archive | rebuild with this tool |
| archive fails `SHA256SUMS` | sums generated before final edits | rebuild (ordering is enforced) |
| WS `403` from a browser | origin not allowlisted, or query missing auth tuple | set `cors_origins`; send the full auth tuple |
| env key missing in compose | key not in `extra_env`, `compose_passthrough`, `required_env`, `compose_interpolated`, or carrier `.env` | add it to the right profile section and rebuild |

## Development

```bash
python -m bundlewright --self-test     # 28 checks
pytest -q                              # wrapper tests around the self-test + docs
```

## License

MIT.
