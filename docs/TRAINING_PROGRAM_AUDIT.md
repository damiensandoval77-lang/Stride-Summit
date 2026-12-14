# Training program audit

**Scope: educational strength, running, and climbing templates. Release verification is established by the same-commit `Verify and deploy` run and its artifacts, not by this document alone.**

The audited baseline is commit `6111ed856a13bbd36aa30432d3ad580565498fc4`. The report that marathon workouts repeat without meaningful differences prompted inspection of all three sports: generated prescriptions, timers, adaptation, and the coordinated calendar. The before/after examples below were measured locally from actual functions. This audit does not constitute independent coaching approval; the [professional review packet](COACH_DIETITIAN_REVIEW.md) remains applicable.

## Running findings and measured correction

The actual `prescription`, `adaptiveSession`, and `enduranceBlocks` functions from `app.js` were evaluated in an isolated Node context with synthetic plans and logs. These are source-level measurements, not physical training outcomes.

| Scenario | Before correction | After correction |
| --- | --- | --- |
| Intermediate marathon, three sessions, 60-minute availability | Weeks 1–3 each prescribe 60 / 60 / 60 minutes; week 4 prescribes 42 / 42 / 42. Later blocks repeat. The final endurance session is no longer than the easy session. | Easy / quality / long guides are 39 / 33 / 48 minutes in week 1; 40 / 34 / 50 in week 2; 41 / 35 / 51 in week 3. Cutback week 4 is 29 / 25 / 37, with easy skill practice replacing quality work. |
| Beginner running, weeks 1 and 11 | Timer blocks are identical: one-minute easy jog/walk and 90-second walking recovery. Total session duration is capped at 30 minutes. | Easy / skill / longer guides are 20 / 17 / 24 minutes in week 1 and 23 / 20 / 30 in week 11. The easy run/walk pattern progresses from 60/90 seconds to 180/90 seconds; the longer session retains 120-second walking recoveries. These are upper guides, not evidence that the runner is ready to advance. |
| Marathon week 2 after comfortable 20- and 25-minute runs | Easy and endurance sessions both shrink to 21 minutes; the quality session stays at 60 minutes. History is compared without session roles. | Unlinked short runs no longer flatten every role: week 2 remains 40 / 34 / 50. In a separate check with two linked easy-role logs of 20 and 25 minutes, week 3 easy is capped to 26 while quality stays 35 and long stays 51. |
| Intermediate marathon quality session with 120-minute availability | The timer generates 37 one-minute controlled efforts, totaling 37 work minutes, because repetitions fill the available main-session time. | Week 1 targets 33 total minutes with two five-minute controlled segments and two-minute recoveries. Across 12 weeks, the maximum is three segments / 15 work minutes. All 36 session-block totals exactly match their prescribed durations. |
| Beginner four- or five-session solo calendar | The first three running slots occur Monday, Tuesday, Thursday; the extra walking slots come later. | Four sessions allocate running Monday/Thursday/Saturday and walking Tuesday. Five sessions allocate running Monday/Thursday/Sunday and walking Tuesday/Friday. |
| Combined sports and deferral | Allocation considers free calendar days and a six-day cap, but not running recovery spacing. | Two strength plus four beginner running/walking sessions allocate runs Monday/Wednesday/Friday, strength Tuesday/Thursday, and walking Saturday. In a separate fully blocked example, all three unperformed runs remain deferred and incomplete; no next scheduled slot is returned. |

The baseline goal choices are Build endurance, 5K, 10K, Half marathon, and Marathon. Their duration patterns are identical for equal setup inputs. Goal-dependent differences mainly affect interval text/timing; the half/marathon foundation limitation appears inside some workout descriptions rather than prominently on the plan.

`buildPlan` stores week-session strings, while the plan screen regenerates visible descriptions. Active endurance timers preserve a target object, but the baseline timer constructs blocks from display names and the plan goal. Corrected prescriptions use `version: 2` and structured roles, intervals, and run/walk parameters. Unversioned active targets use the legacy block generator: the synthetic 120-minute old interval target still yields its original 37 efforts, demonstrating that the update does not rewrite an already-started timer.

## Strength and climbing findings and measured correction

