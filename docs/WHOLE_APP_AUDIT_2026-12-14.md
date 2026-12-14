# Whole-app detail and stress audit — December 14, 2026

## Scope

This pass covers the free adult educational preview at
<https://damiensandoval77-lang.github.io/Stride-Summit/>. The starting production
revision was `67a12a3dd7a35d0df99e7d0d1e4bf04181206193`.

The review combines live interaction, actual-source reproductions, isolated
synthetic browser profiles, fault injection, and the existing release gates.
It does not use a real customer's workouts, photos, account, or inbox as a test
fixture. Test counts describe assertions or scenarios, not a percentage of
product completion or a guarantee that every possible defect has been found.

## Findings addressed in this change

| Area | Reproduction and effect | Correction |
| --- | --- | --- |
| Guided strength | Skip every exercise before recording a set. The empty summary has no restart route, and starting the same prescribed workout returns to that summary. | Offer a confirmed restart for this empty draft. Preserve its frozen prescription and exercise choices, reset only its attempt, and never fabricate completed sets or a completed workout. |
| Workout history | Log a newer session, then backfill an older one. Reverse insertion order places the older date first. | Render a sorted copy by date, with the newest insertion first for equal dates. Preserve saved record order and IDs. |
| Onboarding weight | Fixed HTML bounds of 40–500 conflict with the app's 35–250 kg validation and with pound conversion. | Use unit-specific bounds, refresh them when the unit changes, and restore the correct bounds after a failed save. |
| Endurance timer | Leave a running timer's screen and advance elapsed time beyond 24 hours. The screen-match early return prevents the existing stop limit from being applied. | Apply and persist the stop limit independently of the visible screen, through the protected local-save path. |
| Recipe instructions | On the live release, expand a weekly recipe and its training-day guidance, then save that recipe as a favorite. Both panels close during rendering. | Preserve explicitly open and closed meal disclosures by stable context. A swapped recipe gets its own disclosure state; the weekly and library copies remain independent. |
| Meal input focus | Submit portions or optional weight guidance with Enter. The input is replaced by rendering and keyboard focus is lost. | Restore focus to the corresponding input or submit button, including normal Tab continuation. |
| Measurement correction | Save a measurement with a mistaken value or unit. The live Progress screen has no individual correction/removal route. | Add a collapsed, paginated history with exact date/value/unit labels and confirmed removal. A corrected measurement can then be entered without resetting other data. Existing backups do not need measurement IDs or a schema migration. |
| Photo journal | Upload a photo with an older date after newer photos. Insertion order places it among the latest photos and hides a genuinely newer image. | Show the two latest dated photos, keep older photos under their disclosure, and delete by the original photo ID without reordering saved data. |
| Recent chart scale | An older, no-longer-visible outlier still sets the maximum for the latest eight bars. | Scale the chart against the entries actually displayed. Retain the original values and labels. |
| Time-zone transfer | At the same instant, a valid date in UTC+14 can be two local calendar dates ahead of a destination in UTC−12. Local-today-only validation rejects the unchanged backup. | Validate restored record dates against the latest calendar date possible at that instant. Keep new entry forms restricted to the device's local today, and still reject impossible or far-future dates. Apply the same date rule when reopening a saved strength draft after travel. |

The independent nutrition review inventory is also corrected from the earlier
24 recipe/snack rows to the current 56. This is an inventory correction, not
professional approval.

## Feature coverage

| Feature group | Behaviors exercised by the release gates |
| --- | --- |
| Today and navigation | Daily quote rotation and attribution, daily recovery deduplication, five tabs, focused headings, one primary next action, and draft resume. |
| Setup and programs | All three sports; goals, levels, equipment, frequency, available time, program lengths, beginner limits, distinct session purposes, recovery weeks, and optional nutrition inputs. |
| Unified calendar | Assigned versus deferred workouts, recovery spacing, moving a pending session, exact prescribed duration, completed slots, week advancement, and protection of active work. |
| Guided and manual training | Strength set entry, substitutions, skips, rests, partial saves and restart; running/climbing blocks and timers; real entered results, units, validation, close/reopen recovery and history ordering. |
| Exercise guides | Catalog coverage, equipment-compatible prescriptions, local demonstration assets and integrity checks. |
| Meals | All 44 meals and 12 snacks; diet and exclusions; weekly rotation, search, swaps, pantry/preparation/budget filters, favorites, pins, portions, two-night preparation and actual-day training guidance. |
| Groceries | Quantities derived from the current menu, stale-list warnings, replacement confirmation, collected-item controls and accessible removal targets. |
| Progress | Sport-specific comparisons, activity recap, journey rewards, recent charts, measurement correction, pagination, optional photos, and preservation of other records. |
| Profile and backups | Preferences, diet-change invalidation, plain/encrypted exports, schema checks, incorrect passphrase and tamper rejection, independent-browser restoration and offline continuation. |
| Local reliability | Simultaneous windows, delayed or failed writes, rollback with entered values retained, large histories, size limits and interrupted saves. |
| PWA | Installation guidance, verified offline files, update lifecycle, old-cache upgrades, interrupted updates, persistent drafts and browser-process restarts. |
| Account and cloud | Synthetic sign-in/recovery/session/backup concurrency, revoked-session handling, database policy tests, and public hosted health/anonymous-denial checks. Genuine account and email acceptance remains separate. |
| Accessibility and layout | Keyboard focus, expanded disclosure content, automated axe scans, touch targets, phone/desktop layouts and horizontal overflow checks. |

## New regression evidence

The new suites run before deployment, against the published app after
deployment, and in the scheduled production-health workflow:

- `tests/training_edges.py` → `audit-results/training-edges.json`
- `tests/progress_edges.py` → `audit-results/progress-edges.json`
- `tests/meal_detail_edges.py` → `audit-results/meal-detail-edges.json`

Each report identifies its source release, browser engine, scenarios and failures.
The release workflow also retains the existing independent browser, storage,
volume, offline-transfer, accessibility, program and meal-matrix evidence.
Production acceptance requires the expected full commit and every deployed file
digest to match; a source commit alone is not proof of publication.

Use the completed **Verify and deploy** run for this exact change and its
**production-acceptance-evidence** artifact to establish the final live result.
An incomplete or failed job must not be reported as a successful production test.

## Requirements that automation does not close

- Physical iPhone and Android installation, accessibility, offline use and both
  directions of encrypted backup transfer.
- Actual hosted signup policy, approved email delivery, recovery links and two
  controlled authenticated accounts, beyond synthetic-client tests.
- A dedicated public HTTPS origin and verified data migration before a
  personal-data beta; the GitHub Pages repository path shares an origin with
  other applications on the same hostname.
- Independent exercise, climbing and registered-dietitian review.
- Invite-only user beta and commercial privacy/legal review.

Subscription payments remain intentionally postponed. The manual acceptance
register in `docs/acceptance.json` is authoritative for these separate gates.
