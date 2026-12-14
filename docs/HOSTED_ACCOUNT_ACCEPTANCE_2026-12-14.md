# Hosted account acceptance — December 14, 2026

**Status: blocked on authenticated configuration and two controlled test inboxes. Genuine invitation/signup, email delivery, recovery and account deletion have not passed.** The repository's [acceptance register](acceptance.json) remains authoritative; this record does not close its A01 gate.

## What was actually inspected

The December 14 read-only inspection targeted the dedicated **Stride-Summit** Supabase project `jclbqbanojfexayqxupy`, not a project belonging to another application. The project was healthy in `us-east-2`, on PostgreSQL `17.12.0.002`, in a Free-plan organization. Supabase's security, performance and health issue checks completed and returned no findings. This is a point-in-time provider check, not a certification.

An aggregate-only database query found **zero Auth users, zero confirmed users, zero anonymous users, zero active snapshots and zero Auth sessions**. No addresses, credentials, tokens or backup contents were read. These counts establish that legitimate hosted test accounts were not already available in this project.

The live GitHub application at commit `40d856b4fbfde6e815c98e16b4845e51cb57de39` was checked at **4:46:33 AM EST / 09:46:33 UTC**. The public application configuration matched its release digest. The read-only prerequisite run passed 15 checks and failed one:

| Server or application observation | Actual result | Meaning |
| --- | --- | --- |
| Client `publicSignup` | `false` | App hides registration; this does not restrict the server |
| Auth `disable_signup` | `false` | Intended invite-only server policy is not yet enforced |
| Auth `mailer_autoconfirm` | `false` | Email confirmation remains required |
| Email provider | Enabled | Password/email authentication is available |
| Anonymous sign-in | Disabled | Anonymous identities are not enabled |
| Public Auth health | HTTP 200 | Service responds; no account lifecycle is proven |
| Account deletion CORS | Exact GitHub origin allowed; unrelated test origin not authorized | Preflight works; no actual account was deleted |
| SMTP sender and delivery | Not verified | Public settings cannot establish delivery or sender configuration |
| Signup/invitation, recovery email, two-account isolation | Not run | Requires genuine controlled inboxes and actual accounts |

`tests/hosted_identity_preflight.py` returned **exit 1**, with `status: failed`; the open server signup policy is a failure, not a warning hidden behind a passing result. The report is written to `audit-results/hosted-identity-prerequisites.json`. Keep this report with the workflow or private acceptance evidence when rerunning; generated reports are not checked into source control.

The Supabase connector available during this pass can inspect the database, project, issues and functions. It has no Auth-settings or mail-administration operation. The owner-selected **Continue with ChatGPT** dashboard route currently requires a fresh owner sign-in. No administrative setting is claimed changed by this inspection.

## Prepared configuration, awaiting authenticated application

These are proposed settings for the existing invite-only pilot, not a claim that they have been saved. They require no Supabase plan upgrade.

