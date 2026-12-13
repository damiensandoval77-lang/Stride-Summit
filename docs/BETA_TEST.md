# Invite-only beta acceptance
Do not enable open signup or payments yet. Use only sample data until a real-device pass.
- Open https://damiensandoval77-lang.github.io/Stride-Summit/ on a real iPhone (Safari) and Android (Chrome); install to home screen.
- Create 3 strength + 3 running sessions; verify one coordinated calendar and a rest day. Move a workout and confirm other appointments remain.
- Complete one strength set, turn airplane mode on, close the app, reopen and resume. Complete and save the workout offline. Repeat a timed run/climb including pause, close and reopen.
- Create a sample meal plan; swap by quick preparation, budget and pantry; repeat a dinner for two nights. Verify groceries show consolidated ingredient quantities.
- Open Progress; verify weekly recap and completed sessions, no invented improvements.
- Export encrypted data with a unique test passphrase. Transfer to second physical device; confirm wrong passphrase preserves existing data, correct passphrase restores exact sample data.
- Confirm VoiceOver/TalkBack, enlarged text, touch targets, keyboard and offline error recovery. Record device, OS, build, expected vs actual results; do not send personal photos or passwords.
- Cloud: configure production email and approved redirects, invite two legitimate test accounts, verify login/restore/delete/isolation; do not share secrets or bypass signup controls.
- Professional review: qualified coach checks movement and training guidance; registered dietitian reviews portions, exclusions, grocery conversions and recipes. Record signoff with version.
Only advance to public registration after the above passes. No payments until a deliberate launch decision.

Automated counterpart: `python tests/beta_restore.py --local` (predeployment) and `python tests/beta_restore.py` (public release). Uses two isolated mobile browser engines; offline close/reopen, three sports, encrypted backup, tampering and wrong passphrase rejection, exact transfer of synthetic data/photo, second offline workout. Physical-device pass remains separate. See docs/COACH_DIETITIAN_REVIEW.md for reviewer scope and sign-off fields.

## Verified baseline (2026-12-13)
Commit f827a013ab65778fbd9c7153a96b52a265c52129; production run https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49129568155. All four jobs passed. The published site passed 48 Chromium and 48 WebKit smoke checks, plus the independent-context offline and encrypted-transfer test with synthetic workouts, meals and photo. Wrong passphrase and tampered ciphertext were rejected. The periodic production health job now repeats the transfer test. These results are not physical-device or professional sign-off. Do not fill the following acceptance record until actual evidence is available.

| Gate | Evidence required | Status |
| --- | --- | --- |
| Physical iPhone | OS/model, install and offline reopen, save, export, accessibility | Open |
| Physical Android | OS/model, restore exact sample data, offline save, accessibility | Open |
| Independent coach | Verified credentials, version-specific guidance review and sign-off | Open |
| Climbing safety | Qualified instructor review and sign-off | Open |
| Dietitian | RDN review of adequate energy, portions, exclusions and recipe references | Open |
| Hosted identity | Production email/redirects, two legitimate accounts, sync and recovery | Open |
| Invite-only beta | Consenting adult testers, de-identified feedback and documented resolution | Open |

Payments and public account signup remain closed. Use the actual reviewed release commit when recording sign-off.
