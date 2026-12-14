# Food guidance tied to the training day

**Scope: general education for healthy adults. Independent dietitian and exercise-professional approval remains pending.** This supplement extends the nutrition scope in [COACH_DIETITIAN_REVIEW.md](COACH_DIETITIAN_REVIEW.md). A source citation, deterministic rule or passing software test is not professional approval of this application.

The feature helps someone prepare food and fluids around the actual sessions shown for a calendar day. It does not calculate energy expenditure, prescribe calories, lower portions on rest days, set weight-loss targets, require supplements or establish that three suggested meals meet a person's total needs. Existing dietary preferences and exclusions continue to govern recipe choices; this helper does not choose ingredients or change recipes, portions, pins, favorites or groceries.

## Evidence and product interpretation

| Reference | Relevant basis | Conservative application |
| --- | --- | --- |
| [AIS: exercise fueling and duration](https://www.ausport.gov.au/ais/nutrition/supplements/group_a/sports-foods2/sports-drink/how-and-when-do-i-use-it) | Fueling context differs for brief exercise, sustained harder work and prolonged endurance exercise; tolerability, practical access and the individual matter. | Use actual minutes and session purpose. A short easy run does not automatically require a sports product. Longer runs prompt preparing familiar food/drink, without a grams-per-hour prescription. |
| [ASC: sports performance recovery](https://www.ausport.gov.au/clearinghouse/evidence/sports-performance-recovery) | Recovery includes adequate food, hydration, sleep and rest; ordinary foods are the starting point. | Preserve regular meals on rest days and recommend practical recovery meals rather than reducing food because no session is assigned. |
| [Sports Dietitians Australia: recovery nutrition](https://www.sportsdietitians.com.au/wp-content/uploads/2020/07/Recovery-Nutrition.pdf) | Recovery planning covers carbohydrate, protein and fluids across meals; a short interval before another session increases the need to plan ahead. | Prompt accessible meals/snacks between sessions, with no universal narrow deadline or fixed intake amount. |
| [2016 AND / Dietitians of Canada / ACSM position statement](https://pubmed.ncbi.nlm.nih.gov/26891166/) ([journal publication](https://www.sciencedirect.com/science/article/pii/S221226721501802X)) | The dated joint statement discusses nutrition according to training context and referral for individualized plans. The Academy journal publication states that its position was in effect through December 31, 2019. | Retain it as a dated background reference, not a current endorsement or current Academy approval. The live AIS/ASC material supports the qualitative product wording. |

The distinctions below are **software presentation rules**, not validated physiological cutoffs. In particular, the longer-run reminder begins above 60 minutes for one supplied run. This is not a statement that needs change abruptly at minute 61, that every session of that length requires the same intake, or that a climbing visit is continuous endurance exercise. No numeric carbohydrate, protein, fluid, sodium or calorie dose is emitted. The app lacks the information needed for an individual prescription, including usual intake, health history, body size, environment, sweat losses, food tolerance and the interval between sessions.

## Pure helper contract

Source: [training-fuel.js](../training-fuel.js). It defines `globalThis.STRIDE_FUEL`, with `version`, `sources` and `forDay`.

```js
const guidance = STRIDE_FUEL.forDay({
  date: '2026-12-16',
  day: 2,                 // Monday = 0; a label, not a schedule calculation
  hasPlan: true,
  unassignedCount: 0,
  sessions: [{            // Already filtered to this exact calendar day
    sport: 'Running',
    name: 'Easy conversational run',
    role: 'easy',
    minutes: 30,
    effort: 4,
    done: false,
    durationEstimated: false
  }]
});
```

Output is plain JSON-compatible data: `date`, `day`, `sessionCount`, `kind`, `title`, `summary`, `before`, `during`, `after`, `notes` and `sourceIds`. The three timing fields are strings; notes and source IDs are arrays. `STRIDE_FUEL.sources[id]` supplies `{label, url}`. Render text with the app's escaping helper. The function has no clock, DOM, network, storage, dependency or input mutation.

### Caller obligations

Use the current week's assigned calendar dates and each entry's actual day. Do not reconstruct an earlier default schedule or substitute the next pending workout for every meal day. A moved workout must change the advice on its new day and cease affecting the old day.

For pending work, supply the actual adaptive or frozen session prescription, including its reduced duration and purpose. For completed planned work, use the recorded duration when available and retain the original prescribed purpose; a later recovery adjustment must not rewrite the completed session. Add manual workouts on their recorded current-week date without duplicating logs already represented by a calendar entry. A manual workout still counts when `hasPlan` is false. For strength without measured time, supply `null`, or explicitly flag a prescribed estimate with `durationEstimated: true`.

Do not attach unassigned/deferred sessions to a date. Supply their count separately. The helper does not allocate workouts, approve calendar spacing or infer whether a person actually exercised from an empty schedule.

| Supplied day | Result and boundary |
| --- | --- |
| No sessions, no plan | `no-plan`: everyday meals; invites scheduling for session-specific advice. |
| No sessions, some unassigned workouts | `unscheduled`: explains the calendar gap rather than declaring the person fully recovered. |
| No sessions, existing plan | `rest`: regular meals and recovery; no automatic food reduction. |
| Strength | `strength`: carbohydrate before training, a protein-containing meal/snack with carbohydrate afterward; estimated minutes are identified. |
| Climbing | `climbing`: access to food and water and safe breaks on the ground; visit duration is not converted into a continuous-work dose. |
| Easy running, walking or recovery | `easy`: ordinary meals, optional familiar snack and accessible water. Recovery/walking roles override a longer duration label. |
| Quality run | `quality`: preparation for harder work. The optional sustained-effort carbohydrate reminder appears only when supplied duration is at least 45 minutes. |
| Run longer than 60 minutes, excluding walk/recovery | `longer`: practical access to familiar carbohydrate-containing food/drink. A plan named Marathon or a role named `long` alone cannot trigger this. |
| Manual run without a recognized purpose | Actual high reported effort (7–10/10) produces a harder-day reminder; easy effort (1–4/10) produces an easy reminder; otherwise generic running guidance. This is a display heuristic, not a diagnosis or proof of intervals. |
| Two or more sessions | `multiple`: prepare around each session and recover between them. Two 35-minute sessions do not become one 70-minute endurance bout. A genuinely longer run retains its own reminder. |
| Missing/invalid duration | The session remains visible, duration is identified as unavailable and no longer-session requirement is invented. |

Keep the interface compact: a day-specific heading and a native disclosure for before/during/after advice, notes and source links. Preserve the existing adequate-fueling notice. Advice is contextual education, not a readiness score, meal sufficiency rating or requirement to perform the scheduled workout.

## Addition to the independent review packet

All dispositions below are **pending**. Send the reviewer the exact candidate's full commit, this helper, the calendar mapping in `app.js`, the rendered day panels and the existing [recipe/source matrix](COACH_DIETITIAN_REVIEW.md). Keep the reviewer's credential verification and written scope with the private review evidence.

| Review ID | Required review | Current disposition |
| --- | --- | --- |
| TF01 | RD/RDN checks all before/during/after wording, adequate energy emphasis, individualization and population boundary. | Pending |
| TF02 | RD/RDN checks short/easy, quality, longer and multiple-session rules; confirms quantitative dosing is not inferred. | Pending |
| TF03 | Exercise professional verifies calendar/adaptive/frozen/completed/manual mapping accurately describes the workload. | Pending |
| TF04 | Climbing reviewer checks ground-break wording, visit/rest interpretation and absence of nutrition prompts during belaying or climbing. | Pending |
| TF05 | RD/RDN checks interaction with dietary exclusions, food preferences, portions, pinned meals and favorites; a menu must not be presented as nutritionally complete. | Pending |
| TF06 | Reviewers inspect rest, deferred sessions, unknown duration, reduced-recovery days and dated source labeling. | Pending |

Record finding ID, affected rule, severity, required correction, implementation commit, correction evidence and reviewer disposition using the form in the main packet. Any change to the guidance or its session mapping reopens affected rows. No reviewer has been contacted, retained or recorded as approving this addition.

## Engineering evidence needed for a release

Verify exact-date mapping, moving a workout, completed/manual sessions, missing strength duration, reduced targets, rest/unassigned distinction and multiple-session separation. Confirm deterministic serializable output, unchanged inputs, valid source IDs and no changes to meals, pins, favorites, portions or shopping. Then run the rendered interaction and offline checks against the same release identity. Software evidence and professional review remain separate records; resolve current deployment from `release.json` and its matching Actions artifacts instead of treating this document as a live pass report.
