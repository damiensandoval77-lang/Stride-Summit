"""Build a source-frozen handoff for human reviewers; never award acceptance.

Reads an explicit Git commit, not the possibly changing working tree. No account
credentials, customer exports, browser profiles, or external images are collected.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/damiensandoval77-lang/Stride-Summit"
SOURCE_FILES = (
    "README.md", "app.js", "training-fuel.js", "pwa.js", "cloud-config.js",
    "index.html", "style.css", "manifest.webmanifest", "assets/exercise-manifest.json",
    "data/recipe-expansion.json", "data/recipe-portions.json",
    "scripts/build_assets.py", "scripts/build_nutrition.py", "scripts/service-worker.template.js",
    "database/secure_snapshots.sql", "database/session_security.sql",
    "supabase/functions/stride-delete-account/handler.ts",
    "supabase/functions/stride-delete-account/index.ts",
    "docs/BETA_TEST.md", "docs/PHYSICAL_PHONE_ACCEPTANCE.md",
    "docs/physical-device-results.csv", "docs/INVITE_BETA.md",
    "docs/COACH_DIETITIAN_REVIEW.md", "docs/PRIVACY_OPERATIONS.md",
    "docs/TRAINING_PROGRAM_AUDIT.md", "docs/TRAINING_FUEL_GUIDANCE.md",
    "docs/MEAL_PLAN_AUDIT.md", "docs/RECIPE_EXPANSION.md",
    "docs/RELEASE_GATES.md", "docs/acceptance.json",
)
OPTIONAL_SOURCE_FILES = (
    "docs/WHOLE_APP_AUDIT_2026-12-14.md",
    "docs/LAUNCH_EXECUTION_PACKET_2026-12-14.md",
    "docs/HOSTED_ACCOUNT_ACCEPTANCE_2026-12-14.md",
)


def git(*args: str, required: bool = True) -> bytes | None:
    result = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=False)
    if result.returncode:
        if required:
            raise ValueError("Cannot read the requested committed review source")
        return None
    return result.stdout


def literal(source: str, name: str):
    marker = "const " + name + "="
    value, end = json.JSONDecoder().raw_decode(source.split(marker, 1)[1])
    if not source.split(marker, 1)[1][end:].startswith(";"):
        raise ValueError("Review extraction needs an updated parser for " + name)
    return value


def csv_bytes(fieldnames: list[str], rows: list[dict]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def review_rows(document: str, commit: str, recipes: list[dict], movements: dict) -> list[dict]:
    rows = []
    recipe_ids = set()
    movement_names = set()
    for line in document.splitlines():
        if not line.startswith("| "):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        match = re.fullmatch(r"([TCNMR]\d{2})(?: \(`([^`]+)`\))?", cells[0])
        if not match:
            continue
        item_id, recipe_id = match.groups()
        family = item_id[0]
        if family == "R":
            recipe_ids.add(recipe_id)
            question = "Review ingredients, edible weights, nutrients, preparation and suitability: " + cells[2]
        elif family == "M":
            movement_names.add(cells[1])
            question = "Review setup, image match, cues, cautions, substitutions and progression. Visual source: " + cells[2]
        else:
            question = cells[2]
        rows.append({
            "item_id": item_id,
            "scope": {"T": "exercise", "M": "exercise", "C": "climbing", "N": "nutrition", "R": "nutrition"}[family],
            "subject": cells[1], "recipe_id": recipe_id or "", "review_question": question,
            "source_reference": "source/docs/COACH_DIETITIAN_REVIEW.md",
            "candidate_commit": commit, "status": "pending", "reviewer_name": "",
            "credential_reference": "", "credential_verified_on": "", "scope_limitations": "",
            "findings": "", "corrective_commit": "", "retest_evidence": "", "signed_disposition_date": "",
        })
    if len({row["item_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate professional-review IDs")
    if recipe_ids != {recipe["id"] for recipe in recipes}:
        raise ValueError("Professional-review rows do not cover the exact recipe inventory")
    if movement_names != set(movements):
        raise ValueError("Professional-review rows do not cover the exact movement inventory")
    if not all(any(row["item_id"].startswith(prefix) for row in rows) for prefix in "TCN"):
        raise ValueError("Missing exercise, climbing or nutrition rule-review rows")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True, help="Full 40-character application commit")
    parser.add_argument("--site-url", required=True, help="HTTPS candidate address; not a claim of deployed identity")
    parser.add_argument("--output", type=Path, required=True, help="New ZIP path; existing files are never replaced")
    parser.add_argument("--evidence-dir", type=Path, help="Optional exact-commit CI directory containing program-matrix.json and meal-matrix.json")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("Use the full lowercase 40-character application commit")
    resolved = git("rev-parse", "--verify", args.commit + "^{commit}").decode().strip()
    if resolved != args.commit:
        parser.error("Application commit could not be established")
    url = urlsplit(args.site_url)
    if url.scheme != "https" or not url.netloc or url.username or url.password or url.query or url.fragment:
        parser.error("Use an HTTPS app address without credentials, query or fragment")
    if args.output.exists():
        parser.error("Output already exists; choose a new path to preserve earlier packets")

    files: dict[str, bytes] = {}
    for path in SOURCE_FILES:
        files["source/" + path] = git("show", args.commit + ":" + path)
    for path in OPTIONAL_SOURCE_FILES:
        value = git("show", args.commit + ":" + path, required=False)
        if value is not None:
            files["source/" + path] = value
    app = files["source/app.js"].decode()
    expansion = json.loads(files["source/data/recipe-expansion.json"])
    meals = literal(app, "recipes") + expansion["recipes"]
    snacks = literal(app, "snackIdeas") + expansion["snacks"]
    recipes = meals + snacks
    movements = literal(app, "exerciseLibrary")
    portions = json.loads(files["source/data/recipe-portions.json"])
    if len({r["id"] for r in recipes}) != len(recipes) or set(portions) != {r["id"] for r in recipes}:
        raise ValueError("Recipe catalog and nutrient source mapping are inconsistent")
    rows = review_rows(files["source/docs/COACH_DIETITIAN_REVIEW.md"].decode(), args.commit, recipes, movements)
    files["forms/professional-dispositions.csv"] = csv_bytes(list(rows[0]), rows)

    physical = csv.DictReader(io.StringIO(files["source/docs/physical-device-results.csv"].decode()))
    physical_rows = [{key: (row[key] if key in ("test_id", "device_family") else "not_run" if key == "status" else "")
                      for key in physical.fieldnames} for row in physical]
    files["forms/physical-device-results.csv"] = csv_bytes(physical.fieldnames, physical_rows)
    beta_fields = ["tester_code", "private_consent_reference", "candidate_commit", "date_with_timezone",
                   "device_model", "os_browser", "installed_mode", "task_id", "expected", "observed",
                   "independent_with_help_or_incomplete", "severity", "evidence_reference", "defect_id",
                   "corrective_commit", "retest_result", "withdrawal_or_cleanup_reference"]
    files["forms/beta-session.csv"] = csv_bytes(beta_fields, [])

    catalog = ["# Recipes and snacks for independent review", "",
               "Candidate commit: `" + args.commit + "`", "",
               "These are source records, not approved complete daily diets. Numeric nutrients are recalculated at build time; "
               "review the source gram mappings and builder, then confirm the matching deployed values. "
               "Do not treat older inline fallback numbers in app.js as an independently verified nutrient panel.", ""]
    for recipe in recipes:
        catalog += ["## " + recipe["name"] + " (`" + recipe["id"] + "`)", "",
                    "Declared dietary category: " + recipe["type"] + ".", "", "Ingredients as presented in source:", ""]
        catalog += ["- " + item for item in recipe["ingredients"]]
        catalog += ["", "Preparation: " + recipe.get("steps", "No recipe-specific steps in this source record; also review the app's shared food-safety instructions."), "",
                    "FDC ID / edible grams: " + "; ".join(str(fid) + " / " + str(grams) for fid, grams in portions[recipe["id"]]) + ".", "",
                    "Disposition: pending independent dietitian review.", ""]
    files["catalogs/RECIPES.md"] = "\n".join(catalog).encode()

    guide = ["# Movement text for independent review", "", "Candidate commit: `" + args.commit + "`", "",
             "Review each visual in the matching deployed app. Pinned source/rights information is in "
             "source/assets/exercise-manifest.json and source/README.md. This handoff does not redistribute the external image dataset.", ""]
    for name, record in movements.items():
        if len(record) != 5:
            raise ValueError("Movement catalog parser needs updating")
        guide += ["## " + name, "", "Muscles: " + record[1], "", "Instruction: " + record[2], "",
                  "Caution: " + record[3], "", "Listed substitutions: " + ", ".join(record[4]), "",
                  "Disposition: pending independent exercise review.", ""]
    files["catalogs/MOVEMENTS.md"] = "\n".join(guide).encode()

    evidence = []
    if args.evidence_dir:
        for name in ("program-matrix.json", "meal-matrix.json"):
            data = (args.evidence_dir / name).read_bytes()
            report = json.loads(data)
            if report.get("source_commit") != args.commit:
                raise ValueError("Evidence belongs to a different commit: " + name)
            if report.get("status") != "passed" or report.get("physical_devices") is not False:
                raise ValueError("Unexpected scope/status in algorithm evidence: " + name)
            files["algorithm-evidence/" + name] = data
            evidence.append(name)

    generated = datetime.now(timezone.utc).isoformat()
    files["START_HERE.md"] = f"""# Stride & Summit independent-review handoff

