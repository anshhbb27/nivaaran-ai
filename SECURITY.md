# Security and privacy

The public demonstration is designed for **synthetic records only**. Use team names in the officer workflow and keep personal details out of free text. Common email addresses and Indian mobile numbers are masked in feedback, titles and team fields before persistence. Masking is best-effort and does not reliably recognize names, addresses or arbitrary identifiers.

- Writable actions are scoped by a cryptographically random 192-bit workspace identifier in an HttpOnly, SameSite=Strict cookie. The cookie lasts seven days. Browsers receive independent workspaces. The API does not expose user workspace tokens, and seeded history is read-only.
- The write guard requires JSON and a custom header. CORS is closed by default, and wildcard configuration is rejected. Serve public instances over HTTPS and enable `NIVAARAN_SECURE_COOKIE`.
- Pydantic validates lengths, date syntax, enumerations and state. Queries bind values as SQLite parameters. React escapes rendered data and a Content Security Policy restricts assets to the application origin, except inline image data URLs. Frames are denied.
- The API caps request bodies at 16 KiB. A process-local per-client and aggregate token budget constrains request bursts. Workspace interventions are capped at 50. Proxy clients may share a rate budget if their addresses cannot be distinguished. Add proxy-level limits when exposing the service publicly.
- There is no file upload, external model call, script execution or ingestion endpoint. Only the OpenAPI schema is hosted. Public deployment should retain a single process and a correctly permissioned database mount.
- Cookie expiry limits browser access to demo writes. Persisted notes and decisions stay in SQLite until deployment storage is reset or removed. The demo guardrails are scoped to fictional records and do not replace organizational authentication, monitored abuse controls or a retention policy for real records.

Run `pip-audit` and `npm --prefix web audit` when updating dependencies. Report security concerns privately to the repository owner with the affected version and a concise description. Avoid including any personal data or live credentials.
