# Privacy, account and incident operations — review draft

**Status: operational draft; not counsel-approved terms or a legal-compliance certification.** Prepared December 13, 2026. The owner must complete the named fields and obtain appropriate review before commercial launch. This file must not be presented to customers as a finalized legal policy.

## Owner decisions still needed

| Field | Current status |
| --- | --- |
| Legal operator / business address | Owner to confirm; do not infer an LLC from earlier naming ideas |
| Public privacy/support/security contact | Owner to select an actively monitored address |
| Launch jurisdictions and audience | Adult educational preview; commercial markets not approved |
| Dedicated app origin | Separate owner-private static host published; new-origin account, offline and migration acceptance remains open |
| Auth mail provider / sender / domain | Owner configuration and actual delivery evidence needed |
| Server signup policy / dashboard access | Observed `disable_signup:false`; configure the intended invite-only policy after the owner completes Continue with ChatGPT sign-in |
| Supabase region, contracts, backups and log retention | Verify provider configuration; do not publish assumed settings |
| Account and incident administrators | Owner to name; least access needed; MFA for administrators |
| Retention schedule and deletion response commitments | Owner/counsel to approve; do not promise unimplemented deadlines |
| Public claims and final privacy/terms text | Review pending |
| Billing | Postponed; no active subscription terms or payment collection in this app |

## Data inventory and observed flow

| Data | Location / recipient | Purpose and control | Retention / deletion boundary |
| --- | --- | --- | --- |
| Display name, goals, dietary preferences, optional weight | Browser `stride-summit-v1` | Local planning and display | Until local clear, browser/OS eviction or restore replacement; no app-at-rest encryption |
| Training plans, saved workouts, recovery, historical meals, groceries, measurements | Same local record | History, suggestions and progress | Same as above; old historical meal entries remain in backups even though food logging is no longer a main feature |
| Optional photos | Compressed JPEG data inside local record | Local photo journal | User deletion/local clear; any exported copy remains separate |
| Active strength draft | `stride-summit-draft-v2` | Resume confirmed sets | Local only; excluded from completed-data exports |
| Endurance timer | `stride-endurance-timer-v1` | Pause/resume guided session | Local only; excluded from completed-data exports |
| Last acknowledged local snapshot and opaque revision | IndexedDB `stride-summit-local-commits-v1`, `commits` store | Prevent a window with stale localStorage from overwriting a newer save; preserve the previous acknowledged values during a failed save | Replaced on each successful local mutation, including reset; not separately encrypted; browser site-data clearing also removes it |
| Downloaded plain or encrypted backup | User-selected Files/Downloads location and transfer channel | User-controlled export/restore | App cannot delete an already downloaded or independently shared file |
| Email and account authentication material | Dedicated Supabase Auth service on explicit account action | Authentication, invite/recovery and account administration | Provider-managed; verify account deletion, retention and backup rules |
| Access/refresh session tokens | App memory during authenticated session | Authorized API calls | No persistent app token storage; verify sign-out/expiry/revocation behavior on the tested release |
| Backup passphrase and derived key | Browser memory during encrypt/decrypt | Encrypt before upload/export; decrypt locally | App does not save or transmit passphrase; losing it prevents decryption |
| Encrypted cloud snapshot | `stride_snapshots` in dedicated Supabase project | One explicit snapshot per account | Replaced or deleted by authorized action; account ID, revision, envelope length and timestamp remain visible metadata |
| Web-request metadata | GitHub Pages/hosting provider | Delivery and technical operation | Provider settings/policy; verify actual retention and processing locations |
| Auth email and delivery metadata | Configured mail provider | Invites, verification and recovery | Mailboxes and provider logs are separate from app data; verify retention |
| Third-party research/resource visits | External site after user follows a link | Optional source/guide access | Subject to that site; exercise images in the app are served locally |
| Support/beta reports | Owner-selected private system, not public repository | Defect resolution | Use synthetic or minimized reports; approve retention before collecting personal reports |

There is no app advertising tracker, analytics call, wearable integration or live AI request in the audited baseline. This is a current code observation, not a promise that hosting providers keep no request logs. Any added SDK/provider or data use requires an updated inventory, disclosure and review.

### Dedicated-origin gate

`https://damiensandoval77-lang.github.io/Stride-Summit/` has the origin `https://damiensandoval77-lang.github.io`. Different repository paths under that host do not isolate `localStorage`. Browser-origin boundaries use scheme, host and port, not pathname ([MDN](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy)). A vulnerability or untrusted script in another app on that origin can therefore endanger locally stored Stride & Summit records.