Application source commit: `{args.commit}`  
Repository snapshot: {REPOSITORY}/tree/{args.commit}  
Candidate address supplied for review: {args.site_url}  
Packet assembled: {generated}

This packet is prepared work. It does not establish professional approval, physical-device acceptance, a completed beta, legal compliance, or the build currently served at the candidate address. Before live testing, compare the running build and that origin's release.json to the exact candidate commit. Treat source/docs/acceptance.json as a historical snapshot at that source revision.

## Assigned scopes

- Exercise reviewer: T01–T06 and all {len(movements)} movement rows. Inspect daily variety, progression, marathon foundation limitations, recovery and mixed-sport scheduling. Review the images in the app.
- Climbing reviewer: C01–C03, actual timed drills, environment distinctions and safety language. Declare any terrain/instruction limits outside your credentials.
- Registered dietitian: all nutrition-rule rows and all {len(meals)} meals plus {len(snacks)} snacks. Check edible weights, food states, adequate fueling, food safety, exclusions and exact-day training guidance.
- Device tester: all {len(physical_rows)} physical cases using source/docs/BETA_TEST.md and PHYSICAL_PHONE_ACCEPTANCE.md. Keep real hardware, browser emulation, installed apps and process/reboot cases distinct.
- Counsel and beta coordinator: source/docs/PRIVACY_OPERATIONS.md and INVITE_BETA.md. Confirm operator, contacts, markets, retention, provider settings and consent before collecting participant data.

