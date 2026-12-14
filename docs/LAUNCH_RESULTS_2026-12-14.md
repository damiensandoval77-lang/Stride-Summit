# Stride & Summit — verified launch work, December 14, 2026

## Outcome

The dedicated public application is live at **https://stride-summit-verified.modernferret3.chatgpt.site/**. Its application commit is `40d856b4fbfde6e815c98e16b4845e51cb57de39`. The new hosting and acceptance tools are committed on main at `6388267be5a3f92960531054f14f284b49d2e85e`.

The dedicated origin passed **319 functional checks and 48 file-digest checks**. A separate bounded production traffic run returned **626 expected responses with zero unexpected responses and zero dropped offers**. These are different measurements; they are not combined into a percentage.

Actual phones, delivered account emails, independent reviewers, beta participants, commercial legal approval and authenticated high-traffic capacity have **not** passed. Prepared scripts and automated browser emulation do not close those requirements. The [acceptance register](acceptance.json) retains the open gates.

The normal verification and deployment run also completed successfully: [run 49261200220](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49261200220) passed all four jobs. The original GitHub Pages address now serves application commit `6388267be5a3f92960531054f14f284b49d2e85e` and passed **609 live functional/stress checks, 48 live file digests and nine browser-process restarts**. Its last offline report completed at **5:18:10 AM EST**. All reported running versions matched that commit; release identity required no retry.

Those 609 checks comprised 140 live workflows, 190 regression cases, 66 training edges, 44 progress edges, 30 meal details, 92 concurrent local-storage checks, 28 large-profile checks and 19 offline backup checks. Before deployment, the run also passed the program matrix (86,400 prescriptions, 3,960 option cases and 516 semantic checks), the meal matrix (165,923 assertions, 2,520 weekly menus and 9,594 swaps), 163 general browser checks, 39 synthetic cloud-browser checks and eight automated accessibility scans. None of these results represents a physical phone or a genuine hosted email lifecycle.

The dedicated origin intentionally remains on the separately verified application commit `40d856b`. The latest main changes concern deployment tooling, test harnesses and evidence; browser application source has not been changed by this launch work. Do not mix the two release identities when reading their reports. The [legacy production evidence](audit-evidence/2026-12-14/launch-closure/legacy-production/) preserves its nine JSON reports, workflow job record, artifact metadata and downloaded ZIP.

## Work completed and verified

### Dedicated hosting and an actual defect corrected

The app now has its own HTTPS hostname. This is a free platform-provided address; no custom domain was purchased.

The first publication changed the homepage by injecting an extra script. That broke the application's exact-byte offline integrity check. The attempted static `_headers` correction was ignored by this hosting path. Both failed observations are preserved in the earlier evidence, rather than counted as successful publications.

The corrected publication uses the platform's standalone Worker support to return the exact verified application assets, with explicit `no-transform` cache control and security headers. The Worker build passed 874 route, byte and header assertions and eight compiler edge cases. Native deployment status was successful at **5:00:20 AM EST on December 14**. All 48 live asset digests matched. A fresh live browser separately displayed “Offline files are saved and verified in this browser.”

The publication record, hosting version, source commit and Worker digest are in [dedicated-release.json](dedicated-release.json). This hosting change preserves the application release; it does not imply a new professional approval.

### Live workflows and exact data migration

[Dedicated acceptance run 49261200157](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49261200157) succeeded.

| Live report | Passing functional checks |
| --- | ---: |
| General app workflows | 140 |
| Training edge cases | 66 |
| Progress edge cases | 44 |
| Meal details | 30 |
| Offline encrypted backup on the dedicated origin | 19 |
| Bidirectional migration between the original and dedicated origins | 20 |
| **Total** | **319** |

The two browser families were Chromium with Pixel 7 emulation and WebKit with iPhone 13 emulation. Every functional report explicitly records `physical_devices: false`.

The dedicated offline suite used **nine browser-process restarts**. The separate migration suite used **ten restarts**. Workouts, meals, favorites, pinned meals and a synthetic photo survived exact restoration. Incorrect passphrases and tampered backups were rejected. Offline strength, running and climbing continued after restoration.

