# Stride & Summit — standalone MVP

Dependency-free static mobile web application. Open `index.html` in a desktop browser, or serve the directory with `python -m http.server 8000` and visit `http://localhost:8000`. For mobile use, serve over HTTPS. This is a fresh implementation, not a migration; it has no account service, backend, paid APIs, analytics, or AI calls.

## Implemented
- Five-tab mobile layout, daily recovery check-in and weekly training totals.
- Strength multi-set logging (lb/kg and estimated 1RM trends), indoor/outdoor running (pace, incline, elevation) and indoor/outdoor bouldering/roped climbing (grade, attempts and completions).
- Adjustable 2–12-week conservative training templates with recovery weeks; not personalized coaching, medical advice or a complete race-preparation program.
- Six illustrative recipes, diet/exclusion filtering, serving scaling, daily nutrition logs, seven-day meal suggestions, meal swaps and shopping lists. Nutrition is approximate and recipes are not a full diet prescription or allergy-safe guarantee.
- Sport-specific trends, weight log and browser-local compressed photo journal with side-by-side latest photos.
- Optional Journey levels and milestone badges, capped daily rewards, data export and deletion, labeled sample demo, research references.

## Storage and privacy
Data is browser-local, not encrypted by the app; clearing browser data removes it. Export includes personal information/photos, so keep exports private. No prior app data imported. Validated JSON backup restore is supported. Restore replaces all local data only after confirmation. No cloud accounts or device sync yet. Use a dedicated origin for deployment.

## Verify
`node --check app.js` then `pip install playwright && python -m playwright install chromium && REQUIRE_REAL_BROWSER=1 python tests/browser_test.py`. CI uses the real HTTP browser path and fails if it cannot load. The repository test requires a real HTTP browser session; it does not fall back to simulated storage.

## GitHub
This dedicated repository contains the static application and browser checks. The included workflow runs syntax checks and browser tests. Deploy as a static site on a supported host. GitHub Pages can serve the site if enabled and supported for the repository visibility/account. Do not publish user data or exports. Production deployment and phone/browser acceptance testing remain required.

## Production reliability
The deployment workflow now includes an HTTPS smoke test of the published site in Chromium (Android emulation) and WebKit (iPhone emulation), including navigation and browser-local persistence. A separate six-hour health workflow checks the public site without redeploying it. Emulation does not replace physical phone testing. No monitoring provider or paid API is needed.

Backups are limited to 5 MB and validated against the current app schema. Invalid imports do not replace existing data. Export and restore are local to the device; do not share personal exports.

## Plan-first workflow
Today opens the plan builder for new users. A generated program provides exercise names, sets/reps, intensity, recovery weeks and suggested train/rest days; running and climbing prescribe session duration and drills. Start a prescribed workout to enter actual performance, not design a workout. Prior matching strength loads are suggested conservatively, reduced for high effort or low recovery. Week advancement is explicit, and no actual performance is fabricated. Manual logging remains available. Existing programs and history are preserved. Templates remain general, not professional individualized prescriptions.

## Black & electric-blue release
Pure black background, neutral graphite surfaces and #38a8ff accents throughout. New users can start strength, running or climbing plans directly from Today. Strength load suggestions may advance by up to 2.5% after two comparable low-effort sessions; always optional, never automatic actual-performance logging. The nutrition tab starts with a weekly menu (12 illustrative recipes), breakfast/lunch/dinner, swaps and explicit one-tap meal completion. The menus are estimated meal ideas, not calorie prescriptions. Public smoke tests exercise the new palette and guided flow in Chromium and WebKit.

## Plan-only nutrition
Removed the standalone food diary and intake totals. The weekly plan provides optional completion and undo, diet-filtered swaps ordered by similarity of estimated energy and macros, adjustable portions and a shopping list. Existing meal history is preserved in exports. No calorie targets, restrictions on eating outside the app, missed-meal penalties or claims of nutritional completeness. Sports nutrition position statement: https://pubmed.ncbi.nlm.nih.gov/26920240/; flexible vs rigid diet trial: https://pubmed.ncbi.nlm.nih.gov/34187492/. Similarity scoring is an app heuristic, not a validated clinical algorithm.

