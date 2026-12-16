---
name: bundlewright
description: Build and verify a deployable, self-verifying release bundle from any service repository using the bundlewright CLI and a per-project bundle.json profile. Use when asked to package, bundle, release or hand off a deployable artifact, or when a bundle shipped with a wrong model/location, failing checksums, or a launcher that would not run.
argument-hint: --repo <path> --config <repo>/bundle.json --version <vX.Y.Z> --image-tag <image>:<tag>
license: MIT
metadata:
  author: Gaurav Vashistha <gaurav.vashistha09@gmail.com>
  version: "2.0.0"
---

# bundlewright — Skill + Project Profile

One stdlib-only CLI. Zero install required: run it from a checkout of the
bundlewright repo (`python -m bundlewright ...`), or install it with
`uv tool install .`.

**The skill is generic. The configuration is per project.** Every target
repository keeps its own `bundle.json` at that repository's root, copied from
`bundle.example.json` in this skill directory and filled in for that project.
Never hardcode one project's service name, models, peers, regions or env keys
into this skill; keep them in that project's `bundle.json`.

## Quick checks

```bash
python -m bundlewright --self-test        # built-in checks
python -m bundlewright --tool-version     # bundlewright's own version
python -m bundlewright --help
pytest -q                                 # test wrapper (development checkout only)
```

`--version` is the **bundle version**, not the tool version.

## Set up a project (once per repo)

1. Copy `bundle.example.json` from this skill directory to `<repo>/bundle.json`.
2. Fill every `<...>` placeholder. The CLI rejects unfilled placeholders,
   unknown profile keys and wrong value types before writing anything.
3. Pin the project's values in `bundle.json`: service identity, the complete
   model matrix that applies to the project, locations, and any pinned runtime
   env values. `models.provider`, `models.primary` and `locations.text` are
   required; set `models.live` and `locations.live` together, or leave both
   empty when the project has no live/realtime model. Do not rely on inherited
   defaults for values that matter.
4. Put runtime values the profile does not pin in `<repo>/.env` (or the path in
   `env_file`): project IDs, provider/service API keys, third-party settings.
   The carrier env file is copied into the bundle `.env`; profile overrides are
   applied on top. Every key listed in `required_env` must be present and
   non-empty in that carrier file. If `include_postgres` is true, it must also
   contain a non-empty `POSTGRES_PASSWORD` (the bundled password stays
   reproducible across rebuilds).
5. The target repository must contain the configured `python_source` directory
   (default `src`), plus `Dockerfile`, `pyproject.toml` and `uv.lock`. When
   observability is enabled, `observability_source` must exist. The packaged
   service must expose `GET /ready` on the configured port.
6. Only pass `--embed-secrets` when the bundle is explicitly supposed to embed
   that credential file (e.g. `<repo>/secrets/<credential>.json`). When omitted,
   the bundle expects the operator to place a credential file at
   `secrets/<secret_name>` — default `secrets/service-creds.json`, overridable
   with `secret_name`. Never commit the produced bundle, `.env`, or embedded
   secrets to git.

## Build

The profile is the source of truth. Pass run-specific values on the command
line and **do not pass contradicting `--model`, `--location`,
`--live-model`, `--live-location`, or `--cors-origin` flags** when using
`--config`:

```bash
python -m bundlewright \
  --repo <path-to-project> \
  --config <path-to-project>/bundle.json \
  --version vX.Y.Z-bundle-N \
  --image-tag <image>:<version>
```

- Run from the bundlewright checkout (with `python -m bundlewright`) or use an
  installed `bundlewright` command. `bundlewright` does **not** auto-discover
  `bundle.json`; always pass `--config`, otherwise the tool falls back to its
  built-in defaults.
- `--config` resolves relative to the current working directory. Relative path
  values in the profile (`python_source`, `env_file`, `observability_source`,
  `postgres_migrations`, `secret_path`, `out_dir`, `compose_template`) resolve
  against `--repo`.
- Optional overrides: `--out-dir <dir>`, `--env-file <path>` (default
  `<repo>/.env`), `--service-name <name>`, `--embed-secrets <path>` (only to
  embed a credential), `--with-postgres` / `--no-postgres`, and
  `--no-observability`.
- `--with-postgres` (or `"include_postgres": true` in the profile) bundles
  Postgres+pgvector and migrations for internal/self-contained testing. For
  production, prefer an independently deployed database bundle and build the
  app without Postgres unless project policy says otherwise.
- `--dry-run` prints the plan and writes nothing; it does not require
  `--version` or `--image-tag`. Do this first for a new profile.
- `--json` prints the machine-readable result.
- `--allow-unverified-models` is an explicit escape hatch only after you have
  verified a model/location pair yourself; never use it silently.
- The CLI writes `<out-dir>/<bundle>.tar.gz` and prints `size_kb` and `sha256`.
  If the team hands off versioned filenames, copy the archive unchanged to
  `<out-dir>/<bundle>-<version>.tar.gz`; the tool-reported hash still applies.
  Never edit inside the archive or recompute its hash by hand.

