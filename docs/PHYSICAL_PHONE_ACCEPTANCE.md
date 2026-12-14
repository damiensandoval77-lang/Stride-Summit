# Physical-phone acceptance: release-linked execution

**Status: prepared, not executed on physical hardware.** The existing [66-row result sheet](physical-device-results.csv) contains `not_run` entries. No connected physical-phone controller was available in the preparation session: the enabled tools exposed cloud-browser emulation, and provider searches for BrowserStack and Sauce Labs did not expose a relevant connected service. Plugin discovery is not exhaustive; an appropriate service may exist in the [plugin directory](https://chatgpt.com/plugins), but a verified device connection and authorized access are still needed. No trial, subscription, account, purchase or external contact was created.

This document supplies the release setup and current-feature additions to [BETA_TEST.md](BETA_TEST.md). Run its P01–P23 cases and both transfer directions; do not substitute this shorter supplement for that script. Emulated iPhone/Android viewports, desktop WebKit, a browser reload, an OS app dismissal and an OS restart are different observations. None establishes an unperformed physical test.

## Required hardware and identity record

Use an actual iPhone with Safari and an actual Android phone with Chrome, in normal browsing mode. Run browser and installed Home Screen modes. Use synthetic records only, a synthetic image with a large letter A, and separate independent local stores for the transfer. Protect existing information with a verified encrypted backup before using any nonempty test environment.

| Run field | Record before testing |
| --- | --- |
| Run identifier / tester | Private code; start/end with timezone |
| App URL / origin | Exact address tested; the public baseline is https://damiensandoval77-lang.github.io/Stride-Summit/ |
| Candidate commit | Full 40-character `commit` from that origin's `release.json`, retrieved online |
| Corresponding release evidence | Actions run URL, matching head SHA, manifest/digest result and artifact reference |
| Running build | Profile's running-version label; full `data-pwa-version-full` value if remote inspection is available. Retain both the displayed prefix and full manifest commit. A prefix alone is not a full-build proof. |
| Phone | Model, exact OS version and exact Safari/Chrome version |
| Mode/settings | Browser vs Home Screen app, text size, zoom, orientation, screen reader and low-power setting |
| Offline readiness | Screenshot/reference showing verified offline files before disconnection |
| Evidence and result | Private evidence reference; not_run / blocked / failed / passed; expected vs observed and defect/retest ID |

Do not accept a new network manifest as proof that an already-open page is running that release. Use the running label, offline readiness and the update procedure below. If the full running identity cannot be established, record that limitation and keep release identity unverified. The private dedicated host has its own access, origin and migration gate; a pass on the public GitHub origin does not pass the private host.

## Installation, offline use and interruption

1. Open the selected app URL online. In **Profile → App & offline access**, open the install/offline panel and wait until it reports that offline files are saved and verified. Visit all five tabs and the movement guide used by the synthetic workout.
2. On iPhone, use Safari's **Share → Add to Home Screen → Open as Web App** if shown, then **Add**. Safari layout may put Share inside Page Menu. On Android, use Chrome's **More → Install and create shortcut → Install**, or the install wording on the recorded version. These flows follow [Apple's guide](https://support.apple.com/en-my/guide/iphone/iphea86e5236/27/ios/27) and [Chrome Help](https://support.google.com/chrome/answer/9658361?co=GENIE.Platform%3DAndroid&hl=en).
3. Launch from the actual Home Screen icon. Record whether installed and browser contexts share state; do not assume they do. Independently confirm the running version and verified files in each context being accepted.
4. Execute BETA_TEST P02–P15 using invented values. For strength, record exact confirmed reps/load/unit/effort before closing. For running/climbing, record the target, timer state and explicit actual values. No physical exercise is required.
5. Enable airplane mode **and disable Wi-Fi**, then exercise P05–P10. First close/reopen the browser tab. Separately dismiss the installed app from the app switcher/recent apps and relaunch from its icon. Verify the draft or paused timer, finish/save explicitly, and confirm one history entry with the same actual values after another offline reopen.
6. Complete overnight retention, accessibility, storage/conflict and cleanup cases P16–P23. Record a blocked case if the hardware/setup cannot safely perform it. Do not fill a personal phone or clear unrelated website data to create storage pressure.

## Current meals and training additions

Run these on both phone families, including an offline reopen. These IDs are included in the result sheet; record each in a private copy using the same evidence columns.

| ID | Exact action | Required observation |
| --- | --- | --- |
| PF01 | Generate a compatible menu. Favorite one recipe, pin a particular day/meal and record its recipe ID/name. Regenerate twice, then dismiss/reopen offline. | Pinned slot stays the same; unpinned slots can change; favorite and pin remain visible after persistence. Pinning/favoriting alone does not change grocery quantities. |
| PF02 | Open swap choices. Choose Favorites, preparation-time, budget and pantry options; switch between them. Choose a compatible swap for a pinned slot, then regenerate. | Each filter/sort is usable on the real touchscreen. The explicit replacement becomes the pinned choice; no incompatible favorite bypasses preferences. A changed menu marks an existing grocery list stale. |
| PF03 | With a pinned recipe present, change diet/exclusions so that recipe is incompatible; regenerate and inspect Favorites/swap choices. | Incompatible menu/groceries clear. The old pin cannot reinsert an excluded food. A remembered favorite may remain a preference but cannot become an eligible meal while incompatible. |
| PF04 | Open one meal day's training guidance and compare with that exact My Plan date, role and prescribed minutes. Move a pending workout to a permitted free day; return to both meal days and reopen offline. | Advice follows the moved calendar day. The old day no longer borrows that session. It does not repeat the next pending workout on every day or infer marathon fueling from a goal name. |
| PF05 | Inspect an unassigned/rest day. Add a synthetic manual workout on that date; inspect advice again. On a separate test date, log two short sessions and inspect its guidance. | No-plan/rest/unassigned states are explicit. Manual training is included even without a plan. Multiple sessions are recognized without converting their combined time into one continuous endurance bout. Unknown strength duration stays unknown. |

Do not interpret the wording checks as nutritional validation. The independent dispositions in [TRAINING_FUEL_GUIDANCE.md](TRAINING_FUEL_GUIDANCE.md) remain pending.

## Encrypted transfer: both physical directions

Run the full transfer sequence in [BETA_TEST.md](BETA_TEST.md) first **iPhone → Android**, then **Android → iPhone**. Finish/save active work first; active drafts/timers are intentionally outside the exported snapshot. Include saved strength/running/climbing records, current plans, diet/exclusions, menu, groceries, a favorite recipe, a pinned meal and the synthetic image. Give the receiving store a distinct sentinel record before every rejected/cancelled import test.

For each direction, capture all five existing result rows: wrong-passphrase preservation, tamper preservation, cancel preservation, exact restore and offline-after-restore. Locate the encrypted export through the real OS file picker/Files/Downloads, transfer via an operator-controlled channel, and select it through the receiver's picker. Keep passphrases and account tokens out of evidence.

After a successful restore, compare parsed synthetic snapshots field for field, including `profile.favoriteRecipeIds` and `profile.pinnedMeals`; object key order may differ. Compare the photo data as well as count. Briefly exporting plain synthetic JSON for a private equality check is described in the main script; delete those plain files afterward. Counts and screenshots alone cannot establish exact restoration. Reopen offline, verify the favorite/pin and daily advice, then save one new invented workout and confirm it survives exactly once.

## Updating an existing installed app

Use a real earlier accepted release **A** and an authorized later release **B** on the same origin. Record both full commits. An already-fresh installation cannot prove an A-to-B upgrade; leave P22 blocked until an actual version transition is available.

On A, retain synthetic records, a menu and a saved in-progress workout. Include pins/favorites if A already supports them; for the first release introducing those fields, verify older data survives the update and exercise the new fields after B loads. Do not claim an older version stored fields it did not support. After B is published, reconnect, use the update check and leave the old app open long enough to observe the update state. A waiting update must not replace the running workout automatically. Finish/save the workout, close **every** Stride & Summit tab/window and the installed app, then reopen. Verify B's running label and offline files, unchanged saved records/preferences, and functioning guidance/menus. Go offline again and repeat a save/reopen. Do not uninstall, clear storage or change origin during this upgrade case.

If an unplanned interruption occurs before saving, record the actual behavior and verify draft/timer recovery rather than calling it an upgrade pass. Repeat the affected case after a corrective release; keep failed evidence with its retest reference.

## Completion rule and real blockers

Physical gates D01–D03 in [RELEASE_GATES.md](RELEASE_GATES.md) remain open until actual device evidence is recorded against the tested release. A document, an available cloud testing provider or a passing emulation suite is preparation only. No physical result is entered by this supplement.

The next required resource is controlled access to both physical phones, or an already-authorized real-device service that exposes the necessary Home Screen, offline network, app-dismissal and file-transfer controls. Unsupported remote-device capabilities stay blocked rather than being simulated and relabeled. Account/cloud cases additionally require the legitimate hosted-account prerequisites in the existing register. Nutrition, exercise and climbing approval require independent reviewers; these phone checks do not provide that approval.