## Working files

The catalogs provide recipe and movement text without requiring code execution. The source folder preserves the committed programming and policy drafts. forms/professional-dispositions.csv contains {len(rows)} pending rows; only the actual qualified reviewer supplies a disposition. forms/physical-device-results.csv is a fresh blank execution sheet, not copied acceptance. forms/beta-session.csv is empty; no participants or outcomes have been invented.

Optional algorithm-evidence files: {', '.join(evidence) if evidence else 'none supplied'}. When present, their embedded commit and automated status were checked. These are software outputs and synthetic examples; they are not human content approval or physical-phone evidence. Retrieve their originating CI artifact and verify its archive digest separately when establishing independent provenance.

## Returning findings

Keep credentials, names, consent records and signed findings in an owner-approved private location. Return sanitized finding IDs, severity, affected rows, proposed corrections, corrective commit, retest and a dated written disposition. Do not enter a final approval on another person's behalf. Material changes reopen the affected review rows.

PACKET_MANIFEST.json records the SHA-256 and length of every other packet member. No customer records, test-account credentials, downloaded backups or external exercise photographs are included. The packet is a review handoff, not a runnable offline distribution.
""".encode()
    manifest = {
        "schema_version": 1, "application_commit": args.commit, "candidate_site_url": args.site_url,
        "generated_at_utc": generated, "status": "prepared_for_review",
        "professional_approval": False, "physical_device_acceptance": False, "beta_completed": False,
        "legal_approval": False, "deployed_identity_verified_by_builder": False,
        "counts": {"meals": len(meals), "snacks": len(snacks), "movements": len(movements),
                   "professional_review_rows": len(rows), "physical_execution_rows": len(physical_rows)},
        "files": {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                  for name, data in sorted(files.items())},
    }
    files["PACKET_MANIFEST.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            archive.writestr(name, data)
    print(json.dumps({"path": str(args.output.resolve()), "application_commit": args.commit,
                      "files": len(files), "counts": manifest["counts"],
                      "bytes": args.output.stat().st_size,
                      "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "status": "prepared_for_review"}, sort_keys=True))


if __name__ == "__main__":
    main()