## Guided exercise mode
Strength workouts show one movement and set at a time, with original simplified start/end illustrations and opt-in animated schematics, muscle group labels, technique cues, exercise alternatives and an automatically started, skippable rest timer. Only confirmed performed sets are stored. Partial sessions can be saved without marking the planned workout complete. Active unsaved draft is in memory (not durable on reload). The exercise library also links to NASM, NHS and REI resources; illustrations are not anatomical diagrams or professional technique assessment. Running and climbing have beginner guidance; rope safety requires in-person instruction.

### Progress audit repair
Weighted exercises default to a comparable 1RM trend when available; bodyweight movements show best set reps instead. Session rep totals remain available even when a strength estimate is inappropriate. Rest timers stop their interval at expiry even while another tab is open.

## Integrated coaching release
Optional adult onboarding generates training and meals together. ACSM 2026 resistance position stand (PMID 41843416), ISSN protein position stand (28642676), sports nutrition joint position statement (26891166), and flexible-diet trial (34187492) inform the direction. The specific adaptation thresholds and portion heuristics are not clinically validated. Optional body weight gives an educational 1.4–2.0 g/kg protein range; meals are not a complete prescription. No food logging or meal completion buttons; previous data remains in backup exports. Strength drafts autosave separately on-device after confirmed sets, exercise swaps, and rest changes, and can resume after reload. Low recovery, recent high effort, or 14+ days off trigger conservative session adjustments; actual progression depends on reported performance, not a guaranteed result. Professional exercise references are linked rather than unlicensed videos copied. No cloud account data is transmitted.

## Encrypted backup and optional cloud setup
AES-256-GCM with random 96-bit IV and PBKDF2-SHA-256 (600,000 iterations, random 128-bit salt) encrypts snapshots on the device. The passphrase is never saved or sent to the cloud. JSON export remains backward compatible. Cloud client is disabled by default; it supports account sign-in/sign-up, explicit encrypted snapshot upload/restore/delete and optimistic revision checks, not automatic conflict merging. To enable, provision a dedicated Supabase project, configure email confirmation and allowed site URL, disable anonymous sign-ins, apply database/secure_snapshots.sql and verify RLS with two actual accounts before changing cloud-config.js to the project's HTTPS URL and **publishable** key. Never expose a secret/service-role key. Browser tokens are memory-only; sign in again after reload. The PostgreSQL CI security test uses synthetic auth.uid() and roles, not real hosted auth. Do not reuse Contract Radar. No cloud data is sent while disabled. Professional demonstrations remain links to provider-owned resources, not copied video files.

The cloud browser test uses a synthetic API, verifying encrypted upload, wrong-passphrase rejection, restore, stale revision protection, deletion and sign-out. This is not a test of a hosted Supabase deployment; live two-account tests remain required before enabling sync.

## Release hardening
Pinned Free Exercise DB photo assets for 12 exact or close-equipment mappings (22 distinct JPEGs); build checks Git blob SHA-1 and JPEG signature and serves images locally. Upstream declares public domain (Unlicense); individual image/model rights and form suitability have not been independently professionally cleared. Remaining movements use original diagrams; no licensed video claim. PWA shell caches static same-origin assets only, not API or personal data; offline workout and draft restoration tested separately. Ingredient exclusion aliases improve filtering but do not guarantee allergy safety. Snacks and shopping quantity consolidation add options without recording intake. Running/climbing rules now use chronological history and reduce demand after difficult sessions. These are heuristic education rules, not professional medical plans.

## Daily coaching refinements
Today supports multiple active programs and displays the actual recovery-adjusted next workout. Running/climbing have an optional start/pause/resume timer persisted locally; duration is only entered on explicit action, and actual distance/grade remain user-confirmed. Expanded to 20 illustrative main meals plus four optional snacks; nutrition values are approximate generic estimates, not lab measurements or individually validated prescriptions. Shared exclusion rules cover common aliases, automatic portions can be restored, and weight-based guidance can be edited independently. No food logging. Shopping quantities are consolidated. New tests cover timer resume, soy/diet exclusions, shopping duplication and portions.

