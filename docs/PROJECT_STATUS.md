# Project status

- **Updated** 2026-12-03
- **Application** 0.1.0-dev
- **Current stage** M0, foundation implemented locally. GitHub publication is in progress.
- **Deployment readiness** Development preview on Windows only. School deployment requires the M6 gate and Product Owner approval.

## Milestones and issues

No milestone has met its complete delivery gate. M0 code and documentation are on
`feature/m0-foundation`. M1–M7 are planned. M1 implementation awaits Product Owner
review.

| Issue | Status | Evidence or blocker |
| --- | --- | --- |
| M0-01 | Partial | Local Git, `main`, `develop` and feature branch exist. Private GitHub visibility and protection remain unverified. |
| M0-02 | Complete locally | PRD, roadmap, architecture, four ADRs, risk register, test plan and operator guide. |
| M0-03 | Complete locally | Polish QML shell, official local ZST logo, local SQLite v1 and STOP lockout, Qt instance lock. |
| M0-04 | Local verification | Locked dependencies, Ruff, QML lint, pytest, PyInstaller bundle and GitHub Actions definition. See test evidence below. |
| M0-05 | Pending GitHub access | Publish branches and PR, create M0–M7 milestones and the 25 issue entries, and verify hosted CI. |
| M1-01 | Ready for review | [First M1 implementation task](tasks/M1-01.md). |

## Repository and publication

- Intended destination `Janjedrzejak/ZAP-Radio`, private.
- GitHub CLI has authenticated the personal account. Repository and access
  verification is in progress.
- `main` and `develop` point to the Git hygiene baseline. Publish the feature
  branch toward `develop` via a PR. No GitHub issues, milestones, branch
  protections, pull requests, push or hosted Actions runs have been verified.
- Initial PR subject is **Bootstrap ZAP Radio foundation**. The PR will point
  from `feature/m0-foundation` to `develop`. It covers M0-02 through M0-04 and
  should include the Windows test evidence and preview limitations below.

## Decisions and known limitations

- [Desktop stack](adr/0001-desktop-stack.md), [safety and time](adr/0002-safety-and-time.md),
  [normalized audio](adr/0003-normalized-audio.md) and [local persistence](adr/0004-local-persistence.md)
  record the adopted decisions. The preview uses a one-folder Windows bundle.
- The HTML prototype and PDF concept were absent. The preview uses the PRD and the
  original PNG from the school's official download page.
- The build has no scheduler, player, normalization engine, wizard, tray,
  autostart, installer or configuration backup. Theme changes apply to the current
  run. The STOP lockout persists and the UI has no re-arm action in M0.
- If STOP cannot be written, the current process remains locked and reports a
  storage error. Cross-restart handling for unconfirmed writes is part of M1-01.
- No known critical M0 regressions were found in the covered checks. Interactive
  accessibility, supported resolution acceptance and physical audio remain
  unverified. [Risk register](RISKS.md)

## Latest automated tests

Windows 10 x64 build 19045, Python 3.12.13, SQLite via Python,
PySide6/Qt 6.10.3, pytest 8.4.2, pytest-qt 4.5.0, Ruff 0.13.3,
PyInstaller 6.19.0 and uv 0.11.26.

- uv offline lock validation, Ruff lint and formatting, and QML lint passed.
- pytest passed eight tests with Qt offscreen. Coverage includes atomic STOP,
  reopening the database, future schema rejection, corruption preservation,
  migration rollback, QML startup, official logo path, Polish date formatting
  and injected storage write failure.
- Source and frozen Windows startup with temporary state each returned 0.
  The QML and logo files in the bundle match the source files.
- No school computer, PA, actual audio output, offline network disconnect or
  clean-machine installer acceptance was exercised.

## Next actions

1. Verify write access with the personal GitHub account, then publish the
   foundation branch and create the milestones, issues and PR.
2. Review [M1-01](tasks/M1-01.md) before beginning M1. Confirm failure and
   recovery rules before adding any audio or re-enable actions.
3. Review the original UX files once supplied. School deployment remains a
   separate approval at the pilot gate.
