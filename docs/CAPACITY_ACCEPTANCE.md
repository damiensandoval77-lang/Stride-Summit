# Capacity acceptance

## What this can establish

`tests/capacity_baseline.py` measures a fixed, bounded traffic profile on the dedicated app origin. It checks full JavaScript, stylesheet, nutrition, image and landing-page responses against the exact published release. It separately checks Auth health and the rejection of anonymous snapshot reads. It does not create users, send email, sign in, mutate the database or read an authenticated person's records.

A passing report establishes that this specified profile worked from one runner at the recorded time. It does **not** establish a maximum number of simultaneous users, an authenticated backup throughput limit or high-traffic commercial readiness. The report deliberately keeps `high_traffic_capacity_passed` and `authenticated_backup_capacity_tested` false.

The app calculates plans and stores local workouts in the browser. Public assets are delivered by a CDN. Cloud snapshots and account operations use a separate Supabase service. Those systems need separate evidence; a cached `release.json` or a denied API call cannot represent the complete workload.

## Fixed production baseline

| Part | Offered traffic | Request budget | Meaning |
| --- | --- | ---: | --- |
| Release preflight | At most two asset starts per second | 50 | Release manifest, all 48 published file digests and the actual landing route |
| Static phase 1 | 2 requests/second for 30 seconds | 60 | Full app-response mix, at most 10 requests in flight |
| Static phase 2 | 5 requests/second for 30 seconds | 150 | Same response mix and concurrency ceiling |
| Static phase 3 | 10 requests/second for 30 seconds | 300 | Same response mix and concurrency ceiling |
| Public API preflight | One health and one denied read | 2 | No sign-in or database mutation |
| Public API phases | 1, 2 and 3 requests/second, each for 10 seconds | 60 | Alternating health/denial responses, at most 3 in flight |
| Public API postflight | One health and one denied read | 2 | Confirms the public checks still work |
| Release postflight | Manifest and actual landing route | 2 | Rejects a changed release or landing page |
| **Complete all-mode run** | **570 workload requests plus 56 control/identity requests** | **626** | **Requests, not user sessions or page views** |

The response-byte ceiling is 96 MiB, including reserved in-flight responses. There is a 650-request ceiling and a 210-second scheduling deadline. Socket operations time out after five seconds; in-flight requests drain after a stop. The workflow itself has a five-minute timeout. No load retries or per-request cache busters are used. Only the before/after release-manifest checks request cache revalidation. All assets have been requested during preflight; inspect the recorded cache headers to distinguish actual cache hits, misses and dynamic responses. This is not a forced cold-cache measurement.

Ten requests in each static mix contain two landing pages, two full application JavaScript responses, one stylesheet, one nutrition library, one PWA script, one training-fuel script, one exercise image and one install icon. Each complete body is verified. The report records the complete installation's payload size and the actual request/byte mix. It does not divide a tiny metadata response into a fictional number of users.

Pacing is open-loop with no waiting request queue. If a runner cannot offer traffic on time or the in-flight ceiling is full, it drops and reports that offer rather than catching up with a burst. Any dropped offer fails that stage. The baseline also requires zero unexpected responses and a p95 of at most 1,000 ms for static responses or 1,500 ms for public API responses, including connection setup and complete-body download. These are this baseline's acceptance thresholds, not a user-facing performance guarantee.

## Stop conditions and evidence

- HTTP 429, a redirect/login gate, wrong release bytes or unexpected anonymous access stops new traffic immediately. Already dispatched requests can finish within the configured bounds.
- Three consecutive unexpected responses, or an unexpected-response rate above 5% after 20 observations, stops the run. A failed stage prevents escalation to the next stage.
- Request, byte, response-size and scheduling limits stop the run. A source/manifest mismatch fails preflight before the ramp begins.
- Reports preserve failed/missing stages, offered and achieved rates, dropped offers, peak in-flight requests, p50/p95/p99, status counts, transferred body bytes and a restricted set of public cache headers. They contain no API keys, cookies, bearer tokens, passwords or response bodies.