## Release criteria and guide coverage
All 18 current strength movements have visual guides: 12 with existing Free Exercise DB photographs, five with pinned RepDB free-tier images, and one original Y/T top-down illustration. Exercise data by RepDB (https://repdb.co), free-tier license at https://github.com/RepDB/exercise-dataset/blob/240f80216db18050f19d9cd8402ca126476d2b96/LICENSE-DATA.md. Images used only inside the app, not as a redistributed dataset. No premium animations or generated derivatives. Program matrix validates template bounds and meal selection logic, not clinical validation. See docs/RELEASE_GATES.md for commercial approval, device, review and hosted service requirements.

## USDA-derived nutrition estimates
The build verifies pinned SR Legacy food and nutrient CSV blob digests from a fixed public mirror of USDA FoodData Central's April 2018 data, then computes energy/macros/fiber/sodium from explicit FDC IDs and estimated edible gram weights in data/recipe-portions.json. All 20 meals and four snacks are covered. Sources are linked per recipe; generic foods approximate actual ingredients (e.g., blueberries for berries, spinach for greens). Nutrient values vary by product and preparation, and portion conversions remain editorial estimates. No calorie targets or dietary adequacy guarantee; registered dietitian review remains a release gate. USDA source: https://fdc.nal.usda.gov/download-datasets/ (CC0); pinned mirror https://github.com/matiasmorant/nutrition/tree/0b235d88512e017a4f78ada4f0e797218a14a7c4/USDA_FoodData_Central_sr_legacy_food.

## Dedicated hosted account pilot
The dedicated Stride-Summit project is provisioned in the existing organization; it does not reuse Contract Radar's database. The public publishable key is intentionally client-visible. Hosted row-level isolation was verified with synthetic claims and transaction-rolled-back rows; the security advisor returned no findings. The app supports existing invited accounts only. Public signup is gated until email/redirect configuration and real authenticated two-account acceptance are complete. Default Supabase email service is not suitable for unrestricted public registration. The hosted API check verifies auth health and denied unauthenticated reads; simulated browser tests continue to cover encrypted upload, restore, conflict, deletion and signout. No actual real-account sign-in or email delivery is claimed.

## Accessibility and session fueling
Keyboard users have a skip link, heading focus after navigation, and focus recovery for repeated actions. Controls retain the black/electric-blue appearance. The automated axe-core WCAG 2.0/2.1 A/AA checks cover seven app states, in addition to mobile width, touch target and keyboard checks; they do not replace manual assistive-technology testing. Fuel provides guidance around the next prescribed session and optional endurance carbohydrate guidance from the sports nutrition position statement (PMID 26891166); no food logging or calorie target. Ingredient filters add sesame and peanut aliases and avoid equating all butter names with dairy, but cannot guarantee allergy safety.

## Coordinated weekly coaching
The latest plan per sport participates in one calendar. Completed sessions retain actual dates; no more than six days are scheduled, and excess sessions are visibly deferred. Pending sessions may be moved to free days. Program weeks advance explicitly. Combined onboarding adds optional disciplines, with their own settings and goals. Weekly recap compares activity and explains next adaptations. Browsing away preserves an unfinished strength draft; starting another strength workout requests confirmation. Encrypted export is the primary backup option.

## Practical fueling and guided endurance
Running and climbing sessions now have timed warm-up, work, recovery and cool-down blocks with concrete cues. Timers preserve their target at start, and users confirm real results. Meal swaps can be sorted by estimated preparation time, budget-friendly ingredients or pantry matches; times assume cooked staples and cost tiers are not live prices. Two-night prep repeats a selected dinner on the next day. Grocery lists aggregate pinned USDA edible ingredient weights, not raw purchase weights; packaging, yields and actual prices vary. No food logging. Dietitian and physical-device review remain required.

Rescheduling now keeps every other pending appointment on its previous day. Onboarding begins with Strength selected consistently. A stale-window guard checks the profile, strength draft and endurance timer before writes, and prompts reload when another window has changed data. This reduces accidental overwrites but is not an atomic multi-device synchronization mechanism.
