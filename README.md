# Stride & Summit

A mobile web application for educational strength, running, climbing and meal planning. The current release is a free, local-first preview for adults 18 and older. It is not a professionally approved coaching service or a complete individualized nutrition plan.

**Dedicated application:** https://stride-summit-verified.modernferret3.chatgpt.site/

[Original address](https://damiensandoval77-lang.github.io/Stride-Summit/) remains available for encrypted migration. Records on the original address do not move automatically. Export an encrypted backup there, restore on the dedicated address, and keep the original until the restored records match. Read the [dedicated release record](docs/dedicated-release.json) and [live acceptance workflow](.github/workflows/dedicated-origin.yml) for current evidence.

## Current capabilities

| Area | Implemented behavior |
| --- | --- |
| Planning | One onboarding flow, up to three disciplines, 2–12-week templates, one weekly calendar, rest days, explicit week advancement and moving a pending workout without silently moving other appointments. |
| Strength | One movement and set at a time, 18 guides, equipment-aware substitutions, optional suggested loads, skippable rest timer, partial-session saving and a durable on-device draft. Actual performance is entered by the user. |
| Running and climbing | Guided warm-up/work/recovery/cool-down blocks, optional timer, pause/resume, on-device recovery and explicit confirmation of actual results. Beginner limits and recovery adjustments are product rules awaiting independent review. |
| Meals | Forty-four meal ideas and twelve optional snacks, dietary preferences, ingredient exclusions, swaps, pantry/preparation/budget sorting, two-night preparation, adjustable portions and grocery quantities. Favorites, pinned meal slots and guidance tied to the actual training calendar. No food diary or calorie target. |
| Progress | Sport-specific comparisons, history, weekly recap, optional measurements with individual correction/removal and an on-device photo journal. Incomparable results do not become invented improvement percentages. |
| Backup | Encrypted JSON export and validated restore, including saved workouts, plans, preferences, meals and photos. Plain JSON remains available with a privacy warning. |
| Offline | Versioned app shell and locally served movement assets. Training and draft recovery can work after a successful online load; cloud operations need a connection. |
| Cloud pilot | A separate Supabase project for optional account access and explicit encrypted snapshot transfer. Account creation is hidden in the app; the Auth service signup policy is a separate acceptance requirement. This is not automatic merging or continuous device synchronization. |
| Accessibility | Skip link, navigation/focus behavior, touch target checks and automated axe checks. Physical VoiceOver/TalkBack testing remains a separate gate. |

## Simple navigation

The bottom navigation is **Today · My Plan · Meals · Progress · Profile**. Today shows a daily motivational quote, one entry into My Plan (or a saved-workout resume control), and an expandable recovery check-in. The bundled quotes rotate by local calendar day, work offline, and include links to their original sources; **Another quote** changes the selection without changing workout data. My Plan owns the coordinated week, current programs, expandable calendar and training tools. Program details show week/session prescriptions without a second generic schedule. Meals keeps daily choices visible while the recipe library, preferences, snacks and shopping open on demand. Save a recipe as a favorite to find it in swaps; pin a day/slot to preserve it through regeneration. Dietary changes clear the menu and pins while retained favorites remain subject to the current filters. Each day has expandable training guidance based on its assigned or recorded sessions; moved workouts, frozen active targets, and manual logs are included. Profile groups backups, accounts, app settings and reference material; active account recovery and stale shopping warnings remain visible.

## Install and update

Open the [public Stride & Summit app](https://stride-summit-verified.modernferret3.chatgpt.site/) while online. **Profile → App & offline access** provides installation guidance and offline readiness. Let the app finish initializing and wait for its offline files to be reported as verified before relying on it without a connection.

- **iPhone:** In Safari, choose **Share → Add to Home Screen**, enable **Open as Web App** if shown, then choose **Add**.
- **Android:** Use the browser's **Install** or **Install app** action when offered; the exact menu label depends on the browser.

Updates do not force a running workout to reload. If a notice says an update is waiting, finish or save your workout, close **all** Stride & Summit windows and tabs, including the installed app, then reopen while online. An open window may continue running its saved version until that restart; check offline readiness again before disconnecting.

Use the release evidence below to confirm which revision is verified live; repository changes alone do not establish deployment. Physical iPhone and Android installation, offline use and encrypted-backup transfer tests remain outstanding. Browser emulation does not satisfy those acceptance requirements.

## Release requirements

Automated test success does not close physical-device, professional-review or commercial-policy gates. The acceptance register uses evidence and statuses instead of estimated maturity percentages.

- [Launch execution packet and reviewer contacts](docs/LAUNCH_EXECUTION_PACKET_2026-12-14.md)
- [Downloadable review handoff](docs/review-packets/README.md)
- [Genuine hosted-account acceptance](docs/HOSTED_ACCOUNT_ACCEPTANCE_2026-12-14.md)
- [Bounded capacity baseline and remaining load requirements](docs/CAPACITY_ACCEPTANCE.md)
- [Whole-app detail and stress audit](docs/WHOLE_APP_AUDIT_2026-12-14.md)
- [Release gates and evidence register](docs/RELEASE_GATES.md)
- [Physical-phone and transfer test script](docs/BETA_TEST.md)
- [Invite-only beta procedure and feedback form](docs/INVITE_BETA.md)
- [Independent coach, climbing instructor and dietitian packet](docs/COACH_DIETITIAN_REVIEW.md)
- [Privacy, deletion and incident operations draft](docs/PRIVACY_OPERATIONS.md)
- [Machine-readable manual acceptance record](docs/acceptance.json)
- [Physical phone test script for the expanded meal features](docs/PHYSICAL_PHONE_ACCEPTANCE.md)
- [Expanded recipe inventory](docs/RECIPE_EXPANSION.md)
- [Training-day fuel guidance and review scope](docs/TRAINING_FUEL_GUIDANCE.md)

No independent reviewer approval, physical-device pass, completed user beta or commercial legal approval is claimed. Subscription payments remain postponed. Before inviting cloud users, enforce the intended signup policy at the Auth service and verify approved email delivery, redirects and account recovery.

## Development and verification

The browser app has no JavaScript package dependency or bundler. Build scripts fetch pinned public exercise and USDA reference data; personal app data is not sent during these builds.

```bash
node --check app.js
python3 scripts/build_nutrition.py
python3 scripts/build_assets.py
python3 -m http.server 8000
```

Open `http://localhost:8000/`. Use HTTPS for deployed mobile operation. `file://` is not an acceptance environment: browser storage, cryptography and service-worker behavior vary there.

The workflow is the authoritative list of release commands in [.github/workflows/verify.yml](.github/workflows/verify.yml). Main suites:

```bash
python3 -m pip install playwright
python3 -m playwright install chromium webkit
python3 tests/browser_test.py
python3 tests/cloud_browser.py
node tests/cloud_transport_test.mjs
node tests/cloud_stress.mjs
node tests/pwa_state_test.mjs
python3 tests/storage_stress.py
python3 tests/volume_stress.py
python3 tests/pwa_stress.py
python3 tests/audit_regressions.py
python3 tests/training_edges.py
python3 tests/progress_edges.py
python3 tests/meal_detail_edges.py
python3 tests/offline_browser.py
python3 tests/beta_restore.py --local
python3 tests/program_matrix.py
python3 tests/hosted_api.py
npm install --prefix .audit --no-save --ignore-scripts axe-core@4.10.3
python3 tests/accessibility.py
```

Post-deployment checks run `tests/live_smoke.py`, `tests/audit_regressions.py`, `tests/training_edges.py`, `tests/progress_edges.py`, `tests/meal_detail_edges.py`, `tests/storage_stress.py`, `tests/volume_stress.py` and `tests/beta_restore.py` against HTTPS production. The production-health workflow repeats production checks every six hours. Retain the production run, release identity and results together.

`tests/cloud_browser.py` uses a controlled synthetic service to exercise client behavior. `tests/security_rls.sql` tests database policies with test roles. `tests/hosted_api.py` checks the configured public service within its stated scope. These do not establish real email delivery, confirmed-account recovery, two authenticated account isolation or physical-device transfer.

## Data and backup behavior

Local profile, plans, completed logs, recovery check-ins, food preferences, groceries, optional measurements and compressed photos use browser `localStorage`. Strength drafts and endurance timers have separate local keys. An IndexedDB commit record retains the three last-acknowledged raw values and an opaque revision, so a window with a delayed localStorage view cannot overwrite a newer save. **The app does not encrypt local browser storage or this commit record.** An unlocked shared browser profile can expose that information. Updated windows use an exclusive Web Lock, compare their baseline with the committed record, flush local changes, and await the IndexedDB transaction's completion before acknowledging a save. Stale windows must reload; histories are not automatically merged. Failed writes roll back the attempted change and preserve entered form values. If the two stores disagree after an interrupted save or an external change, further writes are blocked; the app does not silently select a different copy. The previous acknowledged snapshot remains in IndexedDB. This guard does not make separate localStorage keys a crash-atomic database transaction. Reset replaces the commit record along with the local data; clearing only localStorage outside the app is not a supported reset.

Encrypted snapshots use Web Crypto AES-256-GCM with a random 96-bit IV and PBKDF2-SHA-256 with 600,000 iterations and a random 128-bit salt. Backup passphrases are 12–256 characters, are not saved by the app and cannot be recovered by it. Account password recovery does not recover a backup passphrase. Decryption and schema validation must succeed before replacement is offered.

Snapshots contain saved app data, including optional photos. **They do not contain an active strength draft or endurance timer.** Save a partial workout or finish it before transferring. Decoded snapshot content is limited to 5,000,000 bytes; the import picker rejects files above 8 MiB. Photos are resized to a maximum dimension of 1,000 pixels and encoded as JPEG; source files above 20 MiB are rejected.

Clearing local data, deleting a cloud snapshot, closing an account and deleting downloaded files are different operations. One does not imply the others. Browser/OS eviction can remove local state; keep a verified encrypted backup when retaining history matters.

## Dedicated-origin requirement

The current GitHub Pages address is a repository path on `https://damiensandoval77-lang.github.io`. It shares an origin, and therefore browser storage access, with other applications under that same host. A pathname or key prefix is not a security boundary. Select and verify a dedicated HTTPS origin before a personal-data beta or commercial launch; retest auth redirects, offline updates and encrypted migration. See [the operational draft](docs/PRIVACY_OPERATIONS.md#dedicated-origin-gate).

## Dedicated cloud pilot

`cloud-config.js` contains the dedicated Stride-Summit project's HTTPS URL and a deliberately public publishable key. Never put a service-role key, SMTP password or administrative credential in browser code, this repository, issues, screenshots or build logs. Contract Radar's database is not used.

The `stride_snapshots` table stores one encrypted envelope per account plus account ID, revision and update time. Row-level policies restrict normal authenticated reads and writes to the matching account. Atomic revision and encrypted-copy identity checks reject stale replacement or deletion, including a cloud copy deleted and recreated at the same revision; the app does not combine separate histories. The passphrase stays on the device. The cloud host can still see account identity, envelope size and update metadata. This is not a claim that a compromised browser or hosting origin cannot access decrypted app data.

The account client implements recovery requests, verified invite/recovery callbacks, new-password confirmation, current-password confirmation for ordinary password changes, token renewal before expiry, and explicit expired/offline states. Callback credentials are removed from the visible URL. Full account closure uses the server-side account endpoint, typed `DELETE` and current-password confirmation; the account and active encrypted snapshot are distinct from retained local/downloaded copies. Real delivered-mail recovery and authenticated hosted account deletion still require acceptance evidence.

Account tokens are kept in memory, not persistent browser storage. Sign in again after reloading. Configure an approved production site URL, redirect allowlist and mail provider; verify real account workflows before widening the pilot. Keep backup encryption separate from account authentication. See the operational draft for deletion and recovery acceptance evidence.

## Research and content provenance

Published research informs broad educational directions. The exact scheduling, adaptation and portion algorithms have not been clinically validated. Source links support review, not endorsement of this application:

- [ACSM 2026 resistance-training position stand](https://pubmed.ncbi.nlm.nih.gov/41843416/)
- [Concurrent training review](https://pubmed.ncbi.nlm.nih.gov/34757594/)
- [NHS Couch to 5K plan](https://www.nhs.uk/better-health/get-active/get-running-with-couch-to-5k/couch-to-5k-running-plan/)
- [Climbing training review](https://pubmed.ncbi.nlm.nih.gov/36636194/)
- [ISSN protein position stand](https://pubmed.ncbi.nlm.nih.gov/28642676/)
- [Nutrition and Athletic Performance position statement](https://pubmed.ncbi.nlm.nih.gov/26891166/)
- [IOC REDs consensus](https://pubmed.ncbi.nlm.nih.gov/37752011/)
- [Flexible versus rigid diet trial](https://pubmed.ncbi.nlm.nih.gov/34187492/)

Nutrition calculations use 49 pinned USDA SR Legacy reference foods for 56 recipes/snacks. [data/recipe-portions.json](data/recipe-portions.json) records food IDs and estimated edible gram weights; [scripts/build_nutrition.py](scripts/build_nutrition.py) checks source digests and generates nutrient estimates. The [USDA source](https://fdc.nal.usda.gov/download-datasets/) is April 2018 SR Legacy, obtained from a [fixed mirror commit](https://github.com/matiasmorant/nutrition/tree/0b235d88512e017a4f78ada4f0e797218a14a7c4/USDA_FoodData_Central_sr_legacy_food). It is not the latest Foundation Foods dataset. Product substitutions, cooking yields, grocery package sizes and portion conversions remain editorial estimates.

Three recipe suggestions do not establish a person's full energy or nutrient needs. Ingredient filters cannot establish allergy safety, cross-contact safety or nutritional completeness. Food safety and buying references: [FDA safe handling](https://www.fda.gov/food/buy-store-serve-safe-food/safe-food-handling), [FDA food allergies](https://www.fda.gov/food/nutrition-food-labeling-and-critical-foods/food-allergies), [USDA Food Buying Guide](https://foodbuyingguide.fns.usda.gov/).

## Exercise assets and attribution

All 18 strength movements have a visual guide: twelve mappings use pinned Free Exercise DB photography, five use pinned RepDB free-tier images, and Prone Y-T raise uses original illustrations. Source integrity is checked in [assets/exercise-manifest.json](assets/exercise-manifest.json) and the asset build script. Near-equipment variants still require review for technique suitability.

- [Free Exercise DB](https://github.com/yuhonas/free-exercise-db) declares the Unlicense. Individual image/model rights and form suitability have not been independently cleared for marketing use.
- Exercise data by [RepDB](https://repdb.co). The pinned [free-tier data license](https://github.com/RepDB/exercise-dataset/blob/240f80216db18050f19d9cd8402ca126476d2b96/LICENSE-DATA.md) governs use; attribution remains visible in the app. Do not redistribute a dataset or assume permission for premium animations or generative-model use.
- Professional demonstrations are links to provider-owned resources; the app does not copy their videos.

## Evidence policy

Record each tested commit and each manual result separately. Automated assertion totals refer to their named tests only. A green release does not mean every customer workflow is verified, a professional approved guidance or commercial requirements are satisfied. Material changes to training, nutrition, privacy, auth or storage reopen the corresponding review gate.
