# SonarCloud quality report (#174)

The [SonarCloud project](https://sonarcloud.io/project/overview?id=seng321-group8_SENG321-Project) is imported under `seng321-group8` on the Free plan. Its assigned project key matches `sonar-project.properties`, and `SONAR_TOKEN` is configured as a GitHub Actions repository secret. SonarCloud ran an initial automatic scan of `develop` before CI analysis was enabled. Automatic analysis is now off so the GitHub Actions workflow can provide the backend coverage report. The initial automatic scan found 41 open issues and 0.0% duplication, but had no coverage data and did not compute a quality gate; these are preliminary observations, not the CI baseline.

## First scan

1. Run the **SonarCloud analysis** GitHub Actions workflow on the #174 pull request. Confirm the test and scan steps pass and that the quality gate result appears in SonarCloud.
2. Capture the SonarCloud overview and measures pages after CI analysis. Add the screenshots to this report and record the analysis date and commit SHA.
3. After remediation (#175), repeat the analysis and record the final values alongside the initial values.

## Measurements

CI analysis date: Pending first workflow run. Commit SHA: Pending first workflow run.

| Measure | First scan | After remediation | Source |
|---|---|---|---|
| Quality gate | Pending | Pending | SonarCloud project overview |
| Bugs | Pending | Pending | SonarCloud measures |
| Vulnerabilities | Pending | Pending | SonarCloud measures |
| Security hotspots and review status | Pending | Pending | SonarCloud security hotspots |
| Code smells | Pending | Pending | SonarCloud measures |
| Coverage | Pending | Pending | SonarCloud measures |
| Duplicated lines (%) | Pending | Pending | SonarCloud measures |
| Technical debt / remediation effort (time) | Pending | Pending | SonarCloud measures |
| Technical debt ratio | Pending | Pending | SonarCloud measures |
| Maintainability rating | Pending | Pending | SonarCloud measures |

The GitHub CI coverage gate measures Python backend coverage with `pytest-cov`; SonarCloud coverage may differ because the analysis also includes the frontend. Record both separately.

Local preparation check on Windows (Python 3.14): `pytest -q --cov=career_advising --cov-report=xml:coverage.xml --cov-fail-under=50` passed with 321 tests, one skipped, and 95.23% backend coverage. This verifies the coverage export command and is not a SonarCloud measurement. The GitHub workflow uses Python 3.12 and needs its own run after the project and secret are configured.

## Evidence

- First scan Actions run: Pending
- First scan SonarCloud dashboard: [project overview](https://sonarcloud.io/project/overview?id=seng321-group8_SENG321-Project)
- Overview screenshot: Pending
- Measures screenshot: Pending
- Final scan Actions run: Pending
- Final SonarCloud dashboard and screenshots: Pending

## Findings and remaining debt

| Finding | Fix and evidence | Before | After | Remaining reason |
|---|---|---|---|---|
| Pending CI baseline | Pending review and remediation in #175 | Pending | Pending | CI analysis and coverage import have not run yet |

Record each resolved finding with its rule, affected file, fix commit or pull request, and before/after measurements. List each unresolved finding with its reason and owner. Do not mark a finding fixed until the follow-up scan confirms it.

The SonarCloud workflow waits for the quality gate and fails when the gate fails. The final before/after values depend on the CI scan and fixes from #175. The personal analysis token expires on 24 March 2027 and must be rotated before then.
