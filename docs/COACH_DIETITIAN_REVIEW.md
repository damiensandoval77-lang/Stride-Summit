# Independent coaching, climbing and nutrition review packet

**Prepared for review; no reviewer has been retained and no professional approval is recorded.** This packet describes a free educational application for healthy adults 18+. It does not authorize diagnosis, injury treatment, medical nutrition therapy, high-risk climbing instruction or claims of clinically validated coaching.

## Review assignment and deliverables

The owner should engage qualified reviewers for three separate scopes: strength/running programming, climbing-specific guidance, and nutrition/recipes. A single professional may cover several scopes only with verified relevant competence. Use synthetic plans and images; do not send customer records.

For each scope, request: a written item-by-item disposition, severity and suggested correction for each issue, limitations and populations outside scope, review of the corrected version, and a dated final disposition tied to a full source commit. Ask for a fixed quote and time estimate before engagement. Directory listings do not establish availability, willingness, fee or endorsement.

Credential resources: [ACSM verification](https://acsm.org/certification/professional-resources/profinder/), [CDR credential verification guidance](https://www.cdrnet.org/digitalcredentialfaq), and [AMGA member directory](https://www.amga.com/about/member-directory). Verify the actual discipline/credential; membership alone is not a qualification. Nutrition scope should be reviewed by an RD/RDN, ideally with relevant sports-nutrition experience, with any required jurisdictional licensure checked separately.

## Reviewer cover sheet

| Field | Reviewer entry |
| --- | --- |
| Review ID / scope | Pending |
| Name / organization | Pending |
| Credential / number / expiry | Pending |
| Official verification URL / date | Pending |
| Relevant experience / limitations | Pending |
| Financial relationship / conflicts | Pending |
| Exact source commit / deployed identity | Pending |
| Material received / excluded | Pending |
| Review started / completed | Pending |
| Final disposition | Pending — approved within stated scope / changes required / outside scope |
| Written sign-off location | Pending |
| Conditions and re-review triggers | Pending |

A credential, a source citation or this packet does not itself approve an application. Never fill the final disposition on a reviewer's behalf.

## Source map and programming scope

| Review ID | Product content and source | Reviewer question | Status |
| --- | --- | --- | --- |
| T01 | `app.js`: `prescription`, `buildPlan` | Are sets, reps, rest, intensity, 2–12-week templates and goal labels suitable for the stated audience? | Pending |
| T02 | `app.js`: `suggestedLoad`, recovery adjustments | Review the 2.5% proposed increase, reductions after difficult sessions, low-recovery cutoffs and inactivity changes; verify user control and escalation wording. | Pending |
| T03 | `app.js`: `calendarEntries`, `calendarView` | Review mixed-sport fatigue, six-day allocation cap, deferred sessions, rescheduling, rest and missed weeks. | Pending |
| T04 | `app.js`: beginner running and guided blocks | Review 30-minute beginner cap, run/walk intervals, walking substitutions for extra slots, progression and treadmill/outdoor distinctions. A marathon goal label must not imply complete race preparation. | Pending |
| T05 | `app.js`: strength guide images/cues/substitutions | Review every movement below; confirm images match the named movement, equipment and instructions. | Pending |
| T06 | `app.js`: symptoms/safety text and progress | Review referral/stop language, self-reported effort, range of motion, limitations and whether displayed progress implies unsupported outcomes. | Pending |
| C01 | `app.js`: climbing prescriptions and blocks | Review 45-minute beginner cap, work/rest interpretation, footwork drills and avoidance of continuous climbing demands. | Pending |
| C02 | `app.js`: climbing environment and grade fields | Review indoor/outdoor and bouldering/roped distinctions, grade comparability and advanced technique limits. | Pending |
| C03 | `app.js`: climbing safety text | Verify no software guidance substitutes for qualified belay, anchor, falling, supervision or outdoor instruction. | Pending |
| N01 | `app.js`: meal plans, `mealPortion`, fuel guidance | Review energy adequacy, training demands, optional protein guide, portion bounds, snacks and risk of interpreting three recipes as a full-day prescription. | Pending |
| N02 | `data/recipe-portions.json`, `scripts/build_nutrition.py` | Review exact FDC foods/grams, raw versus cooked state, substitutions and calculated nutrients for all 56 recipe/snack entries. | Pending |
| N03 | `app.js`: `excludedIngredients`, meal selection | Review dietary labels, all common allergen aliases, empty eligible menus, cross-contact limitations and avoidance of allergy-safe claims. | Pending |
| N04 | `app.js`: `groceryItems`, `groceryListStale` | Review edible-to-purchase conversion, drained cans/raw meats/dry grains, package sizes, portion-change warning and preference invalidation. | Pending |
| N05 | `app.js`: preparation instructions and meal reuse | Review safe cooking, cooling/storage, reheating and two-night prep. Editorial prep time/cost tiers are not live measurements/prices. | Pending |
| N07 | `training-fuel.js`, `trainingFuelForDay`, current calendar | Review qualitative before/during/after guidance by actual duration and session type, moved workouts, recorded sessions, unknown durations, rest days and source limits. See [training fuel review](TRAINING_FUEL_GUIDANCE.md). | Pending |
| N08 | Expanded recipe collection | Review all 32 added entries in [the expanded inventory](RECIPE_EXPANSION.md), including serving state, preparation, exclusions, quick/budget metadata and nutritional adequacy. | Pending |
| N06 | Full menu patterns and exclusions | Review micronutrient variety, plant-based needs and referral boundaries for pregnancy, eating disorders, medical conditions and special diets. | Pending |

## Interpretation of cited evidence

The [ACSM resistance-training position stand](https://pubmed.ncbi.nlm.nih.gov/41843416/) supports review of training prescriptions, but it does not validate this application's algorithms. The [concurrent-training review](https://pubmed.ncbi.nlm.nih.gov/34757594/) and [NHS beginner running plan](https://www.nhs.uk/better-health/get-active/get-running-with-couch-to-5k/couch-to-5k-running-plan/) are context for mixed training and gradual running. The [climbing review](https://pubmed.ncbi.nlm.nih.gov/36636194/) is not approval of these drills or a safety certification.

The [2016 sports nutrition position statement](https://pubmed.ncbi.nlm.nih.gov/26891166/), [ISSN protein statement](https://pubmed.ncbi.nlm.nih.gov/28642676/) and [IOC REDs consensus](https://pubmed.ncbi.nlm.nih.gov/37752011/) are review references. They do not make an automatically generated menu nutritionally complete. [USDA data](https://fdc.nal.usda.gov/download-datasets/), [FDA allergen guidance](https://www.fda.gov/food/nutrition-food-labeling-and-critical-foods/food-allergies) and [food-safety guidance](https://www.foodsafety.gov/keep-food-safe/4-steps-to-food-safety) support checking inputs and warnings.

**Priority nutrition finding for independent review:** default three-meal selections are recipe ideas and can supply substantially less food than an active adult requires. Do not approve them as a full-day prescription based on correct arithmetic alone. Evaluate the prominent adequate-fueling explanation, larger portions, added meals/snacks, dietary exclusions, micronutrient variety and the limits of body-weight-based guidance. No individualized dietary adequacy has been established.

## Movement disposition matrix

Review setup, image accuracy, movement cues, cautions, equipment, range, substitutions and progression for every row. Record pass / changes required / outside scope, with issue IDs and written disposition. All rows are currently pending.

| ID | Movement | Visual source | Substitutions in source | Disposition / issue |
| --- | --- | --- | --- | --- |
| M01 | Goblet squat | Free Exercise DB | Bodyweight squat, Leg press | Pending |
| M02 | Bodyweight squat | Free Exercise DB | Reverse lunge | Pending |
| M03 | Leg press | Free Exercise DB | Goblet squat, Bodyweight squat | Pending |
| M04 | Reverse lunge | RepDB free tier | Bodyweight squat | Pending |
| M05 | Dumbbell bench press | Free Exercise DB | Incline push-up, Push-up variation | Pending |
| M06 | Push-up variation | Free Exercise DB | Incline push-up | Pending |
| M07 | Incline push-up | Free Exercise DB | Push-up variation | Pending |
| M08 | Dumbbell Romanian deadlift | RepDB free tier | Hip hinge, Glute bridge | Pending |
| M09 | Hip hinge | RepDB free tier | Glute bridge | Pending |
| M10 | Seated cable row | Free Exercise DB | Light cable row | Pending |
| M11 | Light cable row | Free Exercise DB | Seated cable row | Pending |
| M12 | Prone Y-T raise | Original illustration | Bird dog | Pending |
| M13 | Glute bridge | Free Exercise DB | Hip hinge | Pending |
| M14 | Hip thrust | RepDB free tier | Glute bridge | Pending |
| M15 | Bird dog | RepDB free tier | Dead bug | Pending |
| M16 | Dead bug | Free Exercise DB | Bird dog | Pending |
| M17 | Dumbbell overhead press | Free Exercise DB | Incline push-up | Pending |
| M18 | Lat pulldown | Free Exercise DB | Seated cable row | Pending |

## Recipe and snack disposition matrix

Reference food IDs and edible gram weights come directly from `data/recipe-portions.json`. Review source records, suitability of each proxy food, nutrient arithmetic, portion and preparation wording; do not assume a grocery purchase weight equals the edible recipe weight. These rows are scope records, not approvals.

| ID | Recipe/snack | FDC ID: edible grams | Disposition / issue |
| --- | --- | --- | --- |
| R01 (`oats`) | Berry overnight oats | 173904: 40 g; 170894: 170 g; 171711: 74 g; 170554: 12 g | Pending |
| R02 (`chicken`) | Chicken rice bowl | 171477: 150 g; 168935: 158 g; 169967: 156 g; 171413: 4.5 g | Pending |
| R03 (`tofu`) | Tofu & quinoa bowl | 172475: 200 g; 168917: 139 g; 170472: 150 g; 171413: 13.5 g | Pending |
| R04 (`eggs`) | Egg & avocado toast | 173424: 100 g; 172688: 56 g; 171705: 75 g | Pending |
| R05 (`lentils`) | Lentil tomato stew | 172421: 198 g; 170457: 180 g; 168935: 79 g; 171413: 4.5 g | Pending |
| R06 (`salmon`) | Salmon & potatoes | 175168: 150 g; 170438: 250 g; 168462: 30 g; 171413: 4.5 g | Pending |
| R07 (`yogurt`) | Greek yogurt fruit bowl | 170894: 245 g; 173944: 118 g; 171646: 30 g; 171711: 74 g | Pending |
| R08 (`peanut-oats`) | Peanut butter banana oats | 173904: 40 g; 173944: 118 g; 172470: 32 g; 175215: 180 g | Pending |
| R09 (`bean-wrap`) | Black bean & avocado wrap | 174081: 50 g; 173735: 129 g; 171705: 75 g; 174524: 130 g | Pending |
| R10 (`turkey`) | Turkey pasta bowl | 171506: 120 g; 169737: 210 g; 169074: 125 g; 168462: 30 g | Pending |
| R11 (`chickpea`) | Chickpea couscous salad | 173757: 123 g; 169700: 118 g; 168409: 75 g; 170457: 75 g; 171413: 13.5 g | Pending |
| R12 (`tempeh`) | Tempeh sweet potato plate | 172467: 150 g; 168483: 150 g; 168462: 30 g; 171413: 4.5 g | Pending |
| R13 (`tofu-scramble`) | Tofu scramble & potatoes | 172475: 200 g; 170438: 200 g; 170108: 75 g; 168462: 30 g; 171413: 4.5 g | Pending |
| R14 (`cottage-toast`) | Cottage cheese & fruit toast | 172182: 170 g; 172689: 56 g; 167776: 178 g; 169640: 7 g | Pending |
| R15 (`chickpea-breakfast`) | Chickpea breakfast skillet | 173757: 164 g; 170438: 150 g; 168462: 30 g; 171413: 4.5 g | Pending |
| R16 (`tuna-potato`) | Tuna & potato salad | 171986: 120 g; 170438: 250 g; 169141: 125 g; 171413: 13.5 g | Pending |
| R17 (`bean-pasta`) | White bean pasta | 175203: 179 g; 169737: 140 g; 169074: 125 g; 171413: 4.5 g | Pending |
| R18 (`chicken-wrap`) | Chicken hummus wrap | 171477: 120 g; 174081: 70 g; 174289: 60 g; 169249: 30 g; 168409: 70 g | Pending |
| R19 (`edamame-rice`) | Edamame rice bowl | 168411: 155 g; 168935: 158 g; 170472: 150 g; 171016: 4.5 g | Pending |
| R20 (`egg-bean-bowl`) | Egg & black bean bowl | 173424: 100 g; 173735: 129 g; 168935: 79 g; 171705: 75 g; 174524: 130 g | Pending |
| R21 (`snack-apple-yogurt`) | Apple and plain Greek yogurt | 171688: 182 g; 170894: 170 g | Pending |
| R22 (`snack-hummus-carrot`) | Hummus and carrots | 174289: 60 g; 170393: 128 g | Pending |
| R23 (`snack-edamame-fruit`) | Edamame and orange | 168411: 116 g; 169097: 131 g | Pending |
| R24 (`snack-cottage-berries`) | Cottage cheese and blueberries | 172182: 170 g; 171711: 74 g | Pending |
| R25 (`apple-chia-oats`) | Apple & chia porridge | 173904: 50 g; 175215: 200 g; 171688: 150 g; 170554: 12 g | Pending |
| R26 (`blueberry-soy-smoothie`) | Blueberry, banana & oat smoothie | 171711: 100 g; 173944: 118 g; 173904: 40 g; 175215: 250 g | Pending |
| R27 (`pear-quinoa-porridge`) | Pear & quinoa breakfast porridge | 168917: 185 g; 175215: 180 g; 167776: 178 g; 170554: 12 g | Pending |
| R28 (`white-bean-toast`) | White bean & tomato toast | 175203: 140 g; 172688: 64 g; 170457: 100 g; 171413: 4.5 g | Pending |
| R29 (`hummus-breakfast-wrap`) | Hummus & avocado breakfast wrap | 174081: 60 g; 174289: 60 g; 171705: 50 g; 168409: 75 g | Pending |
| R30 (`sweet-potato-peanut-breakfast`) | Peanut butter sweet-potato breakfast | 168483: 200 g; 172470: 24 g; 173944: 80 g; 175215: 200 g | Pending |
| R31 (`egg-spinach-sandwich`) | Egg, spinach & yogurt sandwich | 173424: 100 g; 172688: 64 g; 168462: 30 g; 170457: 75 g; 170894: 30 g | Pending |
| R32 (`savory-cottage-quinoa`) | Savory cottage cheese & quinoa bowl | 168917: 160 g; 172182: 170 g; 168409: 100 g; 170457: 100 g; 171413: 4.5 g | Pending |
| R33 (`lentil-savory-oats`) | Savory lentil & tomato oats | 173904: 60 g; 172421: 160 g; 169074: 125 g; 168462: 30 g; 171413: 4.5 g | Pending |
| R34 (`black-bean-sweet-potato`) | Black bean & avocado sweet potato | 168483: 250 g; 173735: 160 g; 174524: 60 g; 171705: 50 g | Pending |
| R35 (`peanut-tofu-pasta`) | Peanut tofu & broccoli noodles | 172475: 150 g; 169737: 160 g; 172470: 24 g; 170108: 80 g; 169967: 100 g | Pending |
| R36 (`chickpea-sandwich`) | Mashed chickpea & avocado sandwich | 173757: 160 g; 171705: 50 g; 168409: 60 g; 172688: 70 g; 169249: 30 g | Pending |
| R37 (`white-bean-vegetable-soup`) | White bean & vegetable soup with bread | 175203: 180 g; 170472: 150 g; 170457: 150 g; 171413: 4.5 g; 172688: 64 g | Pending |
| R38 (`tempeh-couscous`) | Tempeh, pepper & couscous skillet | 172467: 120 g; 169700: 170 g; 170108: 100 g; 169074: 125 g; 171413: 4.5 g | Pending |
| R39 (`edamame-quinoa-salad`) | Edamame & quinoa crunch salad | 168411: 155 g; 168917: 160 g; 168409: 100 g; 170393: 75 g; 171016: 4.5 g | Pending |
| R40 (`lentil-potato-cakes`) | Lentil-potato cakes with chopped salad | 172421: 160 g; 170438: 200 g; 173904: 25 g; 171413: 9 g; 170457: 100 g; 168409: 100 g | Pending |
| R41 (`egg-couscous-salad`) | Egg & couscous chopped salad | 173424: 100 g; 169700: 180 g; 168409: 100 g; 170457: 100 g; 171413: 4.5 g | Pending |
| R42 (`cottage-broccoli-potato`) | Broccoli potato mash with cottage cheese | 170438: 250 g; 172182: 170 g; 169967: 156 g; 171413: 4.5 g | Pending |
| R43 (`yogurt-spinach-pasta`) | Creamy yogurt, spinach & tomato pasta | 169737: 180 g; 170894: 170 g; 168462: 60 g; 170457: 100 g; 171413: 4.5 g | Pending |
| R44 (`chicken-orange-couscous`) | Chicken & orange couscous salad | 171477: 120 g; 169700: 180 g; 169097: 100 g; 168462: 30 g; 171413: 4.5 g | Pending |
| R45 (`turkey-bean-chili`) | Turkey & black bean chili with rice | 171506: 100 g; 173735: 140 g; 170457: 150 g; 168935: 120 g; 174524: 60 g | Pending |
| R46 (`tuna-white-bean-toast`) | Tuna & white bean toast | 171986: 100 g; 175203: 140 g; 172688: 64 g; 170457: 100 g; 171413: 4.5 g | Pending |
| R47 (`salmon-spinach-pasta`) | Salmon & spinach tomato pasta | 175168: 120 g; 169737: 180 g; 168462: 60 g; 170457: 100 g; 171413: 4.5 g | Pending |
| R48 (`chicken-potato-soup`) | Chicken & potato vegetable soup | 171477: 100 g; 170438: 200 g; 170472: 150 g; 169074: 100 g; 171413: 4.5 g | Pending |
| R49 (`snack-peanut-banana-toast`) | Peanut butter & banana toast | 172689: 25 g; 172470: 16 g; 173944: 60 g | Pending |
| R50 (`snack-pear-peanut`) | Pear with peanut butter | 167776: 178 g; 172470: 24 g | Pending |
| R51 (`snack-white-bean-dip`) | White bean dip & crunchy vegetables | 175203: 90 g; 171413: 4.5 g; 168409: 100 g; 170393: 80 g | Pending |
| R52 (`snack-hummus-pepper-roll`) | Hummus & pepper tortilla roll | 174081: 30 g; 174289: 40 g; 170108: 80 g | Pending |
| R53 (`snack-blueberry-chia-soy`) | Blueberry chia soy smoothie | 171711: 100 g; 170554: 12 g; 175215: 200 g | Pending |
| R54 (`snack-egg-tomato-toast`) | Egg & tomato toast | 173424: 50 g; 170457: 100 g; 172689: 25 g | Pending |
| R55 (`snack-yogurt-peanut-apple`) | Yogurt-peanut dip with apple | 170894: 100 g; 172470: 16 g; 171688: 100 g | Pending |
| R56 (`snack-savory-cottage`) | Savory cottage cheese & cucumber | 172182: 150 g; 168409: 100 g; 170457: 75 g; 171413: 4.5 g | Pending |

## Findings and corrective review form

| Field | Entry |
| --- | --- |
| Finding ID / reviewer scope | Pending |
| Affected movement/recipe/rule IDs | Pending |
| Observed problem and why it matters | Pending |
| Severity | Blocker / major / minor / editorial |
| Proposed correction and supporting source | Pending |
| Implementation commit | Pending |
| Automated or manual retest evidence | Pending |
| Reviewer retest disposition and date | Pending |
| Final accepted scope and remaining limits | Pending |

A blocker includes unsafe or materially misleading guidance. A disclaimer is not automatically an adequate fix for an unsafe recommendation. The reviewer decides whether a correction resolves the finding within their scope. Changes to recipes, imagery, doses of training, nutrition rules, populations or public claims reopen relevant rows.

## Request-for-review draft — not sent

Subject: Version-specific independent review of Stride & Summit

We are preparing an adult educational strength/running/climbing and meal-planning app for a small pilot. We would like a quote for an independent review within your professional scope. The packet includes source-linked movement/recipe/rule matrices, synthetic examples and fields for findings and corrected-version sign-off. We do not need access to your client data and will not share customer health records.

Please confirm your credentials and relevant scope, availability, fixed or capped fee, estimated turnaround, deliverables and whether one corrective review is included. Please identify any sections outside your competence. We will agree to the scope and fee before beginning. We will not represent your review as endorsement or use your name publicly without your written permission.

Owner contact, exact release commit and budget: to be supplied before sending.
