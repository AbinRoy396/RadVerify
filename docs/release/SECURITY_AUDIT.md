# Security audit

The application binds to loopback in the supported startup scripts. The API refuses missing or invalid keys on protected routes. Upload routes enforce authentication and media type before form parsing, with a transport limit even for streamed requests. The existing image signature, DICOM frame count and dimensions checks remain in place. Cross-origin access is restricted to explicitly configured loopback origins. The RAVEN frontend is same-origin and keeps the key in tab memory. Request logs use server-generated identifiers and route templates. Retention and Gemini remain off by default.

The source and reachable development history were searched for provider keys, tokens and private keys without printing any values. The previous public demo default appears in older commits and is retired. Use a newly generated local key. Working archives, logs, SQLite, credentials, model binaries, datasets and raw predictions stay outside the publishing allowlist. Existing unrelated public refs already contain legacy artifacts. A candidate push cannot remove artifacts from those refs.

See [dependency findings](DEPENDENCY_SECURITY_REPORT.md) and [license audit](LICENSE_AND_PROVENANCE_AUDIT.md).
