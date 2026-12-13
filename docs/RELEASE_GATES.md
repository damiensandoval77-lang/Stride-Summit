# Stride & Summit paid launch gates
The current release is a free, local-first preview. Do not declare commercially complete until all gates have evidence recorded. Automated checks do not establish medical or legal compliance.
## Engineering
- Browser regression, Android Chromium and iPhone WebKit live checks; offline shell and every local demonstration decoded.
- Physical iPhone and Android: install, airplane mode, finish/resume training, low storage, backup/restore, photo picker, text size, keyboard, background/foreground, update retention. Record device/OS and results, no personal photos.
- Dedicated Supabase organization/project confirmed by owner; quote and approve any cost before provisioning. Do not reuse Contract Radar database. Configure email confirmation, recovery, allowed redirects, RLS, monitoring, retention, account deletion and two real test accounts. Test isolation, stale revisions, expired sessions, delete and restore.
## Coaching validation
- Qualified exercise professional reviews all 18 movement guides, substitutions, weights, home equipment, programming, recovery and running/climbing scope. Record reviewer/version and correct findings.
- Registered dietitian reviews ingredient quantities, estimated energy/macronutrients, micronutrient adequacy, dietary options, exclusions, portions, snacks and limitations. Use USDA FoodData Central as reference with exact records and gram weights. Estimates are not a complete dietary prescription. No food logging or medical promises.
- Test with consenting adult users. Record de-identified feedback and obtain explicit permission before handling personal health data.
## Privacy and terms
- Current app publishes factual privacy/use notice. Before commercial launch, owner confirms legal entity/contact, processing locations, providers and retention/deletion rules; counsel reviews FTC/state consumer health data requirements, breach notification, accessibility, subscription terms and cancellation.
- Maintain incident response contact, data inventory, deletion/export handling, breach evaluation and evidence log. Do not claim HIPAA compliance or clinically validated coaching. See https://www.ftc.gov/business-guidance/resources/mobile-health-app-developers-ftc-best-practices and https://www.ftc.gov/business-guidance/resources/complying-ftcs-health-breach-notification-rule-0.
- RepDB free tier permits in-app commercial use with visible attribution; do not redistribute dataset, use premium animations, or use art as generative model input. Free Exercise DB declares public domain; separately confirm image/model rights before advertising use.
## Billing
- Connected Stripe account is test mode only. Owner must choose account, price, terms and paid feature scope. No live charges until approval. Use hosted Checkout/customer portal, server-side authenticated customer mapping, signed webhooks, idempotency, authoritative subscription status and server-side entitlement enforcement. Never unlock based only on redirect, client/localStorage or user-supplied price. Test success, canceled checkout, renewal, failed payment, cancel, duplicate/reordered events, cross-account isolation. No card data in app database. See https://docs.stripe.com/payments/checkout and https://docs.stripe.com/billing/subscriptions/webhooks.

## Hosted project progress
Separate project `jclbqbanojfexayqxupy` created and healthy, RLS policies applied, hosted database transaction tests passed and test fixtures rolled back, no security advisor findings. Public registration disabled in app pilot. Auth health and anonymous REST checks added. Actual confirmed-account sign-in, email delivery, password recovery, authenticated API round trips and two-device testing are still required. Configure the production Site URL and allowed redirect URLs and approved SMTP before opening public signup.

Accessibility engineering: automated axe WCAG A/AA checks, skip-to-content, keyboard focus and mobile touch target tests. Still verify VoiceOver and TalkBack, browser zoom, keyboard navigation and contrast manually on physical devices before claiming conformance.
