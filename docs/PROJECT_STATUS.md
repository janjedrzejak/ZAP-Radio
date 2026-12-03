# Project status

- **Updated** 2026-12-03
- **Application** 0.1.0-dev
- **Current stage** M0 implementation and verification complete. Foundation PR is open for Product Owner review.
- **Deployment readiness** Development preview on Windows only. School deployment requires the M6 gate and Product Owner approval.

## Milestones and issues

M0 delivery evidence is available on `feature/m0-foundation`. The M0 milestone
and its issues remain open for review. M1–M7 are planned. M1 implementation
awaits Product Owner review.

| Issue | Status | Evidence or blocker |
| --- | --- | --- |
| [M0-01](https://github.com/janjedrzejak/ZAP-Radio/issues/1) | Delivered with plan limitation | Private GitHub repository verified. `main`, `develop` and the feature branch are published. See protection below. |
| [M0-02](https://github.com/janjedrzejak/ZAP-Radio/issues/2) | Delivered | PRD, roadmap, architecture, four ADRs, risk register, test plan and operator guide. |
| [M0-03](https://github.com/janjedrzejak/ZAP-Radio/issues/3) | Delivered | Polish QML shell, official local ZST logo, SQLite v1 and STOP lockout, Qt instance lock. |
| [M0-04](https://github.com/janjedrzejak/ZAP-Radio/issues/4) | Verified | Locked dependencies, Ruff, QML lint, pytest, frozen startup and successful hosted Windows CI. |
| [M0-05](https://github.com/janjedrzejak/ZAP-Radio/issues/5) | Delivered | Three branches, PR, eight milestones and all 25 implementation issues are verified on GitHub. |
| [M1-01](https://github.com/janjedrzejak/ZAP-Radio/issues/6) | Ready for review | [First M1 implementation task](tasks/M1-01.md). |

## Repository and publication

- Private repository with verified personal-account administrator access.
  [Janjedrzejak/ZAP-Radio](https://github.com/janjedrzejak/ZAP-Radio)
- `main` and `develop` point to the Git hygiene baseline. The foundation has
  been published on `feature/m0-foundation` and submitted to `develop` for review.
  [PR #16](https://github.com/janjedrzejak/ZAP-Radio/pull/16) ·
  [M0 milestone](https://github.com/janjedrzejak/ZAP-Radio/milestone/1)
- GitHub rejected protection for both `main` and `develop` with HTTP 403 and
  reported that the current plan does not support protection for this private
  repository. Both branches report `protected: false`. Repository visibility
  remains private. [GitHub branch protection eligibility](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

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
- pytest passed ten tests with Qt offscreen. Coverage includes atomic STOP,
  reopening the database, future schema rejection, corruption preservation,
  migration rollback, QML startup, official logo path, Polish date formatting
  and injected storage write failure. Additional tests exercise the source
  entry point and reject a second instance before it opens the database.
- Interactive testing exposed a startup error in the Qt lock call. Normal and
  smoke startup now share instance initialization and use an explicit immediate
  lock attempt.
- Source and frozen Windows startup with temporary state each returned 0.
  The QML and logo files in the bundle match the source files.
- The first hosted `windows-2022` run for foundation commit `9951159` passed
  dependency install, lint, pytest, bundling and frozen startup. See the PR
  checks for the current review head. [GitHub Actions evidence](https://github.com/janjedrzejak/ZAP-Radio/actions/runs/47210466280)
- No school computer, PA, actual audio output, offline network disconnect or
  clean-machine installer acceptance was exercised.

## Next actions

1. Review the foundation PR and its CI checks.
2. Review [M1-01](tasks/M1-01.md) before beginning M1. Confirm failure and
   recovery rules before adding any audio or re-enable actions.
3. Review the original UX files once supplied. School deployment remains a
   separate approval at the pilot gate.
