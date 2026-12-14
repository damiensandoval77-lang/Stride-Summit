# Launch execution packet — December 14, 2026

**Prepared for real people to execute. No phone test, reviewer engagement, beta participation or legal approval is recorded by this packet.** The existing [acceptance register](acceptance.json) remains authoritative. Its gates close only with actual, release-specific evidence.

This packet turns the remaining human work into bounded assignments, supplies current contact routes, and adds a reproducible reviewer handoff. The application baseline used while preparing it was `40d856b4fbfde6e815c98e16b4845e51cb57de39`. If the deployed application changes, select the new tested commit and regenerate the handoff; never carry an approval forward silently.

## What is ready to hand over

| Assignment | Prepared material | Evidence still required |
| --- | --- | --- |
| iPhone and Android | [Full device script](BETA_TEST.md), [current-feature supplement](PHYSICAL_PHONE_ACCEPTANCE.md), 66 execution rows | Actual device model/OS/browser, Home Screen installation, offline recovery, both exact backup transfers, overnight retention, accessibility and a real version update |
| Hosted identity | [Account acceptance execution record](HOSTED_ACCOUNT_ACCEPTANCE_2026-12-14.md), existing real-account test harness | Authenticated settings, approved mail sender and redirects, two controlled inboxes, delivered invite/recovery messages, two-account isolation and deletion results |
| Exercise and running | T01–T06 plus all 18 movement rows in [the review packet](COACH_DIETITIAN_REVIEW.md) | Qualified reviewer, item-level findings, corrections, corrected-version disposition |
| Climbing | C01–C03 and the actual prescriptions/timed drills | Qualified reviewer whose verified scope covers the terrain and guidance being reviewed |
| Nutrition | N01–N08 plus 44 meals and 12 snacks | RD/RDN credential verification, all recipe/rule dispositions, adequate-fueling review and correction sign-off |
| Adult usability beta | [Beta protocol and participant-information draft](INVITE_BETA.md), empty structured session form | Actual invited adults, consent, observed task outcomes, material-defect resolution and final owner decision |
| Commercial privacy/legal | [Data map and operations draft](PRIVACY_OPERATIONS.md), source and image-license manifest | Confirmed business facts, qualified counsel's written review, approved public documents and any required implementation changes |

The new handoff builder is [scripts/build_review_packet.py](../scripts/build_review_packet.py). It reads a named Git commit rather than a changing working copy and creates:

- Human-readable catalogs for all 56 recipe/snack records and all 18 movement instructions.
- A 91-row professional disposition sheet: 6 programming, 3 climbing, 8 nutrition-rule, 18 movement and 56 recipe rows. Every disposition starts pending.
- A fresh 66-row physical execution sheet and an empty beta-session CSV.
- The exact committed source and relevant existing review documents, with a SHA-256 manifest.
- Optional program/meal matrix reports and their synthetic examples, accepted only when their embedded commit matches the selected source commit.

The handoff is not an offline copy of the application. Reviewers inspect movement photography and live behavior in the matching application; external image datasets are not redistributed in the ZIP. No account credentials, user records, signed reviews or consent forms are gathered.

Example from the repository root, after retrieving the selected release and its evidence:

```bash
python scripts/build_review_packet.py \
  --commit 40d856b4fbfde6e815c98e16b4845e51cb57de39 \
  --site-url https://stride-summit-verified.modernferret3.chatgpt.site/ \
  --output /tmp/stride-summit-review-40d856b4.zip
```

Add `--evidence-dir /absolute/path/to/audit-results` to include `program-matrix.json` and `meal-matrix.json` from that commit. An existing output is preserved; choose a new filename for another packet. Before actual testing, verify the deployed manifest **and** the running build on the selected origin. The builder records an address but does not certify what that address currently serves.

## Physical-device execution: viable paths and limitations

### Most complete path: two controlled phones

Use an actual iPhone/Safari and Android/Chrome, including each installed Home Screen app. The existing script covers 28 cases per family and five transfer checks in each direction: 66 result rows. Use invented records and a synthetic image. Keep both devices through the overnight case and an actual A-to-B release update. Screen-reader testing, the OS file picker, real app dismissal and installed-app launch remain actual observations; a desktop browser setting does not establish them.

A tester with both phones can execute this without buying a device-cloud subscription. It still requires the tester's time and private evidence return. No actual tester, loaned device or physical-phone controller is currently assigned by this packet.

### Remote hardware: BrowserStack Live is a candidate, with prerequisites

BrowserStack's current documentation describes [Home Screen PWA installation on real iPhone and Android devices](https://www.browserstack.com/support/faq/live/features-live/how-can-i-progressive-web-app-pwa-specific-scenarios-on-devices-in-live) and [true offline mode on real iPhones running iOS 15 or later](https://www.browserstack.com/docs/live/network/network-simulation/offline-mode/offline-mode-ios). These capabilities make a controlled remote session useful for installation and offline checks.