| Scenario | Before correction | After correction |
| --- | --- | --- |
| Intermediate strength, three days, Build muscle, 60-minute availability | Full-body A / B / A, each three sets of ten repetitions; every session displays the full 60 available minutes. | Full-body A / B / C, initially three sets of eight repetitions; each estimates 27 minutes. The third session uses a different balanced movement selection. |
| Strength, one session weekly | The same A selection repeats across ordinary weeks. | The first three weeks rotate A / B / C; the main movements remain repeatable rather than randomized. |
| Strength, 15-minute availability, Build strength | Three movements with two sets of six and 120-second rests, despite a 15-minute label. | One set per movement and an estimated ten-minute session; set count is reduced to fit the time budget. Estimates include a warm-up allowance, repetition time, and prescribed rest, but cannot predict individual transitions or pace. |
| Build muscle progression | Ten repetitions repeat across ordinary weeks. | The example's weeks 1/2/3/5/7 offer ceilings of 8/9/10/11/12 repetitions. The instructions permit repeating the prior target and discourage increasing load and repetitions together. |
| Low-recovery strength, same muscle-building example | Set reduction does not change the displayed duration. | Three sets / 27 estimated minutes become two sets / 19 minutes; effort is reduced. |
| Intermediate roped climbing, Route endurance, three days, 60-minute availability | Movement/footwork, route circuits, then movement/footwork; each lasts 60 minutes and the timer uses the same general drill sequence. | Technique / endurance / easy-volume roles at 39 / 48 / 48 minutes. Technique uses two-minute movement/rest pairs; route practice provides three-minute rests and setting-appropriate cues. Easy-volume practice deliberately reuses familiar movements. |
| Climbing, one session weekly | The single technique slot does not reach the goal-specific second-slot work. | The route-endurance example rotates technique / endurance / easy-volume over the first three weeks, at 39 / 49 / 50 minutes. |
| Bouldering-performance goal with a roped setting | A generic project-practice label does not explain the setting distinction. | The session is labelled Roped sequence practice, rehearses a familiar sequence, and refers to appropriate protection/supervision. It does not teach rope systems. |

Strength's **General fitness and Support fat loss deliberately share the same exercise, sets, repetitions, rest, and progression template**. The 36-prescription three-day/twelve-week example is identical except for purpose text. Support fat loss does not add punitive volume or promise weight loss; its explanation emphasizes maintaining strength and adequate fueling. This is an intentional goal alias, not an unimplemented secret fat-loss program.

**Advanced remains a general-template option across sports.** Some existing caps or volumes differ by level, but the selection does not create individualized advanced performance coaching. The interface states that scope. It does not infer training age, maximal strength, race pace, climbing grade, injury history, or event readiness from the label.

Climbing blocks are practice windows with permission to rest, not an instruction to climb continuously until a timer expires. Sequence work uses familiar movements below the user's limit; the application does not add maximal pulls, forced falls, hangboard prescriptions, or unsupervised belay/anchor instruction. Numerical climbing and strength rules remain product choices requiring independent review.

## Scope of this correction

The correction improves **purposeful strength, running, and climbing foundations within the existing setup**. It does not add race-specific intake or turn a short educational template into complete marathon preparation or individualized advanced coaching.

Implementation acceptance criteria:

- Easy, walking recovery, skill/controlled work, and longer easy sessions have purposeful differences. Differences must affect instructions or work structure, not only labels.
- Scheduled progression is a bounded upper guide. The displayed instruction permits repeating an earlier week or walking more; recent comfortable sessions with the same purpose constrain duration where comparable history exists. Missing history does not establish readiness to advance.
- Beginner patterns retain separated running days. Additional selected days can provide walking rather than additional running demand.
- Quality work has an explicit limit. Selecting more available minutes does not generate unbounded repetitions.
- Displayed instructions and structured timer blocks agree, and block seconds sum to the prescribed session duration.
- Low recovery, difficult prior work, or a return after a break can reduce demand. A short recovery session must not silently redefine every running role.
- Foundation status is prominent for race-labelled goals. No race completion, pace improvement, or injury prevention outcome is promised.
- Strength session estimates reflect set/repetition/rest changes, and short availability can reduce sets. Repeated movements remain intentional for practice and comparable logging.
- Climbing goals change drill emphasis and work/rest structure while preserving easy movement, full-rest options, and setting-specific supervision language.
- Existing active timers and strength drafts retain their original targets. Backup validation and legacy plans remain compatible.

## Calendar requirements

A single placement rule should govern automatic placement, saved moves, offered Move choices, and final move validation. Classify running and walking by explicit prescription role rather than display text.

For beginner running, reject a candidate day adjacent to another actual running day. Completed workouts stay fixed; recent actual running logs across the Sunday/Monday boundary also matter. A guided walking log can be identified from its plan and slot; an otherwise ambiguous Running log should be treated conservatively as running. The six-occupied-day limit remains in force.

