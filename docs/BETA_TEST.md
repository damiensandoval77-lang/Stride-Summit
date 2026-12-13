# Physical-phone acceptance and encrypted transfer

**Status: prepared; no physical-device result is recorded.** Run on actual hardware against the published release. Browser emulation, a page reload, a closed tab and a terminated app process are distinct tests. Do not record one as another.

## Setup and evidence

Use a real iPhone with Safari and Android with Chrome in normal browsing mode. Also test the installed home-screen application on each. Record exact OS/browser versions, device model, display/text settings, mode and full release commit. Do not claim other versions are covered.

Use a clean test profile/device or first make a verified encrypted backup of existing information. This procedure intentionally replaces and deletes **test data only**. Use the display name `Acceptance Test`, invented workouts and a synthetic image containing a large letter A. No personal photos, email addresses, passphrases, tokens or passwords belong in screenshots, reports or this repository.

Open https://damiensandoval77-lang.github.io/Stride-Summit/ online. Navigate all five tabs and open the movement guide you will use. Complete the initial load before airplane-mode checks. Record the deployed release identity; reject a stale cached build before acceptance.

| Field | Value to record |
| --- | --- |
| Test ID | `PHONE-IOS-001` / `PHONE-ANDROID-001` |
| Tester | Private tester code |
| Started / finished | Date, time and timezone |
| Release | Full source commit and deployed identity |
| Hardware | Manufacturer/model |
| OS / browser | Exact versions |
| Mode/settings | Browser or installed app; text size, zoom, screen reader, low power |
| Evidence | Private screenshot/video reference, sanitized |
| Result | Not run / pass / fail / blocked; expected versus observed; defect ID |

## Checklist

Perform every row on both devices unless the row specifies a pair. [physical-device-results.csv](physical-device-results.csv) provides blank result rows.

| ID | Action | Required result |
| --- | --- | --- |
| P01 | Open online, navigate all tabs, install to home screen and launch from its icon. | Every section renders; no blank launch or clipped primary control. Record whether browser and installed app share state. |
| P02 | Onboard beginner Strength at Home, 3 sessions, plus beginner Running, 3 sessions; leave weight blank. | One calendar includes allocated sessions and a recovery day. Optional weight stays optional. |
| P03 | Move one pending session to a free day; reload. | Only the chosen appointment moves; saved dates persist. |
| P04 | Start strength, view its guide, enter one confirmed set and skip rest. | Correct exercise and actual entered set remain; skipped work is not invented. |
| P05 | Enable airplane mode and disable Wi-Fi. Navigate away/back, close the tab, reopen at the app URL. | Cached app opens; draft resumes with recorded set. |
| P06 | With a draft in the installed app, dismiss it from the app switcher/recent apps and relaunch offline. | Confirmed draft survives a real process dismissal. Do not clear site data. |
| P07 | Finish or save partial strength offline, then reopen. | History survives once with actual sets; partial is not mislabeled complete. |
| P08 | Start guided running online, go offline, pause/resume timer, background two minutes, return and save invented actual results. | Timer remains coherent; distance is not fabricated; saving requires explicit action. |
| P09 | Start another running timer, dismiss the process, relaunch offline. | Target and elapsed/paused state restore without duplication. |
| P10 | Create beginner climbing; repeat P08–P09 with invented data. | Timer, cues and explicit actual-result entry work offline. No real climbing is needed. |
| P11 | Cancel/start different workouts; start strength while a draft exists. | Existing draft cannot be silently replaced; cancel works. |
| P12 | Create meals, swap, choose two-night prep and generate groceries twice. | Compatible meals and consolidated quantities; no accidental duplicate groceries. |
| P13 | Change portions after generating groceries, then change diet/exclusions. | Stale quantities produce a warning; incompatible menus/groceries are cleared. |
| P14 | Open Progress after sample activities. | Dates, units, history and recap match inputs; unsupported comparisons do not invent improvement. |
| P15 | Use real photo/file picker for synthetic A image; reopen, view/compare, remove; cancel another pick. | Synthetic image persists, delete and cancel work. Record unsupported formats. |
| P16 | Return online, leave overnight, reopen offline. | Saved records and drafts remain available; record any OS eviction or required download. |
| P17 | Use enlarged system text/browser zoom, rotate screen and open keyboards in every form. | Labels, errors, focus and submit actions stay reachable; no horizontal trap. |
| P18 | Use VoiceOver/TalkBack and an available keyboard. | Meaningful labels, announced changes, accessible focus/dialog cancellation. Record manual defects. |
| P19 | Disconnect during cloud operations, reconnect, retry explicitly. | Failure preserves local data and does not claim cloud success. |
| P20 | In a spare test profile/device under storage pressure, attempt save/photo/export. | Failure is visible; existing data recoverable. Do not fill a personal phone or delete unrelated data; mark blocked if unavailable. |
| P21 | Change data in one app window and save from an older window. | Older window cannot silently overwrite; reload instruction works. |
| P22 | Retain synthetic records/draft across two actual release versions. | New identity/assets load consistently and records remain valid. Reload alone is insufficient. |
| P23 | Clear local test data and relaunch; inspect history/photos/drafts. | Local app data clears; exported files and cloud data remain separate controls. |

## Transfer in both directions

Run **iPhone → Android**, then **Android → iPhone**, using different invented records. Give the receiver an independent `Receiver Sentinel` record before each sequence so failed-import preservation is observable.

1. Finish/save partial workouts. Export encrypted data with a unique test passphrase. Locate it in the OS Files/Downloads app. Record file name, size and SHA-256 if available; keep the passphrase outside evidence.
2. Transfer through an operator-controlled file channel and use the receiving phone's file picker. Never publish customer backup files or photos.
3. Import with a wrong passphrase. Verify rejection and unchanged sentinel/history/photos.
4. In a copy of the synthetic file, change one ciphertext character while keeping valid JSON. Import using the correct passphrase; rejection must preserve receiver data. Never edit the only copy.
5. Import the intact file with the correct passphrase, then cancel replacement. Sentinel remains.
6. Repeat and approve replacement. Compare saved records field for field: IDs, dates/units, plan weeks, food settings, menu/groceries, profile, photo count and content. Active drafts/timers are intentionally excluded.
7. To establish exact equality, privately export plain JSON from the synthetic source and restored phone; compare parsed JSON ignoring object-key order, then delete temporary plain files. Visual counts alone are not an exact data comparison.
8. On the restored phone, enable airplane mode and disable Wi-Fi. Complete another invented workout, dismiss the app and reopen offline. The new record survives once.
9. Repeat the opposite direction. Clean up test data and files after retaining sanitized evidence.

## Pass rules

Each P01–P23 case needs a result on each target phone. A blocked storage, release-update or screen-reader check remains open. Both transfers need exact equality, failed-import preservation and post-restore offline operation. Data loss, unintended overwrite, cross-account exposure, false save success or blocking accessibility defects prevent acceptance. Cosmetic defects need an owner and disposition; do not remove checks to inflate the pass rate.

This procedure tests software using synthetic interactions. It does not require a tester to physically perform prescribed exercise. Professional content review is separate in [COACH_DIETITIAN_REVIEW.md](COACH_DIETITIAN_REVIEW.md).

## Historical automated evidence

`f827a013ab65778fbd9c7153a96b52a265c52129` passed [production run 49129568155](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49129568155). The corrective release `add24ce1eb6de2c764bb9f5eb6c6b4fa5f4956b3` subsequently passed [run 49130358567](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49130358567). These establish historical automated baselines, not physical-phone approval or acceptance for a later candidate. Record the current production run and release identity when executing this script.
