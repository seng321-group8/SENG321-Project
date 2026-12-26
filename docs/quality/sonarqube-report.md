# SonarCloud quality report (#174, #175)

The [SonarCloud project](https://sonarcloud.io/project/overview?id=seng321-group8_SENG321-Project) is imported under `seng321-group8` on the Free plan. Its project key matches `sonar-project.properties`, and `SONAR_TOKEN` is configured as a GitHub Actions repository secret. Automatic analysis is off; the GitHub Actions workflow supplies `backend/coverage.xml` to the scanner.

## Scan sequence and scope

| Scan | `develop` commit | Result |
|---|---|---|
| Initial automatic analysis, 24 December 2026 | [`efde817`](https://github.com/seng321-group8/SENG321-Project/commit/efde81794e6a988f308130b6dc3dbc5ce49e0e80) | 41 findings, no coverage data or quality gate. This used the earlier automatic analysis setup and is historical context, not the CI baseline. |
| CI baseline after #191, 24 December 2026, 22:16 UTC | [`22d7c37`](https://github.com/seng321-group8/SENG321-Project/commit/22d7c37e3ade1df75ffa0698cd3b59d14cd7aae2) | 20 findings; quality gate passed. Frontend source was included in the coverage denominator but its Playwright E2E tests produced no coverage report. |
| After remediation #175, 25 December 2026, 17:54 UTC | [`ea6ee2a`](https://github.com/seng321-group8/SENG321-Project/commit/ea6ee2a16270b886d6b433a72ebe27638da12e13) | 0 findings; quality gate passed. The frontend is excluded from coverage measurement. |

The automatic scan and the later CI scans used different analysis configurations. In particular, the 21 security impacts in the automatic scan had already fallen to zero at the CI baseline, before #175. The remediation comparison below therefore uses the two **CI `develop` scans**, not the automatic scan.

## Measurements

| Measure | Before remediation: CI baseline after #191 | After remediation: CI scan after #175 | Evidence |
|---|---|---|---|
| Quality gate | Passed | Passed | SonarCloud analysis history; both `develop` Actions runs |
| Total findings | 20 | 0 | SonarCloud `violations` history |
| Bugs | 17 | 0 | SonarCloud `bugs` history |
| Vulnerabilities | 0 | 0 | SonarCloud `vulnerabilities` history |
| Code smells | 3 | 0 | SonarCloud `code_smells` history |
| Security / reliability / maintainability impacts | 0 / 19 / 2 | 0 / 0 / 0 | SonarCloud software quality issue history |
| Security hotspots / reviewed | 0 / 100% | 0 / 100% | SonarCloud measures history |
| SonarCloud overall coverage | 65.7% (frontend included) | 94.8% (frontend excluded) | SonarCloud `coverage` history |
| Lines to cover / uncovered lines | 3,576 / 1,227 | 2,477 / 128 | SonarCloud coverage history |
| Backend `pytest-cov` coverage | 95.49% | 95.49% | Both `develop` Actions runs |
| Duplicated lines | 0.0% | 0.0% | SonarCloud measures history |
| Maintainability debt | 32 min | 0 min | SonarCloud `sqale_index` history |
| Technical debt ratio | 0.0% (rounded) | 0.0% | SonarCloud measures history |
| Security / reliability / maintainability ratings | A / D / A | A / A / A | SonarCloud ratings history |

The legacy bug, vulnerability and code-smell counts classify findings differently from the software quality impacts. One finding can have multiple impacts, so impact counts must not be added together.

`sonar-project.properties` now sets `sonar.coverage.exclusions=frontend/src/**`. The frontend remains in `sonar.sources` and is still analyzed for issues; this property excludes it **only from coverage measurement**. Frontend behavior is tested with Playwright E2E tests, which do not produce a coverage report for SonarCloud. Both CI runs reported the same 95.49% backend `pytest-cov` coverage. Consequently, the SonarCloud increase from 65.7% to 94.8% is primarily a change in the measured scope, **not evidence of a 29.1-point improvement in tests**. The denominator changed from 3,576 to 2,477 lines to cover.

Both `develop` workflow runs passed 360 tests with one skipped and imported `backend/coverage.xml`. The quality gate passed on each run.

## Findings and remaining debt

[PR #192](https://github.com/seng321-group8/SENG321-Project/pull/192) merged the #175 remediation. It addressed the 20 CI baseline findings: 15 JavaScript S9383 findings, plus JavaScript S2871, S7773 and S8786, and Python S1845 and S5863. The follow-up `develop` scan confirms **0 open findings and 0 minutes of SonarCloud maintainability debt**. No SonarCloud issue remains to assign from this scan. Coverage still has 128 uncovered lines within the measured scope; zero SonarCloud findings does not mean every code path is tested.

## Evidence

- CI baseline: [develop Actions run](https://github.com/seng321-group8/SENG321-Project/actions/runs/51676405667) and [SonarCloud historical measures](https://sonarcloud.io/api/measures/search_history?component=seng321-group8_SENG321-Project&metrics=coverage,bugs,vulnerabilities,code_smells,sqale_index,duplicated_lines_density,security_hotspots,alert_status&ps=100).
- After remediation: [develop Actions run](https://github.com/seng321-group8/SENG321-Project/actions/runs/51824872230), [SonarCloud develop summary](https://sonarcloud.io/summary/new_code?id=seng321-group8_SENG321-Project&branch=develop), [measures](https://sonarcloud.io/component_measures?id=seng321-group8_SENG321-Project), and [PR #192](https://github.com/seng321-group8/SENG321-Project/pull/192).
- [Historical total finding and coverage denominator values](https://sonarcloud.io/api/measures/search_history?component=seng321-group8_SENG321-Project&metrics=violations,lines_to_cover,uncovered_lines,duplicated_lines_density&ps=100) and [historical quality impact and ratings values](https://sonarcloud.io/api/measures/search_history?component=seng321-group8_SENG321-Project&metrics=security_rating,reliability_rating,sqale_rating,software_quality_security_issues,software_quality_reliability_issues,software_quality_maintainability_issues&ps=100).
- Final `develop` summary screenshot: ![After-remediation SonarCloud quality gate, findings, and overall coverage](sonar-after-remediation-summary.png)
- Initial automatic analysis screenshots: ![Initial quality ratings](sonar-initial-develop-summary.png) ![Initial security impacts](sonar-initial-security.png) ![Initial maintainability debt](sonar-initial-debt.png)
- Original [PR #191 quality gate run](https://github.com/seng321-group8/SENG321-Project/actions/runs/51661102688) and ![PR #191 quality gate screenshot](sonar-pr191-quality-gate.png).

The personal analysis token expires on 24 March 2027 and must be rotated before then.
