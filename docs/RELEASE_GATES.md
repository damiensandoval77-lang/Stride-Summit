# Stride & Summit acceptance register

**Current product scope:** free adult educational preview, with an invite-only cloud pilot. Subscription payments are intentionally postponed. This register replaces estimated completion percentages with explicit evidence requirements.

A gate is complete only when its evidence has been observed and recorded for the relevant release. A prepared procedure, passing mock, selected directory or generated review packet does not constitute the corresponding manual acceptance or approval.

## Historical automated baseline

Corrective release `add24ce1eb6de2c764bb9f5eb6c6b4fa5f4956b3` completed [Verify and deploy run 49130358567](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49130358567) on December 13, 2026. Its browser, security, deploy and live jobs passed. The previous offline/transfer baseline is [run 49129568155](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49129568155).

Later changes require their own passing production record. Log assertion totals are scoped to particular suites; do not add generated-case counts, a physical test or professional approval to an unrelated browser-assertion denominator. Emulated iPhone/Android contexts remain emulation.

## Acceptance gates

| ID | Gate | Prepared work / acceptance evidence | Current disposition |
| --- | --- | --- | --- |
| E01 | Current automated release | Syntax, browser, encrypted backup, offline, program matrix, accessibility, hosted API and database security checks; post-deploy identity and live workflows. Record full commit and run URLs. | Candidate requires its own verified run |
| D01 | Physical iPhone | [P01–P23](BETA_TEST.md), real model/OS/browser, installed and browser modes, VoiceOver, storage/update behavior. | Open — actual device run needed |
| D02 | Physical Android | Same script on Android/Chrome with TalkBack. | Open — actual device run needed |
| D03 | Physical encrypted transfer | Both directions; wrong passphrase, tamper/cancel preservation, exact restore and offline post-restore save. | Open — actual device pair needed |
| A01 | Hosted identity and account lifecycle | [A01–A11](PRIVACY_OPERATIONS.md), approved mail/redirects, two legitimate accounts, delivered verification/recovery, isolation, conflicts, expiry/revocation, snapshot and account deletion. | Open — actual configured provider/account evidence needed |
| S01 | Dedicated app origin | Owner-approved HTTPS origin separate from other applications; auth redirects, static caching, headers and encrypted data migration retested. | Open — deployment/domain choice needed |
| R01 | Exercise professional | All 18 movement rows plus strength/running rules; verified credential, findings, correction retest and scoped signed disposition. | Open — qualified reviewer needed |
| R02 | Registered dietitian | All 24 recipe/snack rows, portions, adequate fueling, exclusions, micronutrient scope, grocery yields and food safety; corrected-version sign-off. | Open — RD/RDN review needed |
| R03 | Climbing instructor | Climbing prescriptions, timers, beginner scope, environments, grades and in-person safety boundary; corrected-version sign-off. | Open — qualified climbing reviewer needed |
| U01 | Consenting adult beta | [Beta protocol](INVITE_BETA.md), actual consent/feedback held privately, task outcomes, resolved issues and owner disposition. | Open — participants have not been recruited |
| L01 | Commercial privacy/legal/content | Operator/contact, jurisdictions, provider/retention/deletion terms, incident ownership, claims/accessibility/content rights and counsel review. | Open — owner inputs and independent legal review needed |
| P01 | Subscription payments | Deliberate future pricing/account/terms decision and server-authoritative billing acceptance. | Postponed — outside this free-preview completion target |

Machine-readable manual status is in [acceptance.json](acceptance.json). Blank data-entry sheets are in [physical-device-results.csv](physical-device-results.csv). Supporting packets are complete as preparation; their empty sign-off fields remain empty until real evidence exists.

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
- Dedicated app hostname/deployment choice and authorization before buying anything or changing a public address.
- Reviewer selection, scope, budget and permission before contacting/hiring anyone.
- Beta participant list and approval of invitation/consent details before outreach.
- Legal operator, monitored contact, target markets, provider/retention choices and independent legal reviewer.

## Evidence rules

Use `not_run`, `blocked`, `failed`, `passed` or `postponed`. Every pass needs a date, reviewer/operator, exact release or applicable source version, concrete result and evidence reference. Keep personal data, credentials, screenshots of tokenized recovery links and individual consent forms out of the public repository. Use private evidence identifiers with sanitized summaries.

A change to a reviewed movement, recipe, algorithm, data flow, account endpoint, origin or public claim reopens the affected gate. Unrelated documentation edits do not necessarily require repeating all physical tests; record a scoped impact assessment rather than claiming blanket revalidation. No remaining open gate can be rounded to 100%.

## Source and authority boundaries

[FTC mobile-health guidance](https://www.ftc.gov/business-guidance/resources/mobile-health-app-developers-ftc-best-practices) and [breach-rule guidance](https://www.ftc.gov/business-guidance/resources/complying-ftcs-health-breach-notification-rule-0) inform the operational draft. They are not an application-specific legal opinion. Clinical efficacy, HIPAA compliance and professional endorsement are not established. Exercise asset integrity checks do not establish image/model rights for advertising; retain RepDB attribution and obtain appropriate license/rights review for intended uses.
