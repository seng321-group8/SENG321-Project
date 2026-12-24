# SonarCloud quality report (#174)

The [SonarCloud project](https://sonarcloud.io/project/overview?id=seng321-group8_SENG321-Project) is imported under `seng321-group8` on the Free plan. Its assigned project key matches `sonar-project.properties`, and `SONAR_TOKEN` is configured as a GitHub Actions repository secret. SonarCloud ran an initial automatic scan of `develop` before CI analysis was enabled. Automatic analysis is now off so the GitHub Actions workflow can provide the backend coverage report. The initial automatic scan found 41 open issues and 0.0% duplication, but had no coverage data and did not compute a quality gate; these are preliminary observations, not the CI baseline.

## First scan

1. The **SonarCloud analysis** GitHub Actions workflow passed on [PR #191](https://github.com/seng321-group8/SENG321-Project/pull/191); it generated and imported backend coverage. The PR changed no analyzable source lines, so SonarCloud did not compute coverage on new code.
2. After this workflow is merged, verify the `develop` push analysis and record its project-wide coverage and quality gate result.
3. After remediation (#175), repeat the analysis and record the final values alongside the initial values.

## Measurements

Initial automatic `develop` analysis: 24 December 2026, commit [`efde817`](https://github.com/seng321-group8/SENG321-Project/commit/efde81794e6a988f308130b6dc3dbc5ce49e0e80). CI-based PR analysis: 24 December 2026, commit [`e80b45c`](https://github.com/seng321-group8/SENG321-Project/commit/e80b45c84d6f8781711b5e535a1b63eef947e212).

| Measure | First scan | After remediation | Source |
|---|---|---|---|
| Quality gate | Not computed on initial `develop`; passed on PR #191 (0 new source lines) | Pending | SonarCloud summaries |
| Bugs / reliability issues | 19 open reliability impacts | Pending | SonarCloud summary and measures |
| Vulnerabilities / security issues | 21 open security impacts | Pending | SonarCloud summary and measures |
| Security hotspots and review status | 0 hotspots; 100% reviewed | Pending | SonarCloud measures |
| Code smells / maintainability issues | 2 open maintainability impacts | Pending | SonarCloud summary and measures |
| Coverage | Not available on initial `develop`; PR CI generated 95.48% **backend test coverage** and imported `coverage.xml`, but PR new-code coverage was not computed | Pending | SonarCloud summary and [Actions run](https://github.com/seng321-group8/SENG321-Project/actions/runs/51661102688) |
| Duplicated lines (%) | 0.0% | Pending | SonarCloud measures |
| Technical debt / remediation effort (time) | 32 min maintainability debt; security remediation effort 1 d 6 h; reliability effort 1 h 30 min | Pending | SonarCloud measures |
| Technical debt ratio | 0.0% (rounded by SonarCloud) | Pending | SonarCloud measures |
| Maintainability rating | A (security E, reliability D) | Pending | SonarCloud measures |

The current SonarCloud UI groups findings by software quality rather than the older bug/vulnerability/code-smell labels. A finding can affect more than one quality, so the three issue counts above must not be added together. The GitHub CI coverage gate measures Python backend coverage with `pytest-cov`; SonarCloud project-wide coverage may differ because the analysis also includes the frontend. Record both separately after the `develop` analysis.

The [PR workflow run](https://github.com/seng321-group8/SENG321-Project/actions/runs/51661102688) used Python 3.12 and passed 359 tests with one skipped. `pytest-cov` reported 95.48% backend coverage; the SonarCloud scanner log confirms it parsed `backend/coverage.xml` and reported `QUALITY GATE STATUS: PASSED`. This proves the report was imported, while the project-wide coverage value still needs the `develop` scan.

## Evidence

- First CI scan: [Actions run](https://github.com/seng321-group8/SENG321-Project/actions/runs/51661102688) and [PR quality gate](https://sonarcloud.io/summary/new_code?id=seng321-group8_SENG321-Project&pullRequest=191)
- Initial `develop` dashboard: [summary](https://sonarcloud.io/summary/new_code?id=seng321-group8_SENG321-Project&branch=develop) and [measures](https://sonarcloud.io/component_measures?id=seng321-group8_SENG321-Project)
- PR quality gate screenshot: ![Passed quality gate on PR #191](sonar-pr191-quality-gate.png)
- Initial `develop` summary screenshot: ![Initial develop scan with quality ratings](sonar-initial-develop-summary.png)
- Initial security screenshot: ![Initial security impact count and rating](sonar-initial-security.png)
- Initial technical debt screenshot: ![Initial maintainability debt](sonar-initial-debt.png)
- Final scan Actions run: Pending
- Final SonarCloud dashboard and screenshots: Pending

## Findings and remaining debt

| Finding | Fix and evidence | Before | After | Remaining reason |
|---|---|---|---|---|
| Initial security, reliability, and maintainability findings | Pending triage and remediation by #175 and each module owner | 21 security impacts, 19 reliability impacts, 2 maintainability impacts | Pending | #175 has not begun; do not claim fixes without a follow-up scan |

Record each resolved finding with its rule, affected file, fix commit or pull request, and before/after measurements. List each unresolved finding with its reason and owner. Do not mark a finding fixed until the follow-up scan confirms it.

The SonarCloud workflow waits for the quality gate and fails when the gate fails. The final before/after values depend on the `develop` scan and fixes from #175. The personal analysis token expires on 24 March 2027 and must be rotated before then.
