# ZAP Radio repository instructions

At session start read this file, `docs/PROJECT_STATUS.md`, `docs/BACKLOG.md` and the
selected issue. Read the relevant PRD sections and ADRs before changing behavior.

- Communicate with the Product Owner in Polish. Write source identifiers, commits
  and technical documentation in English. Use Polish in the interface and operator guide.
- Work from the highest-priority unblocked issue in the approved milestone.
  Wait for Product Owner review after M0 before implementing M1.
- Use only the personal GitHub account for `Janjedrzejak/ZAP-Radio`.
  Preserve existing repository history and work. Keep production releases on `main`
  and integration on `develop`. Use `feature/*`, `bugfix/*` and `release/*` as appropriate.
- Use pull requests for significant changes. Obtain explicit authorization before
  destructive Git operations or deployment to school equipment.
- Default to silence on ambiguous time, invalid settings, persistence failure,
  missing device and unavailable or unvalidated normalized audio. STOP always wins.
- Keep scheduling and normalization rules independent of Qt. Inject the clock,
  persistence, audio backend and process runner at the application boundary.
- Keep source media read-only. Exclude audio, cache, database, personal data,
  logs, credentials and generated installer artifacts from Git.
- Run Ruff and relevant automated tests. Record actual results, distinguish mocks
  from hardware evidence, and update status, backlog and changelog in the issue branch.
- An issue requires acceptance, relevant tests and lint, error handling, updated
  docs, a commit, and recorded limitations. Record publishing and PR links when available.