The separate owner-private static host [stride-summit-verified.modernferret3.chatgpt.site](https://stride-summit-verified.modernferret3.chatgpt.site) published successfully on December 13, 2026 at 3:38:24 PM EST (20:38:24 UTC). Its 41 staged static files matched canonical application commit `df03541b18b81d555fb83d1414f00dd99148f194`. [The acceptance register](RELEASE_GATES.md#dedicated-hosting-prepared) records the Site source and deployment identifiers. The current public GitHub address and the older private Sites prototype, including its database and uploads, remain intact.

S01 remains open: approved auth redirects, origin-specific account behavior, live headers, service-worker/offline behavior and encrypted migration still require acceptance on the new origin before a personal-data beta or commercial launch. Browser-local records do not automatically move between origins; use a verified encrypted export/restore and retain the original until comparison succeeds. A dedicated path, cache name or local-storage key prefix is not isolation. Publishing this owner-private host does not make it public or establish account/offline acceptance.

### Encryption boundary

Encrypted snapshots protect their content in files/cloud storage if the key remains private; they do not separately encrypt local history, secure an unlocked phone, conceal account metadata or protect against hostile code running in the page. Avoid claiming universal encryption, zero access by every possible actor, HIPAA compliance or certified security based only on Web Crypto and RLS tests.

## Account engineering status

The candidate implements neutral recovery responses, verified recovery/invite callbacks with immediate URL-token removal, password confirmation, current-password reauthentication, in-memory token refresh and explicit expired/offline states. An authenticated server endpoint for account deletion and global session revocation has been deployed; its anonymous/preflight checks do not prove an actual account deletion. The UI requires typed `DELETE` and the current password. Local records and downloaded exports remain separate. Client `publicSignup` stays false, which hides the UI action but is not a server registration restriction.

`tests/hosted_accounts.py` can exercise two dedicated test accounts provided privately; it does not provision accounts or send email, and refuses fixtures that already contain a cloud snapshot. Do not store test credentials in this public repository. Successful synthetic client/server tests are distinct from real mail delivery and the hosted two-account acceptance record.

### Observed auth configuration and remaining prerequisite

On December 13, 2026, the hosted `/auth/v1/settings` response reported `disable_signup:false` and `mailer_autoconfirm:false`. The service therefore does not advertise a disabled-signup policy; hiding registration in the app with `publicSignup:false` does not enforce an invite-only backend. Email autoconfirm is disabled, which does not prove that verification/recovery mail is configured or delivered. An earlier project inspection found zero users; that is a historical count, not evidence of a signup restriction.

Dashboard administration is currently unavailable until the owner completes **Continue with ChatGPT** sign-in. After authenticated access, configure the actual server-side signup policy appropriate to the intended invite-only pilot, retain email confirmation, verify the approved production Site URL/exact redirects and mail provider, and record sanitized settings plus behavior. Do not weaken confirmation or create bypass identities to make acceptance pass. Do not state the service is invite-only or that a setting was changed based solely on the client flag or this draft.

## Hosted identity acceptance

Use two owner-controlled legitimate test inboxes and synthetic data. Sending test mail/invites requires the owner's selected recipients and authorization. Do not create disposable identities behind signup restrictions or weaken email confirmation to make a test pass.

| ID | Test | Required evidence |
| --- | --- | --- |
| A01 | After authenticated dashboard access, configure production Site URL, exact allowed redirects, approved sender/SMTP and the actual server signup policy for an invite-only pilot. | Sanitized server settings and verified deployed callback; show that uninvited public registration is restricted by the service, not merely hidden in UI. Keep confirmation enabled. No secrets. |
| A02 | Invite or register Account A and Account B through the approved flow; receive and complete verification. | Timestamped delivered messages and completed sign-in, with recipient identifiers redacted. |
| A03 | Wrong credentials, invalid/expired/reused invite or recovery link; offline and rate-limit errors. | Clear failure, no unintended account/session or data replacement. |
| A04 | Request recovery for an existing and unknown address. | Neutral user-facing outcome; only owned inboxes used; no account enumeration in UI. |
| A05 | Open actual recovery mail, set a new password, confirm old password fails and new password works. | Correct origin, callback tokens removed from visible URL/history, saved local data unchanged. |
| A06 | Upload A's synthetic encrypted snapshot; use B to read/update/delete A's identifier through the authenticated API. | All cross-account operations denied or return no matching data; B's own operation still works. |
| A07 | Use two sessions for A, observe revision, change snapshot in one, try stale replacement from the other. | Stale write refused; exact newest snapshot preserved. |
| A08 | Restore A's snapshot on a second device, with wrong-passphrase and correct-passphrase paths. | Wrong passphrase preserves local data; correct restore equals synthetic source. |
| A09 | Expire/refresh a session, sign out, revoke sessions, reload, and retry operations. | No unauthorized operation after revocation; clear offline/expired state; no persistently stored token. |
| A10 | Delete cloud snapshot, separately close the account and try prior sessions/refresh credentials. | Exact stated deletion scope; linked active snapshot removed; access denied; provider retention noted. |
| A11 | Return to local-only operation after account deletion or outage. | Local export remains available; local history is neither lost nor uploaded without an explicit action. |

Reference: [Supabase password authentication](https://supabase.com/docs/guides/auth/passwords) and [SMTP requirements](https://supabase.com/docs/guides/auth/auth-smtp). A mocked API cannot establish mail delivery or provider configuration.

## Deletion and export procedure

1. Identify the requested scope: local browser, one cloud snapshot, entire account, downloaded files or support records. Authenticate a request through an approved channel; do not ask for passwords, backup passphrases or decrypted exports.
2. Offer an optional export before destructive action, without making retention a condition of deletion. Local app controls can export synthetic/own data; staff should not decrypt customer backups.
3. For local deletion, use the app's clear control and verify history, preferences, photos, draft and timer on that browser. Other devices have their own local state.
4. For cloud-copy deletion, use the authenticated control for the current account and verify absence. Record only request ID, time, scope and result, not the envelope or password.
5. For full account closure, use the authenticated server-side account-management mechanism when deployed and verified. Never add administrative credentials to the browser. Verify the account and its active linked data are removed and old sessions cannot access or recreate records. If the mechanism is unavailable, escalate to the named owner; do not display a false success.
6. Explain that downloaded files, other devices and recipients' copies remain outside the app's deletion reach. Provider backups/logs follow verified retention rules; do not promise immediate deletion from every backup without evidence.
7. Retain minimal evidence of fulfillment under the approved retention schedule. Counsel/owner must set response deadlines based on actual launch jurisdictions.

## Retention proposal requiring approval

Local-only records are user-controlled. For the initial pilot, avoid central collection of health records or photos. Collect coded usability findings and synthetic screenshots. Before inviting testers, set exact periods for invitation records, feedback, account inactivity, support attachments, cloud snapshots, backups, auth logs and security records; establish a tested deletion job if an automated period is promised. A draft number without an implemented mechanism is not a retention policy.

## Incident procedure

1. Record discovery time, affected service/release, how the issue was observed and whether access/data integrity is continuing. Preserve sanitized logs and affected commit/configuration without copying unnecessary personal content.
2. Contain the specific issue: suspend the affected endpoint/feature, revoke exposed credentials or sessions, and preserve evidence. Keep unaffected local export available when feasible. Use the named incident owner and provider support channels.
3. Determine affected data, accounts/time window and whether disclosure/acquisition occurred. Assess authentication metadata, local unencrypted records, encrypted snapshots and key exposure separately. Do not assume encryption makes all incidents harmless.
4. Obtain qualified legal assessment of applicable notification duties, timing and jurisdictions. [FTC guidance](https://www.ftc.gov/business-guidance/resources/complying-ftcs-health-breach-notification-rule-0) explains that some consumer health apps outside HIPAA may have breach-notification obligations. Applicability to this product has not been legally determined.
5. Prepare accurate communications and have the owner/counsel approve recipients/content. Do not contact users, regulators or the media automatically from this checklist.
6. Correct and independently retest the problem, record restoration and follow-up preventive work, and review whether prior acceptance evidence remains valid.

Incident fields: ID; discovery and containment times with timezone; owner; release; observed facts; data categories; affected population estimate and uncertainty; evidence references; legal assessment; notification decisions; corrective commit; retest; closure. Store the record privately; public issues must not contain personal information or credentials.

## Review sources and public claims

[FTC mobile-health best practices](https://www.ftc.gov/business-guidance/resources/mobile-health-app-developers-ftc-best-practices) inform data minimization, authentication, provider review and incident/contact procedures. [HHS covered-entity guidance](https://www.hhs.gov/hipaa/for-professionals/covered-entities/index.html) describes HIPAA's entity-based scope; merely being a fitness application is not a compliance determination. Counsel must assess federal and applicable state consumer-health/privacy requirements, accessibility, images/content licensing, claims, terms and any future subscriptions. Sources were checked December 13, 2026; recheck at launch.