Its [file upload](https://www.browserstack.com/docs/live/media/file-injection) and [file download](https://www.browserstack.com/docs/live/media/download-files) tools require Team Pro or Enterprise Pro. The documented upload formats omit `.json`, which is Stride & Summit's native backup extension. Uploads are limited to 15 MB; combined downloads to 50 MB. The iOS upload location is under `Chrome/Injected Files`, including when Safari is used. These facts do not prove the installed PWA can complete our exact native file workflow. Confirm that workflow before selecting or paying for a plan; renaming a file or testing a different browser must be recorded as a different case, not hidden inside a pass.

The [documented idle-session choices](https://www.browserstack.com/docs/live/set-idle-timeout) reach 25 minutes for Team Pro and 45 minutes for Enterprise. An unattended overnight case is therefore not established by an ordinary Live session. Do not send artificial activity to defeat the idle limit. Ask the provider about an appropriate persistent-device arrangement or execute that case on controlled phones. The [free-trial description](https://www.browserstack.com/support/faq/plans-pricing/plans/what-do-i-get-with-a-free-trial) lists short usage/device limits; it is not a confirmed free route through this entire acceptance suite.

Before engaging a remote provider, request written answers to these specific questions:

1. Can we run a normal Safari-installed PWA on an actual iPhone, launch it from the Home Screen, dismiss it through the OS and relaunch without clearing its data?
2. Can its real Files picker export and import the unchanged `stride-summit-encrypted.json`, including a transfer to an independent real Android device and back?
3. Can the same installed state survive overnight and a real release update, with no provider reset between cases?
4. Can we control offline connectivity, system text, orientation, keyboard and VoiceOver/TalkBack, and retain video with exact device/OS identifiers?
5. What exact plan, total fee, data-retention period and cleanup procedure cover these requirements?

### Sauce Labs is not a confirmed substitute for the transfer requirement

Sauce Labs documents physical devices and offline testing, but its current [mobile FAQ](https://docs.saucelabs.com/mobile-apps/mobile-faq/index.html) says direct file upload/download through virtual USB is limited to private Android devices and is unavailable for iOS. Its [device-cleanup guidance](https://docs.saucelabs.com/mobile-apps/supported-devices/) also calls for manually removing installed PWAs. These limitations require explicit provider confirmation before using it for persistent, bidirectional iPhone backup acceptance.

A plugin search for BrowserStack, Sauce Labs and real-device testing did not expose a relevant connected service in this session. That search is not exhaustive; more integrations may exist in the [plugin directory](https://chatgpt.com/plugins). No provider account, trial, paid plan or external support request was created.

## Independent review: concrete candidates and contact routes

These are **candidates to request a scoped quote from**, not retained reviewers or endorsements. Published credentials below are provider statements, not a completed independent credential-verification record. Every candidate must confirm present qualification, relevant scope, conflicts, availability, fee and willingness to review this particular application. No application-review fee was established from the pages checked on December 14, 2026.

| Scope | Candidate and public contact | Why the published services fit an initial inquiry | Required follow-up |
| --- | --- | --- | --- |
| Exercise programming | [Domenic Angelino](https://www.domenicangelino.com/), contact form or `domenicangelino@gmail.com` | Describes exercise-science consulting for fitness apps and lists an MS in kinesiology and NSCA CSCS among his credentials. | Verify credential status and running-specific competence. His published role with FitCraft creates a potential competitive conflict; request a written conflict/confidentiality disposition before sharing anything nonpublic. |
| Sports nutrition and recipes | [Sarah Kiel Nutrition](https://www.sarahkielnutrition.com/services), [inquiry page](https://www.sarahkielnutrition.com/lets-talk) | [Biography](https://www.sarahkielnutrition.com/about) lists RD/CSSD; services include sports fueling, ingredient/serving review, nutrition analysis and brand content. | Verify RD/RDN/CSSD status and applicable licensure; request review of all 56 entries plus training-day guidance and exclusions, including one corrective pass. |
| Climbing guidance | [Ryan Shipp / Levitation](https://www.levitationclimbing.com/connect), `shipp@levitationclimbing.com` | [Instructor biography](https://www.levitationclimbing.com/our-instructors) lists AMGA instruction qualifications; [services](https://www.levitationclimbing.com/classes) include coaching, instructor development and climbing risk-management consulting. | Verify the current AMGA credential and terrain scope; confirm willingness to review software text, drill duration/rest and the app's instruction boundaries. A climbing-wall course quote is not a software-review quote. |
| Privacy and commercial launch | [Sumner Privacy Law](https://www.sumnerprivacylaw.com/), `contact@sumnerprivacylaw.com` | Describes startup launch review, health/wellness data, privacy notices and project-based engagements. | Verify counsel's active license and fit for the approved markets; complete conflict/engagement checks and agree the written scope/fee. The firm asks that confidential information wait until engagement is confirmed. |

Credential routes: [ACSM hiring resources](https://acsm.org/certification/professional-resources/hire-acsm-certified-professionals/) and [USREPS](https://usreps.org/) for an alternate exercise professional; [NSCA verification](https://www.nsca.com/certification/certification-resources/certification-verification/); [CDR digital credential guidance](https://www.cdrnet.org/digitalcredentialfaq); [AMGA member directory](https://www.amga.com/about/member-directory). Obtain the professional's verification record and check the actual credential level, not membership alone. Counsel's jurisdiction and bar number must be obtained before checking the appropriate official regulator.

### Review request: exercise, climbing or dietitian — prepared, not sent

**Subject:** Fixed-scope independent review quote — Stride & Summit

We are preparing a free educational PWA for adults covering strength, running, climbing and meal ideas. We would like an independent review within your verified professional scope before participants rely on the generated guidance.

The handoff includes the exact source commit, human-readable movement/recipe catalogs, source-linked rule matrices, synthetic algorithm examples where available, and a structured disposition sheet. No customer health data or credentials are included. Please quote for the relevant assignment below, with one review of implemented corrections included or separately priced:

- Exercise: T01–T06 and M01–M18, with particular attention to actual day-to-day workout variety, progression, mixed-sport recovery, beginner limits and marathon-foundation wording.
- Climbing: C01–C03 and the timed drills, rest periods, environment/grade distinctions and safety boundaries; identify any terrain or instruction outside your qualification.
- Nutrition: N01–N08 and R01–R56, covering food states/grams, nutrient proxies, preparation, exclusions, full-day adequacy limitations, and training-day fueling.

Please provide your current credential-verification link or number, relevant experience, conflicts, availability, turnaround and fixed/capped fee. The requested output is an item-level written disposition with severity, corrections, limits and a dated final assessment tied to the corrected full commit. We will not describe the work as endorsement or publish your name without permission. A scope and fee must be agreed before work begins.

**Sender's approved contact/signature and selected source commit must be inserted before delivery.** This draft does not hire anyone or authorize charges.

### Legal-review request — prepared, not sent

**Subject:** Quote for consumer fitness PWA privacy and launch review

We are preparing Stride & Summit, a free adult educational fitness and meal-planning PWA. The current design stores records locally and offers explicit encrypted file/cloud backups, with optional email authentication. Subscriptions are postponed.

Please quote a defined review of the data map and provider arrangements, public privacy/terms language, consent and beta process, export/deletion boundaries, retention and incident procedures, exercise/nutrition claims, and exercise-image/content licenses. Please assess applicable U.S. federal and approved state consumer-health/privacy requirements, and state any markets or activities outside the engagement. We need written required changes and a follow-up review of the implemented version.

The operator's legal identity, monitored contact, launch markets and retention decisions are still being finalized. Please identify the information you need for a conflict check and a capped quote. No confidential records are attached and no engagement is assumed.

## Business facts to resolve once, then use consistently

Do not infer an LLC or mailing address from past naming ideas. The operator must confirm: legal operator/name and service address; an actively monitored support/privacy/security contact; approved launch markets; who administers accounts and incidents; permitted feedback/account/log retention; the mail sender and provider; and the public app address. Counsel then reviews the actual facts and mechanisms. A proposed deadline that has no supporting deletion process must not become a public promise.

The [FTC's mobile-health interactive tool](https://www.ftc.gov/business-guidance/resources/mobile-health-apps-interactive-tool) expressly includes fitness and wellness information and is a useful intake aid. It is not a legal opinion. The counsel packet must include local unencrypted records, encrypted cloud content versus visible account metadata, email/provider logs, downloaded-copy deletion limits, and the image-rights caveats already identified in README and the exercise manifest.

## Beta execution after the required prerequisites

Keep the existing [entry criteria](INVITE_BETA.md) and do not label an unreviewed training plan clinically or professionally validated. A synthetic interface walkthrough does not require the tester to exercise or follow a menu. Before collecting feedback, finish participant information with the real contact, effort, retention, withdrawal and evidence-sharing choices.

Prepare an initial cohort of 5–8 consenting adults, with iPhone, Android and all three training disciplines represented; record uncovered accessibility/device combinations. This is a practical usability sample, not a statistical safety claim. The empty session CSV deliberately contains no invented participant names or outcomes.

For each person, execute the protocol's first visit, guided training, meals, reliability and return visit. Add actual account tasks only after hosted identity acceptance. Record independent completion separately from assistance, resolve every blocker/major finding, and retest on the affected device. The final gate requires the real count of completed/attempted sessions and a release-specific decision.

**The next external actions are concrete:** assign the two-phone operator or a confirmed suitable device service; authorize the selected quote requests with a sender contact; agree actual fees after quotes arrive; recruit named consenting adults; and complete the owner/legal facts. These actions cannot be represented as completed by additional automated software checks.
