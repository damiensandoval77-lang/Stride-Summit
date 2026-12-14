# Meal plan and ingredient audit

**Scope:** every current meal recipe, snack, ingredient mapping, nutrient calculation, and purchase-basis assumption. This is a software/data audit, not registered-dietitian approval or an allergy guarantee. Release verification requires the same-commit **Verify and deploy** workflow and its production evidence; this document does not claim a live pass.

The initial application audit used baseline `ed978739`. Application logic, presentation, and test fixes are tracked by the corrective commit. `data/recipe-portions.json` remains the canonical reference: each pair is an FDC food ID and grams of that food's edible/reference state for **one base serving**. Portion multipliers scale these grams and nutrients together.

## Complete source verification

- **20 meal recipes and 4 snacks**, containing **91 ingredient references** to **49 distinct USDA SR Legacy foods**, were inspected.
- The existing builder was rerun. Both pinned Git blob digests verified and the generated nutrient values reproduced unchanged.
- The [official USDA April 2018 SR Legacy CSV archive](https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip), linked from the [USDA download page](https://fdc.nal.usda.gov/download-datasets/), was downloaded independently. Its SHA-256 was `b80817294b8850530aaedf2e515c02593b1824f763a0ff356e5c2081643e6fd0`.
- All **49 descriptions and 293 available source nutrient values** matched the pinned build source. All **144 resulting recipe nutrient cells** matched the generated data, including the unknown value. No FDC ID or gram quantity needed a numeric correction.
- Official `nutrient.csv` confirms IDs 1008/1003/1005/1004/1079/1093 as energy/protein/carbohydrate/fat/fiber/sodium, with units kcal/g/g/g/g/mg respectively. The builder multiplies each per-100-g value by edible grams / 100, sums ingredients, and rounds once to one decimal.
- FDC **172467 (cooked tempeh)** lacks fiber in this source. The complete tempeh recipe's fiber is therefore **unknown**, not zero. The application omits a numerical fiber claim for that recipe.
- After the application wording corrections, all **91 leading ingredient gram quantities** in the 20 recipes and 4 snacks were compared with their canonical mappings: **zero differences**. Questionable household approximations for Greek yogurt, mixed vegetables, bread/toast, and pasta were removed. The common storage copy includes the 3–4-day limit and conditional reheating wording.

The [USDA SR Legacy documentation](https://www.ars.usda.gov/ARSUserFiles/80400525/Data/SR-Legacy/SR-Legacy_Doc.pdf) describes the reference database. It does not validate these editorial recipes, household conversions, selected brands, or personal dietary adequacy. Source energy is used directly; it is not replaced with a universal 4/4/9 approximation.

## Reproducible findings and correction contracts

| Finding | Reproduction / consequence | Required corrective behavior |
| --- | --- | --- |
| Snacks omit reference ingredients during exclusion matching | Excluding blueberries removed blueberry-based meals but left the cottage-cheese/berries snack, despite its 74 g blueberry reference. | Meals and snacks use the same ingredient/source matching rules. |
| Compound-food aliases are incomplete | A chickpea exclusion left hummus in a wrap and snack. | Handle known compound references such as hummus/chickpeas and sesame/tahini, while retaining package-label and cross-contact cautions. |
| Milk matching includes plant milk accidentally | Dairy or milk exclusion removed vegan peanut-banana oats because its soy-milk text contained milk. | Distinguish dairy milk from the specified plant milk; continue to honor soy exclusions. |
| Displayed preparation state differs from nutrient state | Examples include unspecified salmon/tempeh weights compared with cooked references, and roasted/raw-looking potato instructions compared with boiled cooked flesh. | Leading gram quantities specify cooked, drained, raw, or edible state. Preparation follows that basis. |
| Source subtype is hidden by a generic name | References use nonfat Greek yogurt, 2% cottage cheese, salted rice, no-salt-added sauce/tuna, and specific blueberry/spinach proxies. | Name those assumptions so the shopping and recipe choices do not silently change the reference food. |
| Counted ingredients are absent from some steps | Some oil and honey quantities contribute nutrients and shopping amounts without being mentioned in preparation. | Instructions use every counted ingredient; no uncounted added oil is implied. |
| Prepared weights are used as raw purchase weights | Cooked potato flesh, cooked/drained vegetables, prepared tempeh and frozen-food yields cannot be inferred from their prepared gram weights alone. | Describe the required prepared yield when no validated conversion is available. Do not invent a new yield multiplier. |
| Toast and untoasted bread are merged by name | Separate FDC foods 172689 and 172688 share a grocery key despite different moisture/preparation states. | Preserve the separate reference states; do not add unlike prepared/raw masses as if interchangeable. |

The allergy filter is a preference aid. The [FDA's major-allergen guidance](https://www.fda.gov/food/buy-store-serve-safe-food/food-allergies-what-you-need-know) identifies milk, egg, fish, crustacean shellfish, tree nuts, peanut, wheat, soybean, and sesame. Composite foods and brands may contain ingredients not enumerated by these generic FDC descriptions. Granola, bread, pasta, tortillas, hummus, sauces, and mixed vegetables require package checks; a Vegan or Vegetarian tag is not a medical suitability claim.

## Every recipe and snack: serving-basis disposition

All entries below were checked against the mapping and official source. Household cups, slices, and fruit counts are approximate; the stated grams are authoritative for these estimates. The source portion table itself shows why a universal conversion is inappropriate: pasta cups vary by shape/packing, mixed vegetables have a different cup weight from this editorial portion, and the selected Greek-yogurt record lists a 170 g container without a cup measure.

| ID / recipe | Dietary tag | Ingredient references: FDC ID × grams | Basis and preparation review |
| --- | --- | --- | --- |
| `oats` — Berry overnight oats | Vegetarian | 173904 × 40; 170894 × 170; 171711 × 74; 170554 × 12 | Nonfat yogurt; blueberry reference; chilled preparation. |
| `chicken` — Chicken rice bowl | Omnivore | 171477 × 150; 168935 × 158; 169967 × 156; 171413 × 4.5 | Cooked chicken, cooked salted rice, drained broccoli; include counted oil. |
| `tofu` — Tofu & quinoa bowl | Vegan | 172475 × 200; 168917 × 139; 170472 × 150; 171413 × 13.5 | Calcium-set firm tofu; cooked quinoa and drained vegetables; include oil. |
| `eggs` — Egg & avocado toast | Vegetarian | 173424 × 100; 172688 × 56; 171705 × 75 | Hard-boiled edible egg weight; bread weighed before toasting; firm whites and yolks. |
| `lentils` — Lentil tomato stew | Vegan | 172421 × 198; 170457 × 180; 168935 × 79; 171413 × 4.5 | Cooked unsalted lentils; salted rice reference; include counted oil. |
| `salmon` — Salmon & potatoes | Omnivore | 175168 × 150; 170438 × 250; 168462 × 30; 171413 × 4.5 | Cooked farmed Atlantic salmon; boiled potato flesh rather than an unspecified raw/roasted weight. |
| `yogurt` — Greek yogurt fruit bowl | Vegetarian | 170894 × 245; 173944 × 118; 171646 × 30; 171711 × 74 | Nonfat yogurt; edible banana; granola is a generic reference, not a brand formula. |
| `peanut-oats` — Peanut butter banana oats | Vegan | 173904 × 40; 173944 × 118; 172470 × 32; 175215 × 180 | Unsalted peanut butter; fortified unsweetened soy milk is not dairy milk. |
| `bean-wrap` — Black bean & avocado wrap | Vegan | 174081 × 50; 173735 × 129; 171705 × 75; 174524 × 130 | Weighed tortilla; follow any required package cooking; include salsa. |
| `turkey` — Turkey pasta bowl | Omnivore | 171506 × 120; 169737 × 210; 169074 × 125; 168462 × 30 | Cooked ground turkey rather than an unspecified lean/raw amount; no-salt-added sauce. |
| `chickpea` — Chickpea couscous salad | Vegan | 173757 × 123; 169700 × 118; 168409 × 75; 170457 × 75; 171413 × 13.5 | Separate cucumber and tomato amounts; cooked chickpeas/couscous; include oil. |
| `tempeh` — Tempeh sweet potato plate | Vegan | 172467 × 150; 168483 × 150; 168462 × 30; 171413 × 4.5 | Cooked tempeh; baked sweet-potato flesh; spinach proxy; fiber remains unknown. |
| `tofu-scramble` — Tofu scramble & potatoes | Vegan | 172475 × 200; 170438 × 200; 170108 × 75; 168462 × 30; 171413 × 4.5 | Boiled potato flesh; separate pepper/spinach weights; include oil. |
| `cottage-toast` — Cottage cheese & fruit toast | Vegetarian | 172182 × 170; 172689 × 56; 167776 × 178; 169640 × 7 | 2% cottage cheese; toast weight after toasting; use the counted honey. |
| `chickpea-breakfast` — Chickpea breakfast skillet | Vegan | 173757 × 164; 170438 × 150; 168462 × 30; 171413 × 4.5 | Cooked chickpeas and potato flesh; use counted oil. |
| `tuna-potato` — Tuna & potato salad | Omnivore | 171986 × 120; 170438 × 250; 169141 × 125; 171413 × 13.5 | No-salt-added water-packed tuna, drained; cooked potato/green-bean weights. |
| `bean-pasta` — White bean pasta | Vegan | 175203 × 179; 169737 × 140; 169074 × 125; 171413 × 4.5 | Cooked wheat pasta and white beans; no-salt-added sauce; use counted oil; check vegan suitability. |
| `chicken-wrap` — Chicken hummus wrap | Omnivore | 171477 × 120; 174081 × 70; 174289 × 60; 169249 × 30; 168409 × 70 | Cooked chicken; package-directed tortilla preparation; explicit lettuce/cucumber; hummus exclusions. |
| `edamame-rice` — Edamame rice bowl | Vegan | 168411 × 155; 168935 × 158; 170472 × 150; 171016 × 4.5 | Cooked shelled edamame and drained vegetables; salted rice reference; sesame oil. |
| `egg-bean-bowl` — Egg & black bean bowl | Vegetarian | 173424 × 100; 173735 × 129; 168935 × 79; 171705 × 75; 174524 × 130 | Hard-boiled egg weight; cooked black beans/rice; use avocado and salsa. |
| `snack-apple-yogurt` — Apple and Greek yogurt | Vegetarian | 171688 × 182; 170894 × 170 | Edible apple and nonfat yogurt. |
| `snack-hummus-carrot` — Hummus and carrots | Vegan | 174289 × 60; 170393 × 128 | Prepared hummus and raw carrots; compound-ingredient exclusions. |
| `snack-edamame-fruit` — Edamame and orange | Vegan | 168411 × 116; 169097 × 131 | Cooked shelled edamame; explicit peeled orange reference. |
| `snack-cottage-berries` — Cottage cheese and blueberries | Vegetarian | 172182 × 170; 171711 × 74 | 2% cottage cheese; explicit blueberry reference must participate in exclusion matching. |

## Nutrients for one base serving

These values reproduce the verified ingredient arithmetic. They are estimates, not daily targets, nutrient limits, or proof that the three displayed meals constitute a complete diet. Suggested portions can differ from one base serving; the UI must scale ingredients and values consistently. An em dash means unknown.

| Recipe/snack ID | kcal | Protein g | Carbohydrate g | Fat g | Fiber g | Sodium mg |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `oats` | 352.4 | 25.1 | 49.0 | 7.2 | 9.9 | 66.3 |
| `chicken` | 547.3 | 54.5 | 55.7 | 10.9 | 5.8 | 778.6 |
| `tofu` | 671.6 | 44.9 | 54.8 | 33.8 | 15.1 | 90.5 |
| `eggs` | 416.1 | 21.1 | 31.4 | 23.6 | 8.4 | 384.1 |
| `lentils` | 404.6 | 21.6 | 69.1 | 5.8 | 18.1 | 314.8 |
| `salmon` | 573.2 | 38.7 | 51.4 | 23.4 | 5.2 | 125.3 |
| `yogurt` | 438.4 | 30.9 | 62.7 | 8.9 | 7.5 | 97.9 |
| `peanut-oats` | 507.4 | 18.8 | 64.3 | 22.3 | 9.6 | 75.6 |
| `bean-wrap` | 483.0 | 19.8 | 68.6 | 16.8 | 23.6 | 1239.3 |
| `turkey` | 612.3 | 47.4 | 72.5 | 14.9 | 6.3 | 133.1 |
| `chickpea` | 478.0 | 16.5 | 66.8 | 17.1 | 12.3 | 20.0 |
| `tempeh` | 474.2 | 33.7 | 43.6 | 21.9 | — | 98.8 |
| `tofu-scramble` | 528.2 | 39.9 | 51.4 | 22.5 | 10.4 | 62.8 |
| `cottage-toast` | 442.5 | 27.6 | 69.2 | 6.4 | 9.7 | 842.1 |
| `chickpea-breakfast` | 446.1 | 18.2 | 76.3 | 9.0 | 15.8 | 41.3 |
| `tuna-potato` | 519.8 | 37.6 | 60.2 | 15.1 | 8.5 | 71.5 |
| `bean-pasta` | 539.8 | 27.0 | 94.8 | 6.8 | 15.7 | 26.0 |
| `chicken-wrap` | 572.2 | 49.6 | 44.5 | 21.9 | 10.9 | 786.1 |
| `edamame-rice` | 530.2 | 27.0 | 78.0 | 13.2 | 15.3 | 665.4 |
| `egg-bean-bowl` | 585.7 | 29.6 | 69.0 | 22.7 | 19.0 | 1356.6 |
| `snack-apple-yogurt` | 194.9 | 17.8 | 31.3 | 1.0 | 4.4 | 63.0 |
| `snack-hummus-carrot` | 194.7 | 5.9 | 21.3 | 11.0 | 6.9 | 343.9 |
| `snack-edamame-fruit` | 201.9 | 15.0 | 25.7 | 6.2 | 9.2 | 7.0 |
| `snack-cottage-berries` | 179.9 | 18.3 | 18.8 | 4.1 | 1.8 | 524.3 |

## Every referenced ingredient record

All available values for every food below matched the official archive. The description records the food whose edible weight is used in the calculation; it is not a guarantee that an arbitrary supermarket product has identical composition.

| FDC record | Verified reference description |
| --- | --- |
| [167776](https://fdc.nal.usda.gov/food-details/167776/nutrients) | Pears, raw, bartlett (Includes foods for USDA's Food Distribution Program) |
| [168409](https://fdc.nal.usda.gov/food-details/168409/nutrients) | Cucumber, with peel, raw |
| [168411](https://fdc.nal.usda.gov/food-details/168411/nutrients) | Edamame, frozen, prepared |
| [168462](https://fdc.nal.usda.gov/food-details/168462/nutrients) | Spinach, raw |
| [168483](https://fdc.nal.usda.gov/food-details/168483/nutrients) | Sweet potato, cooked, baked in skin, flesh, without salt |
| [168917](https://fdc.nal.usda.gov/food-details/168917/nutrients) | Quinoa, cooked |
| [168935](https://fdc.nal.usda.gov/food-details/168935/nutrients) | Rice, white, long-grain, regular, cooked, unenriched, with salt |
| [169074](https://fdc.nal.usda.gov/food-details/169074/nutrients) | Tomato sauce, canned, no salt added |
| [169097](https://fdc.nal.usda.gov/food-details/169097/nutrients) | Oranges, raw, all commercial varieties |
| [169141](https://fdc.nal.usda.gov/food-details/169141/nutrients) | Beans, snap, green, cooked, boiled, drained, without salt |
| [169249](https://fdc.nal.usda.gov/food-details/169249/nutrients) | Lettuce, green leaf, raw |
| [169640](https://fdc.nal.usda.gov/food-details/169640/nutrients) | Honey |
| [169700](https://fdc.nal.usda.gov/food-details/169700/nutrients) | Couscous, cooked |
| [169737](https://fdc.nal.usda.gov/food-details/169737/nutrients) | Pasta, cooked, enriched, without added salt |
| [169967](https://fdc.nal.usda.gov/food-details/169967/nutrients) | Broccoli, cooked, boiled, drained, without salt |
| [170108](https://fdc.nal.usda.gov/food-details/170108/nutrients) | Peppers, sweet, red, raw |
| [170393](https://fdc.nal.usda.gov/food-details/170393/nutrients) | Carrots, raw |
| [170438](https://fdc.nal.usda.gov/food-details/170438/nutrients) | Potatoes, boiled, cooked in skin, flesh, without salt |
| [170457](https://fdc.nal.usda.gov/food-details/170457/nutrients) | Tomatoes, red, ripe, raw, year round average |
| [170472](https://fdc.nal.usda.gov/food-details/170472/nutrients) | Vegetables, mixed, frozen, cooked, boiled, drained, without salt |
| [170554](https://fdc.nal.usda.gov/food-details/170554/nutrients) | Seeds, chia seeds, dried |
| [170894](https://fdc.nal.usda.gov/food-details/170894/nutrients) | Yogurt, Greek, plain, nonfat (Includes foods for USDA's Food Distribution Program) |
| [171016](https://fdc.nal.usda.gov/food-details/171016/nutrients) | Oil, sesame, salad or cooking |
| [171413](https://fdc.nal.usda.gov/food-details/171413/nutrients) | Oil, olive, salad or cooking |
| [171477](https://fdc.nal.usda.gov/food-details/171477/nutrients) | Chicken, broilers or fryers, breast, meat only, cooked, roasted |
| [171506](https://fdc.nal.usda.gov/food-details/171506/nutrients) | Turkey, Ground, cooked |
| [171646](https://fdc.nal.usda.gov/food-details/171646/nutrients) | Cereals ready-to-eat, granola, homemade |
| [171688](https://fdc.nal.usda.gov/food-details/171688/nutrients) | Apples, raw, with skin (Includes foods for USDA's Food Distribution Program) |
| [171705](https://fdc.nal.usda.gov/food-details/171705/nutrients) | Avocados, raw, all commercial varieties |
| [171711](https://fdc.nal.usda.gov/food-details/171711/nutrients) | Blueberries, raw |
| [171986](https://fdc.nal.usda.gov/food-details/171986/nutrients) | Fish, tuna, light, canned in water, without salt, drained solids |
| [172182](https://fdc.nal.usda.gov/food-details/172182/nutrients) | Cheese, cottage, lowfat, 2% milkfat |
| [172421](https://fdc.nal.usda.gov/food-details/172421/nutrients) | Lentils, mature seeds, cooked, boiled, without salt |
| [172467](https://fdc.nal.usda.gov/food-details/172467/nutrients) | Tempeh, cooked |
| [172470](https://fdc.nal.usda.gov/food-details/172470/nutrients) | Peanut butter, smooth style, without salt |
| [172475](https://fdc.nal.usda.gov/food-details/172475/nutrients) | Tofu, raw, firm, prepared with calcium sulfate |
| [172688](https://fdc.nal.usda.gov/food-details/172688/nutrients) | Bread, whole-wheat, commercially prepared |
| [172689](https://fdc.nal.usda.gov/food-details/172689/nutrients) | Bread, whole-wheat, commercially prepared, toasted |
| [173424](https://fdc.nal.usda.gov/food-details/173424/nutrients) | Egg, whole, cooked, hard-boiled |
| [173735](https://fdc.nal.usda.gov/food-details/173735/nutrients) | Beans, black, mature seeds, cooked, boiled, without salt |
| [173757](https://fdc.nal.usda.gov/food-details/173757/nutrients) | Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, without salt |
| [173904](https://fdc.nal.usda.gov/food-details/173904/nutrients) | Cereals, oats, regular and quick, not fortified, dry |
| [173944](https://fdc.nal.usda.gov/food-details/173944/nutrients) | Bananas, raw |
| [174081](https://fdc.nal.usda.gov/food-details/174081/nutrients) | Tortillas, ready-to-bake or -fry, whole wheat |
| [174289](https://fdc.nal.usda.gov/food-details/174289/nutrients) | Hummus, commercial |
| [174524](https://fdc.nal.usda.gov/food-details/174524/nutrients) | Sauce, salsa, ready-to-serve |
| [175168](https://fdc.nal.usda.gov/food-details/175168/nutrients) | Fish, salmon, Atlantic, farmed, cooked, dry heat |
| [175203](https://fdc.nal.usda.gov/food-details/175203/nutrients) | Beans, white, mature seeds, cooked, boiled, without salt |
| [175215](https://fdc.nal.usda.gov/food-details/175215/nutrients) | Soymilk (all flavors), unsweetened, with added calcium, vitamins A and D |

## Grocery quantities and household measures

Every one of the 49 reference foods has a grocery-catalog entry. Reference grams must remain separate from quantities to purchase:

- Cooked potato flesh (170438), baked sweet-potato flesh (168483), cooked/drained broccoli (169967), and green beans (169141) need a prepared-yield explanation. The same mass of unpeeled/raw produce is not a guaranteed sufficient purchase.
- Cooked tempeh (172467), prepared edamame (168411), and cooked/drained mixed vegetables (170472) likewise need preparation-yield handling rather than an assumed one-to-one package conversion.
- Bread (172688) and toast (172689) retain their distinct before/after-toasting basis.
- Existing chicken/turkey/salmon raw-yield assumptions and quinoa/rice/couscous/pasta dry-yield assumptions are editorial estimates, not USDA-certified conversion factors. Actual method, product, trimming, and drainage change yield.
- Package sizes, drained can weights, and whole-fruit counts are purchasing assumptions. Round purchases upward, show the reference amount separately, and ask users to check packaging and pantry quantities.
- Nutrition changes when users select a different yogurt fat content, salted/unsalted product, plant-milk formulation, granola, or sauce. Such substitutions are permitted food choices; they are not exact matches to the table above.

## Preparation and storage review

The corrected steps specify cooking poultry to **165°F / 74°C**, fish to **145°F / 63°C**, and eggs until both white and yolk are firm. If reheating cooked leftovers, reach **165°F / 74°C**. A food thermometer is the verification method for meat/fish temperatures. These values match the [FoodSafety.gov cooking chart](https://www.foodsafety.gov/food-safety-charts/safe-minimum-internal-temperatures) and [FDA egg-safety guidance](https://www.fda.gov/food/buy-store-serve-safe-food/what-you-need-know-about-egg-safety).

For two-night preparation, refrigerate promptly in shallow containers at **40°F / 4°C or below**, within two hours, or within one hour above **90°F / 32°C**. A seven-day menu is not an instruction to refrigerate every prepared meal for seven days. USDA advises using refrigerated cooked leftovers within **3–4 days** or freezing for longer storage. Keep cold foods cold; not every chilled recipe needs reheating. See [USDA leftover handling](https://ask.fsis.usda.gov/article/How-do-I-handle-leftovers-safely) and the [FoodSafety.gov storage chart](https://www.foodsafety.gov/food-safety-charts/cold-food-storage-charts).

Tortillas and frozen/cooked staples follow their actual package preparation instructions. Raw poultry is kept separate from ready-to-eat ingredients, produce is washed, and ingredients are measured in the stated state. Prep-time estimates assume ready-to-use cooked staples; they are not guaranteed elapsed times for cooking every ingredient from raw.

## Generator and interaction findings

| Baseline behavior | Correction and local coverage |
| --- | --- |
| Higher-protein/endurance ranking restricted selection to the top three candidates, producing only three distinct daily menus in a seven-day week. | Goal ranking now retains broader recipe variety. With no exclusions, all seven daily menus are distinct in the dietary/goal combinations below. |
| Regenerate could reproduce the same menu. | When the available choices permit it, regeneration produces an alternative; it does not imply variety is possible with a single eligible recipe. |
| Changing the fuel goal could leave an existing menu unchanged without explaining that the new goal had not been applied. | A visible pending-change notice explains when regeneration is needed. |
| Meals, snacks, swaps, and compound ingredients did not consistently share exclusion behavior. | Shared filtering covers every selection path and includes reference ingredients, compound aliases, and dairy-versus-soy-milk handling. |
| The grocery freshness comparison missed an old list that was a strict subset of the newly required ingredients. One-decimal kilogram formatting could also round a purchasing amount back down. | Freshness accounts for missing as well as obsolete entries. Weight formatting retains the upward-rounded gram amount when expressed in kilograms. |
| Two-night preparation repeated tomorrow's dinner without making the batch quantity sufficiently clear. | Batch guidance distinguishes the amount to prepare for both dinners from the serving amount for each meal. |

The no-exclusion local matrix measured the following distinct recipes across each seven-day menu. **Each listed combination produced seven distinct daily menus.** These are variety checks, not nutritional adequacy scores.

| Dietary preference | Balanced | Higher protein | More endurance fuel |
| --- | ---: | ---: | ---: |
| Any / Omnivore | 20 | 17 | 17 |
| Vegetarian | 15 | 14 | 14 |
| Vegan | 10 | 10 | 10 |

Pools containing only one or two eligible recipes necessarily repeat ingredients/recipes; the interface explains limited variety rather than inserting an excluded choice. Local matrix coverage reports **840 contexts, 2,520 menus, 8,406 swap cases, 91 ingredient references, and 273 scaled-ingredient checks**. These results describe local corrective validation and are not a production pass.

## Release evidence and limits

The corrective commit must pass its **Verify and deploy** gates. Use that same run's predeployment logs and `mobile-screenshots` artifact, plus its live `production-acceptance-evidence` artifact. Expected/running source identities must agree. Local arithmetic and source review do not establish a live pass.

Regression coverage should independently check complete recipe/snack ID coverage, all mapped ingredients and gram scaling, source-unknown handling, exclusions in every meal/snack/swap path, dietary tags, bounded menu variety, portion changes, grocery refresh, safe upward rounding, prepared-weight labels, and exact restoration. Do not use the same filtering function as both implementation and the sole expected-result oracle.

No dietitian has approved these recipes or a complete daily intake. Adequate fueling, reliable micronutrient sources, allergies, medical restrictions, individual protein/energy needs, and the suitability of any dietary pattern require individualized judgment. The [independent review packet](COACH_DIETITIAN_REVIEW.md) remains open.

The **20-recipe / 4-snack library is a limited starting collection**, not a comprehensive culinary or clinical nutrition library. Repeated meals are expected, especially after exclusions narrow the pool. Auditing every current entry does not mean every dietary preference, cultural food pattern, medical restriction, brand variation, or nutrient requirement is represented. Missing or sparse matches should be disclosed; they must not be filled with incompatible recipes merely to complete a weekly grid.
