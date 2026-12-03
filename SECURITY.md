# Security Policy

## Supported versions

Only the latest state of the `main` branch is currently maintained. This is a portfolio project, not a supported commercial service.

## Reporting a vulnerability

Please do not publish credentials, personal data, or exploitable vulnerability details in a public issue. Use GitHub's private vulnerability reporting feature if it is enabled for this repository. Otherwise, contact the repository owner through the contact details on the GitHub profile and include a concise description, impact, reproduction steps, and suggested mitigation.

## Deployment security notes

- Do not commit secrets, customer records, credentials, or sensitive model artifacts.
- Load joblib/pickle model artifacts only from trusted, integrity-checked sources; loading an untrusted artifact can execute arbitrary code.
- Keep `.env` files out of version control; use `.env.example` only for non-secret configuration.
- Set `CORS_ALLOW_ORIGINS` to the exact trusted frontend origins in deployed environments.
- Put the API behind HTTPS and an authenticated gateway before exposing it publicly.
- Add authentication, rate limiting, request-size limits, monitoring, and an operational rollback plan before production use.
- Treat model outputs as unvalidated until the model has passed independent evaluation and business approval.
