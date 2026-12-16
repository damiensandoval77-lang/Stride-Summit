# Stride & Summit — approved coaching and product roadmap

Status: staged development, not a release or professional approval. The existing local-first preview remains the production baseline. Track a feature as complete only after its acceptance criteria pass on the exact deployed revision; see RELEASE_GATES.md. Preserve Today · My Plan · Meals · Progress · Profile, the black/blue visual identity, accessible controls, and the no-required-food-diary approach.

## 1. Daily coaching and adaptive training
- [ ] Release the read-only Today insight: actual plan and logged recovery, no inferred readiness number, no duplicated start action, honest missing data, current program-week progress, overdue/upcoming distinction, and resume priority. First implementation and regression cases are in this PR.
- [ ] Design a versioned, explainable rules engine using comparable performances, units, equipment, planned versus actual effort, recent training and recovery. Use existing adaptiveSession and suggestedLoad behavior as the regression baseline, not a replacement from scratch.
- [ ] Add plateau detection only with adequate comparable observations; distinguish insufficient data, maintenance, changed exercise and changing equipment from a plateau.
- [ ] Add bounded progressive overload and recovery/deload proposals. Never raise load/volume solely for missed sessions, enforce recovery constraints, allow rest/override, and keep a frozen active workout unchanged.
- [ ] Propose a remaining-week rearrangement from available days; preview conflicts, retain completed sessions, show deferred work, require confirmation, support undo. No silent stacking, catch-up prescription or completion fabrication.
- [ ] Support shorter compatible workouts and per-environment equipment profiles with substitutions. Retain original logs and explain each recommendation.
Acceptance: deterministic synthetic history matrix (missing, mixed unit, injury/stop signals, stale, partial, high effort, comfortable, plateau, multiple sports), interrupted session/offline restore, mobile browser and actual phones, independent coaching review for material programming changes.

## 2. Sport-specific and hybrid programs
- [ ] Strength: more movements and reviewed demonstrations, muscle-group and set history, benchmarks limited to comparable exercises, beginner and advanced options, progressive overload and equipment profiles.
- [ ] Running: collect actual recent volume, longest comfortable run, experience, optional goal/race date; design individualized-by-input 5K/10K/half/full marathon blocks, warm-ups, easy pace/effort guidance, treadmill alternatives, optional HR/pace zones with clear estimation limits, recovery and tapering. Do not promise readiness or force a race-date schedule.
- [ ] Climbing: separate bouldering and sport-climbing programming; movement/technique drills, grade-system-specific comparisons, grip/finger recovery guidance, familiar-grade options, and qualified in-person instruction for rope safety. No automated high-load finger progression for novices.
- [ ] Hybrid plans: one schedule and total training demand across strength, running and climbing; preview tradeoffs and rest-day spacing.
Acceptance: safe plan matrix for time, experience, schedules and recent history; beginner run spacing and recovery invariants, no repeated identical sessions accidentally, comparable benchmark tests, coaching/instructor review.

## 3. Nutrition and meal planning
- [ ] Grow the 44 meals + 12 optional snacks toward 150+ distinct recipes, with preparation, substitutions, source/portion provenance, dietary filters, favorites and pins, groceries and accessible detail.
- [ ] Add optional budget estimates and meal-prep sequencing; label location/price assumptions and avoid representing estimated prices as live store quotes.
- [ ] Improve training-day fueling, hydration and long-session guidance, tied to the actual calendar and changes; preserve meal pins and exclusions. Do not require food logging.
- [ ] Investigate optional individualized portions/energy-needs guidance under reviewed safeguards, with missing-input handling, clear uncertainty and exclusion/referral for inappropriate situations. No automatic restrictive calorie targets or deficit prescriptions. Ingredient filtering is not allergy assurance.
Acceptance: nutrient provenance checks, recipe/diet/allergen filtering, no invalid menu after a dietary change, grocery quantity/price-unit checks, independent registered-dietitian review for expanded guidance.

## 4. Progress and engagement
- [ ] Monthly summaries and milestones across actual comparable strength sets, run pace/distance and climbing systems. Distinguish logged sessions, completed prescriptions and planned targets; no invented percentages or rewards for excessive volume.
- [ ] Optional local photo alignment and side-by-side comparison. Investigate AI-assisted descriptive comparison with explicit consent and privacy protections; never infer body-fat percentage, health diagnoses or other unsupported traits from a photo.
- [ ] Opt-in challenges focused on consistency, technique and recovery; no public sharing by default.
- [ ] Optional voice guidance with accessible text equivalents, stop/pause controls, no forced audio, and offline fallback.
Acceptance: comparison validity, empty/partial histories, corrections/deletions, time zones, consent and accessibility, storage and transfer boundaries.

## 5. Accounts, AI and device integrations
- [ ] Verify real email sign-in and recovery, two-account isolation and deletion before widening the hosted-account pilot.
- [ ] Design conflict-safe, encrypted cross-device synchronization; versioned records, explicit merge/undo semantics, offline queue, stale-write protection and recovery. Current explicit encrypted snapshot transfer is not automatic sync.
- [ ] Add an optional plan-grounded coaching assistant. Start with deterministic local explanations; if a remote model is used, require consent, data minimization, safe fallback, no medical diagnosis, no unreviewed prescription mutations, no secrets in the browser and bounded cost.
- [ ] Evaluate Apple Health, Garmin and Strava integration support, access requirements, consent, platform constraints, costs, revocation and data licensing before choosing connectors or a native bridge. Do not claim these are available in the PWA.
Acceptance: permissions, authentication, consent/revocation, import deduplication, offline conflict/merge tests, production identity, actual devices and privacy review.

## 6. Release gates and order
1. Daily insight and behavioral regression coverage.
2. Training engine and hybrid/discipline program expansions (versioned recommendations and review).
3. Nutrition and progress expansion (reviewed content and source evidence).
4. Account acceptance, safe sync, optional integrations/AI and engagement.
5. Physical-device and user-beta evidence, privacy/commercial readiness, capacity testing and exact live release verification. Reliability gates remain active throughout.

Use the existing test suites, add targeted unit/browser regressions, and retain results by commit. A draft PR, passing local test, or merged code is not proof of production operation. No paid API, native platform dependency, provider signup, public photo transfer, or commercial launch is assumed approved by this roadmap. Separate product/operational decisions from implementation evidence.
