# Changelog

## Unreleased

- Per-project `bundle.json` profile support (`--config`): deep-merged over
  defaults, schema/type/placeholder validated, with configurable
  `service_name`, `compose_interpolated`, `required_env`, `compose_passthrough`,
  `extra_env` and `include_postgres`.
- Genericized tool/skill defaults: removed project-specific service name,
  database name/user, endpoint list, feature defaults and model matrix; models
  and locations must now be pinned in the profile (or CLI flags).
- Postgres bundling (`--with-postgres` / `--no-postgres`): bundled db service,
  migrations copy, `DATABASE_URL`, reproducible password requirement, launcher
  targets on POSIX + Windows.
- Env validation: unknown profile keys, unfilled `<placeholders>`, secret-shaped
  passthrough/extra_env keys, pinned-key collisions and path escapes fail fast.
- Deterministic builds: removed random `POSTGRES_PASSWORD` generation; require
  it in the carrier env file when Postgres is enabled.
- Path/bundle-name containment and generated-script safety validation.
- `--no-observability` alias, `--dry-run` without version/image-tag, broader
  error handling for malformed profiles.
- Skill v2.0.0 rewritten as a generic Skill + project-profile playbook with
  `skills/bundlewright/bundle.example.json`; fixed verification greps and
  model/location guidance.
- CI: self-test on Python 3.9 / 3.12 / 3.13, pytest, sdist + wheel build.
- `SECURITY.md`, `CONTRIBUTING.md`, `.editorconfig`.
- Packaging metadata: project URLs, `dev` extra.

## 1.0.0 — 2026-11-14

First standalone release, extracted from the Decrypt Talent internal packager.

- Bundle layout: `application/`, `observability/`, `secrets/`, env, compose,
  launchers, manifest, `SHA256SUMS`, `.tar.gz`.
- Literal model/location values in compose; only secrets interpolated.
- Checksums generated last; archive hash and size printed in KB.
- Executable bits set explicitly for `.sh`/`.cmd`.
- `launcher.sh` and `launcher.cmd` with `up|start`, `down|stop`, `restart`.
- Known-invalid model/location pairs rejected; `--allow-unverified-models` escape hatch.
- `--self-test` (21 checks), `--dry-run`, `--json`.
