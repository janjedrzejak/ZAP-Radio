# Contributing

Create feature and bugfix branches from `develop`. Start `release/*` from
`develop` when the roadmap gate is met. Use a pull request toward `main` for a
release candidate and reconcile release fixes back into `develop`. Keep `main`
stable and tag only an accepted release. Initialize a new repository with a small
governance baseline on `main`, then branch `develop` before any application code.

Use `feature/<issue>-<short-name>` and `bugfix/<issue>-<short-name>`. Keep English
commit messages short and imperative. Every PR should link its issue, state the
operator impact, document safety and migration changes, and attach test evidence.

Where the GitHub plan and account allow, require PR review and the
`Windows lint, tests and build` check on `main` and `develop`. Keep force pushes
and branch deletion disabled. Verify the resulting settings in GitHub and record
them in project status. Private repository protection depends on the plan and
administrator access. [GitHub branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

Follow the [development guide](docs/DEVELOPMENT.md) for a clean checkout,
local checks and builds. Use synthetic fixtures generated in temporary
test directories. Never submit production data in issue reports.
Contribute code and documentation you can share under the [MIT License](LICENSE).
Preserve the attribution and license of any third-party material.
