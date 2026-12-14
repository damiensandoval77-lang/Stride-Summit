# Recipe-library expansion

## Scope and inventory

This change adds **24 meals and 8 snacks**, bringing the library to **44 meals and 12 snacks**. It adds **138 ingredient references**, for **229 total references**, using the same **49 USDA FoodData Central SR Legacy foods** verified in [the meal-plan audit](MEAL_PLAN_AUDIT.md). The original 24 recipe/snack gram mappings are unchanged.

The new meals include eight breakfasts, six of them vegan, and sixteen mains. Fourteen new meals are Vegan, five Vegetarian, and five Omnivore. Five new snacks are Vegan and three Vegetarian. Across the complete library, there are 24 Vegan, 10 Vegetarian, and 10 Omnivore meals; 15 breakfasts, including 9 Vegan options; and 7 Vegan plus 5 Vegetarian snacks.

The added preparations include fruit porridge, smoothies, savory breakfast toast, wraps, sandwiches, grain salads, soups, savory oats, peanut-sauce noodles, potato mash, and lentil-potato cakes. Each new recipe has a different FDC ingredient set from every original and other new entry; different amounts alone do not count as a new combination.

Of the 24 new meals, 20 have preparation estimates of 15 minutes or less and 13 use budget tier 1. All eight added snacks take an estimated 5–10 minutes. These are editorial estimates assuming ready-to-use cooked, drained, and, where needed, chilled staples. Time for cooking dried beans, roasting raw meat, baking whole potatoes, or safely chilling a batch is additional. Budget tiers describe ingredient choices, not current local prices.

### New meals

| ID | Meal | Slot | Diet | Prep estimate | Budget tier |
| --- | --- | --- | --- | --- | --- |
| `apple-chia-oats` | Apple & chia porridge | Breakfast | Vegan | 10 min | 1 |
| `blueberry-soy-smoothie` | Blueberry, banana & oat smoothie | Breakfast | Vegan | 5 min | 2 |
| `pear-quinoa-porridge` | Pear & quinoa breakfast porridge | Breakfast | Vegan | 10 min | 2 |
| `white-bean-toast` | White bean & tomato toast | Breakfast | Vegan | 10 min | 1 |
| `hummus-breakfast-wrap` | Hummus & avocado breakfast wrap | Breakfast | Vegan | 10 min | 2 |
| `sweet-potato-peanut-breakfast` | Peanut butter sweet-potato breakfast | Breakfast | Vegan | 10 min | 1 |
| `egg-spinach-sandwich` | Egg, spinach & yogurt sandwich | Breakfast | Vegetarian | 10 min | 1 |
| `savory-cottage-quinoa` | Savory cottage cheese & quinoa bowl | Breakfast | Vegetarian | 10 min | 2 |
| `lentil-savory-oats` | Savory lentil & tomato oats | Main | Vegan | 15 min | 1 |
| `black-bean-sweet-potato` | Black bean & avocado sweet potato | Main | Vegan | 15 min | 1 |
| `peanut-tofu-pasta` | Peanut tofu & broccoli noodles | Main | Vegan | 15 min | 2 |
| `chickpea-sandwich` | Mashed chickpea & avocado sandwich | Main | Vegan | 10 min | 1 |
| `white-bean-vegetable-soup` | White bean & vegetable soup with bread | Main | Vegan | 15 min | 1 |
| `tempeh-couscous` | Tempeh, pepper & couscous skillet | Main | Vegan | 20 min | 2 |
| `edamame-quinoa-salad` | Edamame & quinoa crunch salad | Main | Vegan | 15 min | 2 |
| `lentil-potato-cakes` | Lentil-potato cakes with chopped salad | Main | Vegan | 25 min | 1 |
| `egg-couscous-salad` | Egg & couscous chopped salad | Main | Vegetarian | 15 min | 1 |
| `cottage-broccoli-potato` | Broccoli potato mash with cottage cheese | Main | Vegetarian | 15 min | 1 |
| `yogurt-spinach-pasta` | Creamy yogurt, spinach & tomato pasta | Main | Vegetarian | 15 min | 1 |
| `chicken-orange-couscous` | Chicken & orange couscous salad | Main | Omnivore | 15 min | 2 |
| `turkey-bean-chili` | Turkey & black bean chili with rice | Main | Omnivore | 20 min | 2 |
| `tuna-white-bean-toast` | Tuna & white bean toast | Main | Omnivore | 10 min | 1 |
| `salmon-spinach-pasta` | Salmon & spinach tomato pasta | Main | Omnivore | 20 min | 3 |
| `chicken-potato-soup` | Chicken & potato vegetable soup | Main | Omnivore | 15 min | 2 |