## Project profile (`bundle.json`) — key reference

Copy `bundle.example.json` (same schema as this block):

```json
{
  "name": "<bundle-name>",
  "service_name": "<service-name>",
  "port": 7500,
  "python_source": "src",
  "include_observability": true,
  "observability_source": "deployment/observability",
  "include_postgres": false,
  "postgres_image": "pgvector/pgvector:pg16",
  "postgres_db": "<db-name>",
  "postgres_user": "<db-user>",
  "postgres_migrations": "db/migrations",
  "env_file": ".env",
  "out_dir": "<artifact-dir>",
  "cors_origins": [
    "https://app.example.com"
  ],
  "models": {
    "provider": "<provider>",
    "primary": "<text-model>",
    "reasoning": "<reasoning-model>",
    "fallbacks": [
      "<fallback-model>"
    ],
    "vision": "<vision-model>",
    "vision_fallbacks": [
      "<vision-fallback-model>"
    ],
    "live": "<live-model>",
    "fallback_thinking_level": "LOW"
  },
  "locations": {
    "text": "<text-region>",
    "live": "<live-region>",
    "conversation": ""
  },
  "extra_env": {
    "APP_FEATURE_FLAG": "<true-or-false>",
    "SECONDARY_MODEL": "<model-name>",
    "VOICE_NAME": "<voice-name>"
  },
  "required_env": [
    "APP_API_KEY"
  ],
  "compose_passthrough": [
    "APP_PROJECT_ID",
    "LLM_TIMEOUT_SECONDS"
  ],
  "compose_interpolated": {
    "EXTERNAL_API_URL": "",
    "EXTERNAL_API_KEY": "",
    "EXTERNAL_TIMEOUT_S": "15"
  }
}
```

`bundle.example.json` is illustrative: every placeholder and example env key
must be replaced with the target project's real values and keys. Derive the key
list from the target repo's `.env.example`, settings module, Dockerfile or
existing compose file.

- `models` values may be bare names (the provider prefix is added from
  `models.provider`) or fully qualified `provider/model` routes.
- `locations.text` and `locations.live` are independent. `locations.conversation`
  is optional and emitted only when set. Live model/location must be set
  together (or both empty).
- `extra_env` is written literally into both the bundle `.env` and
  `docker-compose.yml`. Use it for pinned runtime/model values and feature
  flags. Keys that collide with bundle-pinned env keys or look like credentials
  are rejected.
- `required_env` lists env keys emitted as `${KEY}` (no default) in compose.
  Each must be present and non-empty in the carrier env file.
- `compose_passthrough` reads the resolved bundle `.env` at build time and
  writes literal lines into compose. Missing or empty keys are omitted. Keys
  already emitted from the profile and credential-shaped keys are rejected —
  put deployer-supplied credentials in `compose_interpolated`.
- `compose_interpolated` emits `${KEY:-default}` lines for deployer-owned values
  supplied at `docker compose up` time. An empty default resolves to an empty
  string when the variable is unset.
- `features` is an optional legacy map for `improve_second_pass` and
  `consolidated_analyze` (mapped to `ENABLE_IMPROVE_SECOND_PASS` /
  `ENABLE_CONSOLIDATED_ANALYZE`); prefer `extra_env` for new feature flags.
- Copying the application source always skips cache dirs, `.env`/`.env.*`,
  `secrets/`, `id_rsa*`, `*.pem`, `*.key`, `*.p12`, and the output directory
  itself; `exclusions` adds project-specific paths/patterns on top.
- Other supported keys: `version`, `image_tag`, `app_version`, `project_name`,
  `container_name` (`{project}` and `{service}` are substituted; `""` omits it),
  `log_level`, `exclusions` (applied while copying the application source),
  `purpose`, `credential_model`, `dockerignore`, `enable_ipv6`, `endpoints`
  (list of `{method, path, purpose}` objects rendered into `VERSION.txt`),
  `compose_template` (custom template; placeholders `{{IMAGE_TAG}}`,
  `{{PORT}}`, `{{PROJECT}}`, `{{BUNDLE_NAME}}`, `{{SERVICE_NAME}}`,
  `{{VERSION}}`, `{{SECRET_NAME}}`; it replaces builtin compose env wiring),
  `postgres_image`, `secret_name`, `secret_path`.
- The bundle also writes `.env.example`, redacting keys ending in `_API_KEY`,
  `_PASSWORD`, `_SECRET` or `_TOKEN`.
- Merge order is built-in defaults ← `bundle.json` ← CLI flags. Unknown profile
  keys and wrong types fail with exit code 2.

## Invariants

1. **Literal compose values.** Model, location and feature values, `extra_env`
   and `compose_passthrough` values are literal strings in `docker-compose.yml`,
   never `${VAR:-default}`. Interpolation is limited to `required_env`,
   `compose_interpolated`, `HOST_PORT`, `COMPOSE_PROJECT_NAME`,
   `POSTGRES_PASSWORD` (when Postgres is bundled) and `GRAFANA_ADMIN_PASSWORD`.
   Only those deployer-owned keys stay interpolated.
