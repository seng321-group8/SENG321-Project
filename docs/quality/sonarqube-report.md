# SonarCloud quality report (#174)

The workflow and scanner configuration are ready. The first SonarCloud analysis requires the organization project to be imported and a repository `SONAR_TOKEN` secret. The project key and organization in `sonar-project.properties` must match the values SonarCloud assigns. No SonarCloud results or screenshots are available yet, so metrics are intentionally left unreported.

## First scan

1. Import `seng321-group8/SENG321-Project` into SonarCloud under the appropriate organization. Verify the assigned project key and organization against `sonar-project.properties`.
2. Add a SonarCloud analysis token as the repository secret `SONAR_TOKEN`. Do not put the token in the repository or a screenshot.
3. Run the **SonarCloud analysis** GitHub Actions workflow on a branch covered by its triggers. Confirm the test and scan steps pass and that the quality gate result appears in SonarCloud.
4. Capture the SonarCloud overview and measures pages after the first analysis. Add the screenshots to this report and record the analysis date and commit SHA.
5. After remediation (#175), repeat the analysis and record the final values alongside the initial values.

## Measurements

Analysis date: Pending first scan. Commit SHA: Pending first scan.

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
- First scan SonarCloud dashboard: Pending
- Overview screenshot: Pending
- Measures screenshot: Pending
- Final scan Actions run: Pending
- Final SonarCloud dashboard and screenshots: Pending

## Findings and remaining debt

| Finding | Fix and evidence | Before | After | Remaining reason |
|---|---|---|---|---|
| Pending first analysis | Pending review and remediation in #175 | Pending | Pending | Analysis has not run yet |

Record each resolved finding with its rule, affected file, fix commit or pull request, and before/after measurements. List each unresolved finding with its reason and owner. Do not mark a finding fixed until the follow-up scan confirms it.

The SonarCloud workflow waits for the quality gate and fails when the gate fails. The final before/after values depend on the project setup, the first scan, and fixes from #175.