`python tests/capacity_harness_test.py` checks these safeguards against a loopback server, including rate limits, redirects, privacy boundaries, partial/oversized responses, byte reservations and overload without a queued burst. These are harness checks; they are not a production capacity result.

## Execute an approved baseline

1. Publish the exact engineering candidate on the dedicated **public** origin and complete the ordinary release/browser acceptance first.
2. Inspect the project plan, quotas and current service health. Avoid running during a deployment or an existing incident. Confirm there are no concurrent manual load runs.
3. Preview the complete budget with `python tests/capacity_baseline.py` (no traffic).
4. The reviewed publication push executes **Bounded production capacity baseline** once, using `docs/dedicated-release.json` and the complete `all` scope. Only a push to `main` that changes `.github/workflows/capacity-baseline.yml` triggers this run; ordinary application/documentation pushes and schedules do not. Later runs can be dispatched manually with the exact application SHA already on that origin. A concurrency group prevents overlapping workflow runs. Alternatively run `python tests/capacity_baseline.py --execute --expected-commit FULL_SHA` from the matching checkout.
5. Inspect `bounded-capacity-evidence/capacity-baseline.json`, the provider's service health and any relevant server metrics. Retain failures; do not repeatedly rerun to hide an error or rate limit.

Only `https://stride-summit-verified.modernferret3.chatgpt.site/` is an allowed static target. A changed custom domain requires a reviewed allowlist change and origin acceptance. The Supabase hostname is also pinned to this application's project.

The reviewed host canonicalizes `index.html` to `/` and `stride-and-summit.html` to `/stride-and-summit`. The probe requests those two exact final paths directly and checks their original file digests. It never follows an HTTP redirect. Without an explicit expected SHA, execution reads the deployed application's `application_commit` from `docs/dedicated-release.json`; it does not substitute a later documentation/test commit.

## What is still needed for high traffic

Before extending beyond this profile, record a concrete demand target: peak new installations per minute, returning active clients, snapshot size distribution, uploads/downloads per minute and a sustained-duration goal. A number of users alone is insufficient for an offline-first app.

Use approved staging resources with the same schema, RLS/session checks and relevant compute settings. Provision legitimate test-only accounts through the supported account workflow. Record authorization, plan limits and any quoted cost before adding resources. Never use the owner's production profile as a load fixture.

Then test authenticated encrypted uploads/downloads, conditional-revision conflicts, deletion/session invalidation and service recovery using representative small, median and maximum valid snapshots. Observe CPU, memory, disk I/O, connection utilization, errors and quotas during each ramp. Freeze provider-specific stop limits and the allowed request/byte/cost budget before execution. Repeat from relevant locations and add an agreed soak test and deployment-under-load check. Keep independent physical-device, email-delivery and professional approvals separate.

No larger automatic staging ramp is enabled by this change because neither the required synthetic hosted accounts nor a representative staging project/quota budget has been verified.

## Primary platform guidance reviewed

- [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits): Pages has a soft 100 GB monthly bandwidth limit and may return 429; its published restrictions also make it unsuitable as the commercial SaaS hosting target. This baseline does not load-test the old GitHub Pages URL.
- [Supabase production checklist](https://supabase.com/docs/guides/deployment/going-into-prod): load-test preferably on staging, inspect performance, and coordinate heavy load with support when the plan calls for it.
- [Supabase Auth rate limits](https://supabase.com/docs/guides/auth/rate-limits): account/email operations have their own limits. This baseline excludes those endpoints; it cannot establish registration throughput or delivered mail capacity.

Review date: December 14, 2026. These policies are inputs to test design, not evidence that a particular hosting plan has passed the application's launch workload.

## Preserved execution observations

The first local attempt on December 14, 2026 stopped after its first manifest request reached the five-second transport timeout. It received no HTTP response or body bytes and never started a load phase. The preserved record is [capacity-baseline-local-transport.json](audit-evidence/2026-12-14/capacity-baseline-local-transport.json). This observation does not identify a server-capacity failure; it describes a failed preflight connection from that executor. The independently verified release used a longer single-request deadline. The capacity workflow runs from GitHub Actions and retains the original five-second load timeout and error/latency thresholds.