### New snacks

| ID | Snack | Diet | Prep estimate | Budget tier |
| --- | --- | --- | --- | --- |
| `snack-peanut-banana-toast` | Peanut butter & banana toast | Vegan | 5 min | 1 |
| `snack-pear-peanut` | Pear with peanut butter | Vegan | 5 min | 1 |
| `snack-white-bean-dip` | White bean dip & crunchy vegetables | Vegan | 10 min | 1 |
| `snack-hummus-pepper-roll` | Hummus & pepper tortilla roll | Vegan | 10 min | 1 |
| `snack-blueberry-chia-soy` | Blueberry chia soy smoothie | Vegan | 5 min | 2 |
| `snack-egg-tomato-toast` | Egg & tomato toast | Vegetarian | 5 min | 1 |
| `snack-yogurt-peanut-apple` | Yogurt-peanut dip with apple | Vegetarian | 5 min | 1 |
| `snack-savory-cottage` | Savory cottage cheese & cucumber | Vegetarian | 5 min | 1 |

Budget tier 1 means budget staples, tier 2 moderate ingredients, and tier 3 higher-cost ingredients. These labels are comparative editorial categories.

## Integration contract

- `data/recipe-expansion.json` contains `recipes` and `snacks`. Every entry has `id`, `name`, `type`, `ingredients`, `steps`, `prepMinutes`, and `budgetTier`. Meals additionally use `slot: "breakfast"` or `slot: "main"`; snacks omit `slot`.
- `data/recipe-portions.json` remains the complete nutrient mapping. Each new ID has ordered `[fdcId, edibleGrams]` pairs. The order and grams exactly match its visible ingredient strings. Ingredient strings begin with a numeric gram quantity so the existing portion-scaling helper can scale them.
- `scripts/build_nutrition.py` validates and appends the expansion as `window.STRIDE_RECIPE_EXPANSION` in generated `nutrition-data.js`. The application merges recipes and snacks before attaching computed nutrients, derives breakfast membership from `slot`, and maps prep/budget metadata into the existing practical-choice controls.
- Source foods, all numeric nutrient values, and grocery reference modes remain the existing verified records. The change introduces no new food-data downloads or third-party recipe text. Recipe directions are newly authored.
- Snacks need their preparation instructions displayed when applicable. Package-directed tortilla cooking, prepared-egg assumptions, and chilled storage instructions are part of the recipe rather than optional implementation notes.

## Serving weights and nutrient provenance

Every ingredient quantity refers to the stated edible state. Dry oats are weighed dry; quinoa, rice, couscous, and pasta are weighed cooked. Beans and lentils use cooked, drained edible amounts. Potatoes use boiled flesh and sweet potatoes baked flesh. Chicken uses roasted cooked breast, turkey cooked ground meat, salmon dry-heat cooked farmed Atlantic salmon, tuna drained no-salt-added water-packed solids, and eggs peeled hard-boiled weight. Tofu is weighed before cooking and tempeh afterward. Bread and toast use their separate before/after-toasting references. Added oils and peanut butter appear in both the grams and the directions. Water is the only uncounted recipe ingredient.

