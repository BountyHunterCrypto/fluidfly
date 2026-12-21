# Security policy

## Reporting a vulnerability

Please report suspected vulnerabilities privately to the maintainers before public disclosure. Use GitHub's private vulnerability reporting for this repository (Security → Report a vulnerability) once enabled, or open a minimal issue asking for a private channel without including exploit details.

Include:

- affected version or commit;
- reproduction steps;
- impact;
- any suggested fix.

We will acknowledge receipt, investigate, and coordinate disclosure. This is a placeholder policy for the Phase 1 repository; a monitored security email will replace it when the project has a maintainer team.

## Scope

FLUIDFLY has no telemetry, no required keys, and no network calls in `core/`. The data scripts fetch only URLs listed in `data/manifest.yaml`. Secrets (service-account JSON, tokens) must never be committed; `.gitignore` excludes common key files, but contributors are responsible for checking staged changes.
