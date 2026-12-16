# Security

## Supported versions

| Version | Supported |
|---|---|
| 1.x | yes |

## Reporting a vulnerability

Do not open a public issue for a vulnerability. Use GitHub's private
vulnerability reporting on this repository (Security → Report a vulnerability),
or contact the maintainer directly. Include the version, the command, and a
minimal reproduction. You will get an acknowledgement, then an assessment and a
fix or mitigation.

## What this tool touches

`bundlewright` reads a repository and writes a bundle directory and archive. It
does not contact the network, and it does not execute the packaged service.

## Credentials — read this before sharing a bundle

A bundle can embed a credential file on request (`--embed-secrets`) and always
copies the configured carrier env file (default `.env`) into the bundle `.env`.
That is intentional for sealed internal handoffs, and it means:

- **Never commit a produced `.tar.gz`, `.env`, `secrets/` or embedded secrets to
  a repository.** The `.gitignore` here ignores all of them (keeping
  `.env.example` visible).
- Transfer bundles over a private channel and send the SHA-256 printed by the
  tool alongside.
- Verify before deploying: extract the archive and run
  `sha256sum -c SHA256SUMS` (on macOS: `shasum -a 256 -c SHA256SUMS`); 0 failed
  lines.
- Treat every bundle as sensitive: the bundled `.env` may contain credentials
  and `SHA256SUMS` hashes every shipped file. `compose_interpolated` and
  `required_env` keys are resolved at `docker compose up` time, not inlined.
- If a bundle leaks, rotate every credential present in the bundled `.env` and
  any embedded `secrets/` file.

## What the tool refuses to do

- Emit a recorded-invalid model/location pair (unless explicitly overridden with
  `--allow-unverified-models`).
- Ship unfilled `<...>` example placeholders, unknown profile keys, secret-shaped
  keys in `compose_passthrough`/`extra_env`, or paths escaping the target repo.
- Silently drop executable bits on launchers or generate a random bundled
  Postgres password (reproducibility: `POSTGRES_PASSWORD` is required in the
  carrier env file when Postgres is enabled).
