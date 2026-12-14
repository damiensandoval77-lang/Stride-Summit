# Stride & Summit acceptance register

**Current product scope:** free adult educational preview, with a cloud pilot intended to be invite-only. The client registration control is hidden; the server-side signup restriction is still an explicit prerequisite below. Subscription payments are intentionally postponed. This register replaces estimated completion percentages with explicit evidence requirements.

A gate is complete only when its evidence has been observed and recorded for the relevant release. A prepared procedure, passing mock, selected directory or generated review packet does not constitute the corresponding manual acceptance or approval.

## Current automated evidence

Read the published [release manifest](https://damiensandoval77-lang.github.io/Stride-Summit/release.json), take its full `commit`, and inspect the matching [Actions run](https://github.com/damiensandoval77-lang/Stride-Summit/actions). Compare that commit with the run's head SHA and the expected/verified commit in evidence. `production-acceptance-evidence` (deployment) or `production-health-evidence` (scheduled health) should contain `release-identity.json`, `live-browser.json`, `audit-regressions.json`, `storage-stress.json`, `volume-stress.json` and `offline-backup-production.json`. Verify digests, live UI, targeted audit regressions and offline outcomes separately. A missing report remains missing evidence; inspect step logs and disclose their scope instead of silently counting it as a pass.

This register deliberately resolves current automated status from the published release and matching evidence. It does not retain a stale `candidate_commit: null` or permanent `not_run` status as later releases ship. Manual statuses remain pending until their actual evidence is recorded.

## Historical automated baseline

Corrective release `add24ce1eb6de2c764bb9f5eb6c6b4fa5f4956b3` completed [Verify and deploy run 49130358567](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49130358567) on December 13, 2026. Its browser, security, deploy and live jobs passed. The previous offline/transfer baseline is [run 49129568155](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49129568155).

Release `1ff871fe93e7f1ac3feafbf4e61560ed0a736868` completed [run 49150658945](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49150658945) successfully. Its recorded results include **41 deployment-file digests, 96 live UI assertions, 16 offline/transfer assertions and 9 browser-process restart assertions**. These are separate scoped counts, not one overall readiness score. The smoke-test JSON report writer had a defect; the browser assertions are evidenced by the step logs, and a valid report must not be assumed from workflow success. Existing-user service-worker/cache-upgrade acceptance remains for the subsequent candidate that implements and tests that path.

Later changes require their own passing production record. Log assertion totals are scoped to particular suites; do not add generated-case counts, a physical test or professional approval to an unrelated browser-assertion denominator. Emulated iPhone/Android contexts remain emulation.

## Acceptance gates

| ID | Gate | Prepared work / acceptance evidence | Current disposition |
| --- | --- | --- | --- |
| E01 | Current automated release | Syntax, browser, encrypted backup, offline, program matrix, accessibility, hosted API and database security checks; post-deploy identity and live workflows. Record full commit and run URLs. | Resolve from published `release.json` and the matching Actions evidence |
| D01 | Physical iPhone | [P01–P23](BETA_TEST.md), real model/OS/browser, installed and browser modes, VoiceOver, storage/update behavior. | Open — actual device run needed |
| D02 | Physical Android | Same script on Android/Chrome with TalkBack. | Open — actual device run needed |
| D03 | Physical encrypted transfer | Both directions; wrong passphrase, tamper/cancel preservation, exact restore and offline post-restore save. | Open — actual device pair needed |
| A01 | Hosted identity and account lifecycle | [A01–A11](PRIVACY_OPERATIONS.md), actual server-side signup policy, approved mail/redirects, two legitimate accounts, delivered verification/recovery, isolation, conflicts, expiry/revocation, snapshot and account deletion. | Open — actual configured provider/account evidence needed |
| S01 | Dedicated app origin | Public distinct HTTPS host; exact file identity, headers and browser offline readiness observed. Dedicated live workflow verifies broader behavior and encrypted migration. | Partially verified — hosted-account redirect/lifecycle evidence remains blocked |
| S02 | High-traffic hosted capacity | Fixed-budget public-host baseline and guarded load harness; genuine authenticated workload and provider headroom require staging accounts and demand targets. | Open — a bounded anonymous baseline cannot close this gate |
| R01 | Exercise professional | All 18 movement rows plus strength/running rules; verified credential, findings, correction retest and scoped signed disposition. | Open — qualified reviewer needed |
| R02 | Registered dietitian | All 56 recipe/snack rows (44 meals and 12 snacks), portions, adequate fueling, exclusions, micronutrient scope, grocery yields and food safety; corrected-version sign-off. | Open — RD/RDN review needed |
| R03 | Climbing instructor | Climbing prescriptions, timers, beginner scope, environments, grades and in-person safety boundary; corrected-version sign-off. | Open — qualified climbing reviewer needed |
| U01 | Consenting adult beta | [Beta protocol](INVITE_BETA.md), actual consent/feedback held privately, task outcomes, resolved issues and owner disposition. | Open — participants have not been recruited |
| L01 | Commercial privacy/legal/content | Operator/contact, jurisdictions, provider/retention/deletion terms, incident ownership, claims/accessibility/content rights and counsel review. | Open — owner inputs and independent legal review needed |
| P01 | Subscription payments | Deliberate future pricing/account/terms decision and server-authoritative billing acceptance. | Postponed — outside this free-preview completion target |

Machine-readable manual status is in [acceptance.json](acceptance.json). Blank data-entry sheets are in [physical-device-results.csv](physical-device-results.csv). Supporting packets are complete as preparation; their empty sign-off fields remain empty until real evidence exists.

### Dedicated public hosting

The separate [Stride & Summit application address](https://stride-summit-verified.modernferret3.chatgpt.site/) is now public under the owner's requested shareable-preview scope. [The deployment record](dedicated-release.json) identifies the exact application commit, Site source, saved version and successful deployment.

The initial static publication failed the live byte-identity check because the host injected a script into HTML. Static `_headers` did not correct the delivered response. Those failures are retained under `audit-evidence/2026-12-14/`. The corrected standalone Worker returns the verified application bytes with explicit `no-transform`, revalidation, content-type and content-safety headers. All 48 live file digests passed, and a fresh cloud browser showed running version `40d856b4` with its offline files saved and verified.

The dedicated-origin workflow repeats live browser checks, offline backup/restoration and bidirectional migration between the original and new origins. It runs on publication-record changes and every six hours. Its artifacts, not this narrative, establish the broader pass/failure outcome. A cached or stale deployment cannot pass the exact source comparison. These browser contexts are emulated devices.

Existing records remain on the original origin. The migration test uses synthetic records, compares exact restoration, resumes training offline and checks that the original remains unchanged. Real users should retain their original backup/state until comparison succeeds. The old public app and earlier prototype remain available.

S01 remains blocked on the approved hosted-account redirect and actual account behavior requirements. A distinct app hostname has been provided without purchasing a domain; a separately owned branded domain would need a selected available name and an agreed registration cost.

## Hosted signup prerequisite observed during this audit

The hosted `/auth/v1/settings` response reported `disable_signup:false` and `mailer_autoconfirm:false`. The app's `publicSignup:false` is a client UI gate; it does **not** disable direct signup at the Auth service. The earlier zero-user count was only a point-in-time observation and does not prove an invite-only policy. Email autoconfirm is disabled, but real verification/recovery delivery remains untested.

Before calling the pilot invite-only, obtain authenticated Supabase dashboard access, configure and verify the actual server signup policy, preserve confirmation, and complete approved SMTP/redirect and real-account checks. A fresh December 14 dashboard attempt reached the OpenAI sign-in page; dashboard access still requires the owner's **Continue with ChatGPT** sign-in. No dashboard configuration change or delivered-email acceptance is claimed while access is unavailable.

## Order of operations

1. Verify and deploy the exact engineering candidate; inspect live results and release identity.
2. Execute physical-device scripts using synthetic data; fix and retest failures.
3. Complete origin, mail/redirect and account-lifecycle prerequisites with owner-controlled legitimate inboxes. Never weaken signup/email controls to simulate success.
4. Obtain version-specific independent exercise, nutrition and climbing review; implement and return corrections for retest.
5. Complete the operator/contact/privacy/retention terms before collecting participant feedback or personal data. Run an approved consenting beta and resolve material issues.
6. Publish the final scoped readiness record. Consider paid launch only after a separate deliberate billing decision.

Some work can proceed concurrently, such as reviewer scheduling and synthetic device checks. Personal-data collection, advertising claims and paid launch require their own readiness evidence; a successful code deployment is not approval for those actions.

## Owner inputs that cannot be inferred

- Actual iPhone/Android availability and observed test results, or authorization for a selected real-device testing service with any cost agreed first.
- Two legitimate controlled test inboxes, approved mail sender/provider and account-setting access; authorization before sending invitations or recovery messages.
- The user has authorized the dedicated public application address. A separately purchased domain still needs the selected name and registration budget.
- Reviewer selection, scope, budget and permission before contacting/hiring anyone.
- Beta participant list and approval of invitation/consent details before outreach.
- Legal operator, monitored contact, target markets, provider/retention choices and independent legal reviewer.

## Evidence rules

Use `not_run`, `blocked`, `failed`, `passed` or `postponed`. Every pass needs a date, reviewer/operator, exact release or applicable source version, concrete result and evidence reference. Keep personal data, credentials, screenshots of tokenized recovery links and individual consent forms out of the public repository. Use private evidence identifiers with sanitized summaries.

A change to a reviewed movement, recipe, algorithm, data flow, account endpoint, origin or public claim reopens the affected gate. Unrelated documentation edits do not necessarily require repeating all physical tests; record a scoped impact assessment rather than claiming blanket revalidation. No remaining open gate can be rounded to 100%.

## Source and authority boundaries

[FTC mobile-health guidance](https://www.ftc.gov/business-guidance/resources/mobile-health-app-developers-ftc-best-practices) and [breach-rule guidance](https://www.ftc.gov/business-guidance/resources/complying-ftcs-health-breach-notification-rule-0) inform the operational draft. They are not an application-specific legal opinion. Clinical efficacy, HIPAA compliance and professional endorsement are not established. Exercise asset integrity checks do not establish image/model rights for advertising; retain RepDB attribution and obtain appropriate license/rights review for intended uses.