2. **Checksums last.** Files → `SHA256SUMS` → `tar.gz` → archive hash.
3. **Executable bits explicit.** `0755` for `.sh`/`.cmd`, `0644` otherwise.
4. **Single-command deploy.** Bundle ships `launcher.sh` and `launcher.cmd`,
   plus `deploy.*` and `verify.*`.
5. **Model reality enforced.** Only the tool's `KNOWN_INVALID` table is
   rejected; any other model/location name is accepted and shipped verbatim, so
   the profile author must verify availability. `--allow-unverified-models` is
   the explicit escape hatch.
6. **Live config is project-pinned and verified from the artifact.** Never rely
   on defaults for live model/location/voice; assert them in the extracted
   `.env` and compose file before deploying.

## Verify the artifact (not the staging directory)

```bash
mkdir -p /tmp/verify && tar -xzf <archive>.tar.gz -C /tmp/verify
cd /tmp/verify/<bundle>
sha256sum -c SHA256SUMS                 # 0 bad
grep -E '^(VERTEXAI_LOCATION|GEMINI_LIVE_MODEL|GEMINI_LIVE_LOCATION)=' .env
grep -nE '^[[:space:]]*- (GEMINI_|VERTEXAI_LOCATION=)' docker-compose.yml
```

On Windows, use `tar -xzf <archive>.tar.gz -C $env:TEMP\verify` and PowerShell
`Select-String`/`Get-FileHash` equivalents, or run the checks in Git Bash/WSL.

Checklist before handing over:

- `sha256sum -c SHA256SUMS` (or `shasum -a 256 -c SHA256SUMS`) exits 0 with no
  `FAILED` lines.
- `.env` and `docker-compose.yml` pin the profile's primary/reasoning/fallback/
  vision/vision-fallback/live models, text/live locations, thinking level,
  `extra_env` entries, CORS list, and any pinned runtime values.
- `required_env` values appear as `${KEY}`; `compose_interpolated` values appear
  as `${KEY:-...}`; `compose_passthrough` values appear as literal lines; only
  those deployer-owned keys are interpolated.
- Observability files (Loki/Alloy/Grafana) exist when enabled; Postgres service
  + `db/migrations` exist when enabled.
- Launchers exist and are executable in the archive.
- Never edit files inside a produced bundle to "fix" a deployment — change the
  source/profile and rebuild, so `SHA256SUMS` stays true.

## Model/location facts

Model availability is provider and date dependent; each project's `bundle.json`
is the record of what that project verified. The tool enforces only its
`KNOWN_INVALID` table (currently: `gemini-3.8-flash` and
`gemini-live-2.5-flash-native-audio` are rejected in `asia-south1`). Do not copy
one project's model matrix from this skill into another project; verify the
values against your provider's current model list for the target region and
record the result in that project's `bundle.json`.

## Rules for the agent

- Read the target repo's `bundle.json` before building; if missing, create one
  from `bundle.example.json` and ask only for values you cannot infer from the
  repo/env example. Never invent a model/location/voice/service name.
- Always pass `--config`; the tool does not auto-discover `bundle.json`.
- For a project with a profile, use the profile; do not pass contradicting
  `--model`/`--location`/`--live-*`/`--cors-origin` flags.
- Replace every `<...>` placeholder; the CLI rejects unfilled placeholders and
  unknown keys, but it cannot know your real model/location values.
- Always verify from the extracted archive, not the staging directory.
- Always report `size_kb` and `sha256` from the tool's own output, never computed
  by hand.
- Never commit the produced `.tar.gz`, embedded `.env`, or secrets to a
  repository; hand them over privately.
- Never silently use `--allow-unverified-models`.

## Failure table

| Symptom | Cause | Fix |
|---|---|---|
| `503 PROVIDER_UNAVAILABLE` after 80s+ | model absent in that location, or host env overrode compose | pin a published model/location in `bundle.json`; keep compose literal |
| Voice turns dead-air / wrong event contract | live model/location drifted from the project profile | pin live model/location in `bundle.json`; rebuild; assert `.env` |
| `./launcher.sh: Permission denied` | `.sh` lost exec bit | rebuild with bundlewright |
| Archive fails `SHA256SUMS` | sums generated before final edits | rebuild (ordering enforced) |
| WS `403` in browser | origin not allowlisted, or query missing auth tuple | add origin to `cors_origins`; send the auth tuple the service expects |
| env key missing in compose | key not in `extra_env`, `compose_passthrough`, `required_env`, `compose_interpolated` or carrier `.env` | add it to the right profile section and rebuild |
| `config file not found` / `env file not found` / `required source file not found` | wrong relative path or missing target prerequisite | pass an absolute `--config`; create the env file; check `python_source`/`Dockerfile`/`pyproject.toml`/`uv.lock` |
| `still contains an example placeholder` | copied `bundle.example.json` without filling it | replace every `<...>` value in `bundle.json` |
| `unknown config key` / `credential ... compose_passthrough` | typo or wrong env section | use only documented keys; move credential keys to `compose_interpolated` |