| Setting | Intended value or action |
| --- | --- |
| [Allow new users to sign up](https://supabase.com/dashboard/project/jclbqbanojfexayqxupy/auth/providers) | Off for the invite-only pilot; verify the public API now reports `disable_signup: true` |
| Confirm email | Keep on; never autoconfirm test identities to bypass delivery acceptance |
| Anonymous sign-in | Keep off |
| [Site URL](https://supabase.com/dashboard/project/jclbqbanojfexayqxupy/auth/url-configuration) | `https://stride-summit-verified.modernferret3.chatgpt.site/`, after its public deployment and callback are verified |
| Exact allowed redirect | `https://stride-summit-verified.modernferret3.chatgpt.site/` |
| Migration-period exact redirect | `https://damiensandoval77-lang.github.io/Stride-Summit/`; retain only while the legacy app remains supported |
| [Custom SMTP](https://supabase.com/dashboard/project/jclbqbanojfexayqxupy/auth/smtp) | Approved provider, verified sender/domain, privately entered host/port/user/password, sender name **Stride & Summit** |
| Mail controls | Disable link rewriting/tracking for Auth links; confirm the provider's sender verification and SPF/DKIM/DMARC configuration |
| [Email rate limit](https://supabase.com/dashboard/project/jclbqbanojfexayqxupy/auth/rate-limits) | Set to the approved pilot volume and provider allowance; verify the actual value after configuration |
| [Test user invitation](https://supabase.com/dashboard/project/jclbqbanojfexayqxupy/auth/users) | Two explicitly selected, owner-controlled test inboxes; record real delivery and verification |

The application's `cloudRedirect()` returns its exact containing directory, including the trailing slash. Production allowlists should therefore use those exact paths. Avoid broad host or path wildcards.

Supabase's default SMTP service currently restricts recipients to organization team addresses, allows two messages per hour, and is not intended for production. A plan upgrade does not remove that default-mail restriction. Custom SMTP or a Send Email hook is supported on the Free plan, but the chosen mail provider has its own terms and limits. Do not grant beta testers organization access just to get mail delivered. See [Supabase SMTP requirements](https://supabase.com/docs/guides/auth/auth-smtp).

The current SMTP documentation also distinguishes setup paths: enabling custom SMTP in the dashboard changes the initial email limit to 30/hour; enabling it through the Management API leaves the existing limit in place until explicitly changed. Record the actual saved limit rather than assuming either value.

## Concrete acceptance sequence

Use the [A01–A11 matrix](PRIVACY_OPERATIONS.md#hosted-identity-acceptance) as the complete specification. Keep all private evidence outside the public repository. Use aliases **A** and **B** in sanitized reports.

1. Complete the dashboard sign-in and inspect the current settings before changing them. Save the intended invite-only policy, confirmation requirement, exact redirects and approved mail configuration. Record nonsecret settings and their UTC timestamps.
2. Run the read-only prerequisite collector against the actual candidate origin and full commit. It must exit zero before claiming the automated configuration prerequisites passed. A zero exit still does not prove SMTP, delivered email or signup acceptance.
3. Send the approved invitations to controlled inboxes A and B. Capture redacted delivered-message timestamps and sender authentication evidence. Open each actual message in a clean test browser, complete the password flow and sign in. Creating a database row directly or obtaining an administrative verification link does not demonstrate delivered mail.
4. Test a real recovery request for A. Observe delivery, open the one-time link on the approved origin, set a new password, confirm that the old password fails and the new one works, and verify local synthetic data and the encrypted-backup passphrase remain unchanged. Test reuse and expiry of actual links; confirm callback tokens disappear from the browser URL. Keep recovery links and tokens out of screenshots and logs.
5. Use the two provisioned test accounts to run `tests/hosted_accounts.py`. It checks genuine sign-in, ownership, cross-account denial, stale-revision refusal, refresh and session revocation, and fixture cleanup. It does not create accounts or send messages.
6. Opt into destructive deletion only for disposable account A after the other tests are complete. The runner then requires current-password confirmation, verifies A's sign-in stops working and B's snapshot survives. Confirm browser-local operation and local exports remain available separately.
7. Preserve the exact origin, application commit, operator/date/timezone, sanitized receipts and private evidence reference. Only close A01 when every required row has actual evidence and all material failures have been corrected and retested.

### Read-only collector

The collector accepts the live app URL and full release SHA. It only reads public release/configuration, Auth settings/health and account-deletion preflights. It does not read account data, register identities, request recovery or send email.

```bash
python tests/hosted_identity_preflight.py \
  --site-url https://stride-summit-verified.modernferret3.chatgpt.site/ \
  --expected-commit FULL_VERIFIED_APPLICATION_COMMIT
```

Use the actual full SHA from the candidate deployment. An owner-private host that redirects to sign-in fails the public-origin prerequisite; it must not be described as an accepted public beta.

### Dedicated-account API runner

Provide `STRIDE_TEST_EMAIL_A`, `STRIDE_TEST_PASSWORD_A`, `STRIDE_TEST_EMAIL_B` and `STRIDE_TEST_PASSWORD_B` privately through a protected local environment. Never paste them into a command transcript, public workflow input or repository file. Set the explicit test-only opt-in and exact origin before execution:

```bash
STRIDE_TEST_ACCOUNTS_ONLY=YES \
STRIDE_TEST_ORIGIN=https://stride-summit-verified.modernferret3.chatgpt.site \
python tests/hosted_accounts.py
```

The runner needs Python's `cryptography` package for the actual encrypted fixture. Missing credentials produce exit 2 and a `not_run` report. The A/B accounts must be distinct and initially contain no cloud snapshot. The optional `STRIDE_ALLOW_TEST_ACCOUNT_DELETION=YES` permanently deletes disposable account A; leave it unset until that explicit acceptance step is intended.

The runner writes `audit-results/hosted-accounts.json` without addresses, passwords, tokens or snapshot contents. Its source commit identifies the runner source; it is an API test and does not itself verify that a particular browser build was served. Keep the origin's release-identity report beside it.

## Runner defects corrected in this pass

The API runner previously printed a success statement before its cleanup finished. It also matched fixture deletion only by account and revision, which could delete a different snapshot if another window replaced it with the same revision between cleanup's read and delete.

The revised runner records intended fixtures before sending inserts, rejects HTTP redirects, conditionally deletes by the exact revision plus encrypted salt, IV and ciphertext, verifies absence afterward, and verifies session revocation before declaring success. A failed cleanup or unconfirmed revocation now fails the result. A replacement belonging to another writer is preserved and requires inspection. It supports the selected production origin instead of hardcoding GitHub.

`tests/hosted_accounts_safety_test.py` passed four isolated synthetic transport scenarios: successful cleanup, a dropped response after an insert committed, a concurrent replacement with a reused revision, and failed session revocation. These tests used no network and wrote their reports only inside temporary directories. They prove runner failure handling, not genuine hosted acceptance.

## Required resources still missing

| Resource | Why it cannot be replaced with automation results |
| --- | --- |
| Authenticated owner dashboard session or appropriately scoped administration access | Current connector has no Auth-settings write capability |
| Approved SMTP provider and verified sender/domain configuration | Public Auth settings cannot prove mail is configured, permitted or delivered |
| Two specified, controlled test inboxes and consent to send their test messages | Real signup/invitation and recovery acceptance require actual delivery |
| Secure test credentials after inbox verification | The API runner deliberately refuses to use nonexistent or bypass-created identities |

No account was created, message sent, SMTP credential read, paid service purchased or Auth policy changed by this pass.

## Primary references checked December 14, 2026

- [Supabase Auth general configuration](https://supabase.com/docs/guides/auth/general-configuration): server signup, email confirmation and anonymous-sign-in settings.
- [Supabase redirect URLs](https://supabase.com/docs/guides/auth/redirect-urls): Site URL fallback, allowed redirects and exact production paths.
- [Supabase custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp): recipient restrictions, provider setup and rate-limit behavior.
- [Supabase production checklist](https://supabase.com/docs/guides/deployment/going-into-prod): mail configuration, deployment and operational considerations.
- [Supabase changelog](https://supabase.com/changelog.md): current API/platform changes checked before implementation.