Migration ran from the original GitHub origin to the dedicated origin, then back to an independent profile on the original origin. All 13 recorded app openings in that migration observed the expected full commit. The original synthetic source profile was reopened offline and remained exactly unchanged. This is test evidence, not a claim that the user's own phone records have already been migrated.

**For an existing user:** export an encrypted backup on the original site; restore it on the new site; check the restored records and a workout before relying on the new installation. Data stored by one address does not automatically appear under a different address. Keep the original installation and backup until the actual transfer is checked.

The [dedicated evidence directory](audit-evidence/2026-12-14/launch-closure/dedicated/) preserves the downloaded JSON reports and original ZIP. Use `dedicated-release-identity.json` for the new host's identity; the generic `release-identity.json` in the migration artifact identifies the original GitHub source.

### Measured public-host capacity baseline

[Capacity run 49261200230](https://github.com/damiensandoval77-lang/Stride-Summit/actions/runs/49261200230) succeeded from GitHub Actions in Azure centralus, **5:05:45–5:08:08 AM EST**.

| Workload | Rate | Responses | p95 latency |
| --- | ---: | ---: | ---: |
| Application files | 2 requests/sec | 60 | 109.20 ms |
| Application files | 5 requests/sec | 150 | 100.73 ms |
| Application files | 10 requests/sec | 300 | 94.60 ms |
| Public service health and expected access denial | 1 request/sec | 10 | 179.14 ms |
| Public service health and expected access denial | 2 requests/sec | 20 | 146.69 ms |
| Public service health and expected access denial | 3 requests/sec | 30 | 118.18 ms |

The complete run comprised 570 workload requests plus 56 release/control checks. There were 594 HTTP 200 responses and 32 expected HTTP 401 denials; all 626 matched the expected result. It transferred 29,946,811 body bytes in 143.311 seconds. The release remained unchanged and all 48 file digests matched. Seventeen harness safeguard tests also passed.

The observed peak was **two in-flight requests**. Ten requests per second is not ten simultaneous users. This short, bounded public workload does not establish maximum capacity, a long soak, authenticated snapshot throughput or the provider's remaining CPU/database headroom. Those measurements need controlled real accounts, representative encrypted snapshot writes/reads and an agreed demand profile on a suitable test deployment.

The initial local attempt timed out on one manifest request before any response or load phase. Its failed result remains in [the original transport receipt](audit-evidence/2026-12-14/capacity-baseline-local-transport.json). It is not evidence of a server capacity failure. The independent CI run passed without relaxing thresholds. No repeated traffic ramp was used to hide that observation.

The [capacity evidence](audit-evidence/2026-12-14/launch-closure/capacity/) contains the original report ZIP, digest verification and recomputed summary. Response headers did not establish cache-hit behavior, so no cache-hit rate is claimed.

## Hosted account blocker found

The read-only project inspection found no real accounts, confirmed users, snapshots or sessions at the time of inspection. The email/provider lifecycle therefore remains untested.

Both origin-specific prerequisite checks passed **15 of 16** checks. The failed check is material: **the Auth server still permits new signups while the application hides public registration**. The client's `publicSignup: false` does not enforce an invite-only server policy. Email confirmation remains required, and anonymous signup is disabled.

The dashboard browser requires a fresh owner sign-in. The Supabase connector can inspect the project and database but exposes no supported write capability for these Auth/email settings. The prepared account plan covers the server signup policy, the exact two origin redirects during migration, an approved sender and two controlled inboxes. Actual delivered confirmation/invitation messages, recovery, two-account isolation and deletion must then be observed.

The default Supabase mail service is restricted to project-organization addresses and has a small sending limit; it is not a general public-beta email-delivery solution. See the [official SMTP documentation](https://supabase.com/docs/guides/auth/auth-smtp). Do not add testers as organization administrators merely to receive authentication mail. No SMTP credentials, emails, account invitations or password changes were created in this pass.

The real-account test harness was tightened so cleanup matches the exact inserted encrypted fixture and revision; it refuses to declare a pass if fixture cleanup or session revocation is unconfirmed. Four local safety tests passed. A missing real-account setup remains `not_run`, not a synthetic substitute for email acceptance.

## Human acceptance ready for execution

The current [review ZIP](review-packets/stride-summit-review-40d856b4-dedicated.zip) is frozen to the same application commit served at the dedicated address. All 39 manifest-covered members were independently hashed, and the ZIP integrity check passed.

| Assignment | Prepared handoff | Still required |
| --- | --- | --- |
| Actual iPhone and Android | 66 physical execution rows, including both backup directions, Home Screen installation, offline/overnight recovery and version update | A tester with actual devices and recorded outcomes |
| Exercise and running | Programming scope and 18 movement guides | Verified qualified reviewer, findings, corrections and written disposition |
| Climbing | Drill/risk scope and instruction boundaries | Appropriately qualified independent instructor review |
| Registered dietitian | All 44 meals, 12 snacks and nutrition/fueling rules | Verified RD/RDN review, corrections and final disposition |
| Adult beta | Participant-information draft and empty structured session form | Real consenting participants, observations and resolved material findings |
| Commercial privacy/legal | Data map, operations/claims/content-review scope and quote draft | Confirmed business facts and qualified counsel's written review |

There are **91 pending professional review rows**. None has been marked approved. No reviewer has been hired or contacted, no participant has been invented or recruited, and no provider subscription or custom domain has been purchased.

The [execution packet](LAUNCH_EXECUTION_PACKET_2026-12-14.md) supplies candidate contacts for Domenic Angelino, Sarah Kiel Nutrition, Ryan Shipp / Levitation and Sumner Privacy Law, plus prepared quote requests. Their public credential claims and availability are not yet independently verified. A sender contact, permission to send the specific requests and a review budget are still needed before engagement. Physical-device cloud options were researched, but their exact installed-PWA file-transfer and overnight limitations prevent treating them as already-available acceptance.

## Remaining gate status

| Gate | Status at this report |
| --- | --- |
| Dedicated public hosting and browser migration | **Software checks passed**; account redirect/lifecycle portion remains open |
| Actual iPhone, Android and phone-to-phone transfer | **Not run** |
| Genuine account signup/invitation, delivered mail and recovery | **Blocked** by dashboard sign-in, server policy and mail/inbox setup |
| Independent exercise, climbing and RD approval | **Not run** |
| Real adult beta | **Not run** |
| Commercial privacy/legal approval | **Not run** |
| Bounded public traffic baseline | **Passed** |
| Authenticated/high-traffic capacity | **Not established** |
| Subscription payments | **Postponed**, as requested |

The immediate next action is owner authentication in the prepared Supabase browser handoff. The remaining external assignments also need the approved inbox/contact details, actual phone operator and scoped review/outreach budget. Automated checks do not provide those human or account-owner decisions.

## Evidence integrity and retention

The accompanying [manifest](audit-evidence/2026-12-14/launch-closure/manifest.json) records each retained file's SHA-256. The report and sanitized evidence are on an audit-only branch derived from main `6388267`; no new application deployment is implied by this evidence commit. GitHub Actions links identify the independently completed runs and preserve their own artifact metadata.

| Downloaded artifact | SHA-256 |
| --- | --- |
| Dedicated origin evidence, 9,477 bytes | `9bc8068b9fa1f8f8f541be3b6b401c52e0e55ba202171d64e60db30917d50d41` |
| Capacity evidence, 16,711 bytes | `93e441756c18bfef79b2ddac46b08ff0041498ed6c0aa44b6aa45c866f93d4e2` |
| Latest original-site production evidence, 17,667 bytes | `7a1a31bd60d755efba4a6c551a702e6b5536d31593be9193579b35ad0041f41b` |
| Reviewer handoff, 206,186 bytes | `56393a5dcb87ba021ace92279efeff110e61ece0917561bd672f7cd0e0519fe2` |