Constrained running sessions should be allocated before flexible walking/other-sport slots when needed. If a session cannot fit, retain it as incomplete and deferred. Explain the spacing or frequency constraint; do not mark it complete or automatically prescribe catch-up work. A rejected manual move needs a visible explanation.

Completion and scheduling are different states. The baseline `nextSlot` fallback can return a deferred slot, while some screens interpret an absent next slot as a completed week. The corrected interface must not call an incomplete, deferred week complete.

The corrected calendar functions were also evaluated with a fixed synthetic week. A recorded run on the preceding Sunday excludes Monday; the three remaining runs are placed Wednesday/Friday/Sunday. When recorded runs exclude every candidate day, all three planned slots remain `day: -1`, `done: false`, with zero completed slots. These measurements establish the helper behavior; browser tests must still verify the visible move and completion messages.

## Primary-source rationale for running scope

These sources support the design principles below. Their complete schedules are not copied into the application, and source citations do not approve Stride & Summit's numerical rules.

| Primary source | Relevant evidence and implication |
| --- | --- |
| [NHS Couch to 5K](https://www.nhs.uk/better-health/get-active/get-running-with-couch-to-5k/couch-to-5k-running-plan/) | A nine-week beginner plan with three runs weekly and rest between runs. It progresses running duration while deliberately repeating some sessions. Predictability is useful; progression and recovery matter more than arbitrary variety. |
| [B.A.A. 10K training](https://www.baa.org/races/boston-10k/info-for-athletes/b-a-a-10k-training/) | Separates easy running, defined controlled workouts, recovery/cross-training, and tapering. Workouts have specified repetitions rather than unlimited repeats based on time availability. |
| [B.A.A. half-marathon training](https://www.baa.org/races/boston-half/info-for-athletes/boston-half-training/) | Uses preparation, main-training, and taper phases, with distinct growing long runs. A first half-marathon plan is not equivalent to a first-ever running plan. |
| [B.A.A. marathon training](https://www.baa.org/races/boston-marathon/info-for-athletes/boston-marathon-training/) | Its 20-week Level One plan describes an existing running baseline, roughly four days and 25 miles weekly at the start, and eventual 16–18-mile long runs. These are that plan's parameters, not universal eligibility thresholds. They illustrate the difference between a foundation block and complete race preparation. |

## Remaining race-preparation limitation

Current setup accepts one shared 15–120-minute session limit, 1–5 sessions weekly, and 2–12 weeks. A self-selected experience label does not establish current endurance or recovery capacity.

Offering actual individualized race preparation would require at least a race date or explicit foundation choice, typical recent weekly running and frequency, recent longest comfortable run, current continuous-running/run-walk capacity, separate long-run availability, and completion versus performance goals. Timeline and available training must be checked against the selected program. Pace-based targets require relevant recent performance evidence. Current limitations and return after a break also need to influence the starting load.

Those intake and race-specific programming requirements remain outside this correction. Longer-run fueling and hydration guidance, total mixed-sport load, numerical progression rules, and the resulting race-specific plans require their own appropriate professional review. No such approval is recorded here.

## Verification and release evidence

The commit containing this audit and its associated product changes identifies the corrective source. **A release is verified only by a successful `Verify and deploy` run for that same commit**, with the expected source identity matching the identities recorded by the deployed checks. Do not infer deployment success from the local examples or substitute evidence from an earlier release.

| Evidence | Status |
| --- | --- |
| Baseline source inspection and synthetic actual-function measurements | Completed against `6111ed856a13bbd36aa30432d3ad580565498fc4`; examples above |
| Post-change numerical examples | Measured from actual corrective functions in isolated Node contexts; examples above. The 36 timer-total comparisons and 36 strength goal-alias comparisons cover their stated examples, not every input combination. |
| Programming, timer, calendar, compatibility, and browser regression tests | Require the successful same-commit workflow job logs and predeployment evidence in its `mobile-screenshots` artifact, including the emitted `audit-results` files. |
| Exact deployed-version verification | Require the same run's successful production jobs and `production-acceptance-evidence` artifact; check expected and running source identities, scenario results, and any reported failures. |
| Independent exercise-professional review | Outstanding; no approval recorded |

The workflow artifacts carry the release outcome, so a separate post-deployment documentation commit is not needed to turn a provisional status into a pass. Automated programming checks demonstrate behavior and consistency; they do not establish individual race readiness or professional approval.
