# Historical deployment setup note — superseded

This file is retained only to avoid breaking old links. Its original deployment checklist is obsolete and must not be used as evidence that the application is deployed or that a predictive model exists.

## Verified current state

- Dockerfiles, Docker Compose configuration and a Render Blueprint are present.
- No Render hosting account or live deployment has been connected/verified by this repository workflow.
- No validated model artifact is committed or approved.
- The API can start and report liveness through `/health`.
- The API deliberately returns HTTP 503 from `/ready` and `/predict` when no validated model is available.
- No `deploy.bat` or `deploy.ps1` scripts are present in the current repository tree. Use the documented Docker or Render steps instead.

## Use these maintained documents

- [Root README](../README.md) — project scope, measured model limitations and setup.
- [Deployment guide](DEPLOYMENT.md) — honest demo-scaffold deployment instructions and prediction gate.
- [Deployment readiness report](DEPLOYMENT_REPORT.md) — current model and deployment decision.
- [Operational data export request](../DATA_EXPORT_REQUEST.md) — genuine data needed before the main model can progress.

Do not describe this project as production-ready or live-deployed until an actual deployment is verified and a validated model is integrated, independently evaluated and approved.