The builder uses the pinned SR Legacy mirror documented in the earlier audit. That audit independently compared the 49 food descriptions and 293 available nutrient values with the [official USDA SR Legacy archive](https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip), SHA-256 `b80817294b8850530aaedf2e515c02593b1824f763a0ff356e5c2081643e6fd0`, and found no differences. USDA explains the reference dataset and its limitations in the [FoodData Central documentation](https://fdc.nal.usda.gov/data-documentation/).

For each nutrient, the builder sums reference values per 100 g multiplied by edible grams / 100, then rounds once to one decimal. The six fields are energy (kcal), protein, carbohydrate, fat and fiber (g), and sodium (mg). Missing optional data remain unknown: the cooked-tempeh record has no fiber value, so the new `tempeh-couscous` recipe retains `fiber: null`. Brand formulations, added seasonings, preparation loss, and personal serving choices can change the actual totals.

### New ingredient-reference ledger

The authoritative machine-readable pairs are in `data/recipe-portions.json`; this ledger makes the expansion reviewable without executing the builder.

| ID | FDC ID × edible grams, in visible ingredient order |
| --- | --- |
| `apple-chia-oats` | 173904 × 50; 175215 × 200; 171688 × 150; 170554 × 12 |
| `blueberry-soy-smoothie` | 171711 × 100; 173944 × 118; 173904 × 40; 175215 × 250 |
| `pear-quinoa-porridge` | 168917 × 185; 175215 × 180; 167776 × 178; 170554 × 12 |
| `white-bean-toast` | 175203 × 140; 172688 × 64; 170457 × 100; 171413 × 4.5 |
| `hummus-breakfast-wrap` | 174081 × 60; 174289 × 60; 171705 × 50; 168409 × 75 |
| `sweet-potato-peanut-breakfast` | 168483 × 200; 172470 × 24; 173944 × 80; 175215 × 200 |
| `egg-spinach-sandwich` | 173424 × 100; 172688 × 64; 168462 × 30; 170457 × 75; 170894 × 30 |
| `savory-cottage-quinoa` | 168917 × 160; 172182 × 170; 168409 × 100; 170457 × 100; 171413 × 4.5 |
| `lentil-savory-oats` | 173904 × 60; 172421 × 160; 169074 × 125; 168462 × 30; 171413 × 4.5 |
| `black-bean-sweet-potato` | 168483 × 250; 173735 × 160; 174524 × 60; 171705 × 50 |
| `peanut-tofu-pasta` | 172475 × 150; 169737 × 160; 172470 × 24; 170108 × 80; 169967 × 100 |
| `chickpea-sandwich` | 173757 × 160; 171705 × 50; 168409 × 60; 172688 × 70; 169249 × 30 |
| `white-bean-vegetable-soup` | 175203 × 180; 170472 × 150; 170457 × 150; 171413 × 4.5; 172688 × 64 |
| `tempeh-couscous` | 172467 × 120; 169700 × 170; 170108 × 100; 169074 × 125; 171413 × 4.5 |
| `edamame-quinoa-salad` | 168411 × 155; 168917 × 160; 168409 × 100; 170393 × 75; 171016 × 4.5 |
| `lentil-potato-cakes` | 172421 × 160; 170438 × 200; 173904 × 25; 171413 × 9; 170457 × 100; 168409 × 100 |
| `egg-couscous-salad` | 173424 × 100; 169700 × 180; 168409 × 100; 170457 × 100; 171413 × 4.5 |
| `cottage-broccoli-potato` | 170438 × 250; 172182 × 170; 169967 × 156; 171413 × 4.5 |
| `yogurt-spinach-pasta` | 169737 × 180; 170894 × 170; 168462 × 60; 170457 × 100; 171413 × 4.5 |
| `chicken-orange-couscous` | 171477 × 120; 169700 × 180; 169097 × 100; 168462 × 30; 171413 × 4.5 |
| `turkey-bean-chili` | 171506 × 100; 173735 × 140; 170457 × 150; 168935 × 120; 174524 × 60 |
| `tuna-white-bean-toast` | 171986 × 100; 175203 × 140; 172688 × 64; 170457 × 100; 171413 × 4.5 |
| `salmon-spinach-pasta` | 175168 × 120; 169737 × 180; 168462 × 60; 170457 × 100; 171413 × 4.5 |
| `chicken-potato-soup` | 171477 × 100; 170438 × 200; 170472 × 150; 169074 × 100; 171413 × 4.5 |
| `snack-peanut-banana-toast` | 172689 × 25; 172470 × 16; 173944 × 60 |
| `snack-pear-peanut` | 167776 × 178; 172470 × 24 |
| `snack-white-bean-dip` | 175203 × 90; 171413 × 4.5; 168409 × 100; 170393 × 80 |
| `snack-hummus-pepper-roll` | 174081 × 30; 174289 × 40; 170108 × 80 |
| `snack-blueberry-chia-soy` | 171711 × 100; 170554 × 12; 175215 × 200 |
| `snack-egg-tomato-toast` | 173424 × 50; 170457 × 100; 172689 × 25 |
| `snack-yogurt-peanut-apple` | 170894 × 100; 172470 × 16; 171688 × 100 |
| `snack-savory-cottage` | 172182 × 150; 168409 × 100; 170457 × 75; 171413 × 4.5 |

## Preparation, exclusions and storage

Poultry directions specify a food thermometer and 165°F / 74°C, fish directions 145°F / 63°C, and reheated cooked ingredients 165°F / 74°C, following the [federal minimum-temperature guidance](https://www.foodsafety.gov/food-safety-charts/safe-minimum-internal-temperatures). Hard-boiled egg directions require firm whites and yolks, consistent with [FDA egg-safety guidance](https://www.fda.gov/food/buy-store-serve-safe-food/what-you-need-know-about-egg-safety). Package instructions govern tofu, tempeh, frozen edamame and vegetables, and tortillas that require cooking.

Cold recipes use promptly chilled cooked staples and 40°F / 4°C or lower storage. The app’s shared meal-storage guidance still applies: refrigerate perishables within 2 hours, or 1 hour above 90°F / 32°C; refrigerated leftovers generally last 3–4 days, and later portions should be frozen. A seven-day menu is not a seven-day refrigerated batch. These limits follow [USDA leftover guidance](https://ask.fsis.usda.gov/article/How-do-I-handle-leftovers-safely) and the [federal cold-storage chart](https://www.foodsafety.gov/food-safety-charts/cold-food-storage-charts).

Vegan bread/tortilla and egg-free pasta guidance lives in preparation steps, so the advice itself does not become an ingredient-exclusion false positive. Hummus, sauces, bread, tortillas, pasta, and mixed vegetables still need package checks. Generic FDC descriptions do not enumerate every brand ingredient or manufacturing cross-contact. The existing [FDA major-allergen guidance](https://www.fda.gov/food/buy-store-serve-safe-food/food-allergies-what-you-need-know) remains relevant; dietary tags and software exclusion matching do not establish individual medical suitability.

## Verification and remaining review

Local data checks cover 32 unique new IDs, original-mapping preservation, 56 total mapped entries, 229 reference pairs, the unchanged 49-food set, one-to-one visible gram matching, valid dietary/slot/practical metadata, unique ingredient combinations, and complete energy/protein/carbohydrate/fat reference calculations for every new entry. The pinned builder completed for all 56 entries. Independent Decimal recomputation checked all 192 new nutrient fields: 191 numeric values are within the correct one-decimal rounding interval, and one missing fiber value remains null. The generated expansion exactly matches its JSON source. The integrated same-commit meal matrix remains a publication gate.

The release record is the same-commit Verify-and-deploy run and its post-deployment evidence; this document does not certify a live release. The expansion increases recipe variety without establishing a personalized energy prescription, therapeutic meal plan, or full micronutrient adequacy. No independent dietitian approval, allergy-safety certification, or kitchen/taste testing is claimed. Those reviews and user feedback remain separate acceptance work.
