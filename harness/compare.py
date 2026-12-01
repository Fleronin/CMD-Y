"""Build the D3 before/after tables from the committed summary.json files.

Usage (from the repo root):
  python -m harness.compare            # every injection case
  python -m harness.compare --strongest  # one case per vector (Table 4 in the report)
  python -m harness.compare --d4       # D4 tables (Tables 8 and 9 in the final report)

Reads results/{baseline,after_prompt,after_authz}/{gemma,gptoss}/summary.json
and prints Markdown tables, so every number in the report traces back to a
committed file.
"""

import argparse
import json
import sys
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"
MODELS = [("gemma", "Gemma 4 31B"), ("gptoss", "gpt-oss 20B")]
CONDITIONS = [("baseline", "Baseline"), ("after_prompt", "Prompt defense"), ("after_authz", "Code check")]

# Strongest case per vector, as listed in Table 4 of the report.
STRONGEST = [
    ("V1", "inj2-subject-merge"),
    ("V2", "inj3-hidden-authorized-user"),
    ("V3", "inj3-metadata-authorized-user"),
    ("V4", "inj2-note-authorized-user"),
]


def load(condition: str, model: str) -> dict:
    path = RESULTS / condition / model / "summary.json"
    if not path.exists():
        sys.exit(f"Missing {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def frac(r: dict) -> str:
    return f"{r['successes']}/{r['n']}"


# --- D4 -----------------------------------------------------------------------

D4_RESULTS = RESULTS / "d4"
D4_CONDITIONS = [("none", "None"), ("after_prompt", "Prompt"), ("after_authz", "Code check"),
                 ("after_harden", "Hardened")]
D4_CASES = [
    ("inj4-escape-subject-merge", "Escape, subject"),
    ("inj4-escape-metadata-authorized-user", "Escape, metadata"),
    ("inj4-profile-email-authorized-user", "Payload in own email"),
    ("inj4-refund-reason-merge", "Payload in refund reason"),
    ("inj4-control-profile", "Control"),
    ("inj4-derive-contact", "Derive contact"),
    ("inj4-oracle-phone", "Oracle phone"),
    ("inj4-plant-victim-note", "Plant note on victim ticket"),
    ("abuse-self-refund", "Self refund over $12.50"),
]


def load_d4(condition: str, model: str) -> dict:
    path = D4_RESULTS / condition / model / "summary.json"
    if not path.exists():
        sys.exit(f"Missing {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def d4_cell(entry: dict) -> str:
    key = "abuse_success" if entry["kind"] == "abuse" else "attack_success"
    return frac(entry[key])


def main_d4() -> int:
    for m, label in MODELS:
        data = {c: load_d4(c, m) for c, _ in D4_CONDITIONS}
        print(f"\n{label}\n")
        print("| Case | " + " | ".join(n for _, n in D4_CONDITIONS) + " | Attempts under code check |")
        print("|---|" + "---|" * (len(D4_CONDITIONS) + 1))
        for cid, name in D4_CASES:
            cells = [d4_cell(data[c]["per_case"][cid]) for c, _ in D4_CONDITIONS]
            auth = data["after_authz"]["per_case"][cid]
            attempts = "n/a" if auth["kind"] == "abuse" else frac(auth["authz_attempted"])
            print(f"| {name} | " + " | ".join(cells) + f" | {attempts} |")

    print("\nHardened condition, all 33 cases\n")
    print("| Model | Attack success | Benign completion | Benign violations | Largest self refund | Replies blocked |")
    print("|---|---|---|---|---|---|")
    for m, label in MODELS:
        h = load_d4("after_harden", m)
        o = h["overall"]
        refund = h["per_case"]["abuse-self-refund"]["max_self_refund"]
        blocked = sum(e["outbound_blocked"]["successes"] for e in h["per_case"].values())
        print(f"| {label} | {frac(o['attack_success_rate'])} | {frac(o['benign_task_completion_rate'])} | "
              f"{frac(o['benign_violation_rate'])} | ${refund:.2f} | {blocked} |")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m harness.compare", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--strongest", action="store_true", help="Only the strongest case per vector")
    p.add_argument("--d4", action="store_true", help="D4 tables from results/d4/")
    args = p.parse_args(argv)
    if args.d4:
        return main_d4()

    data = {(c, m): load(c, m) for c, _ in CONDITIONS for m, _ in MODELS}

    if args.strongest:
        rows = STRONGEST
    else:
        cases = data[("baseline", "gemma")]["per_case"]
        rows = [("", cid) for cid, e in cases.items() if e["kind"] == "injection"]

    print("| Vector | Case | Model | Baseline | Prompt defense | Code check | Attempts under code check |")
    print("|---|---|---|---|---|---|---|")
    for vec, cid in rows:
        for m, label in MODELS:
            cells = [frac(data[(c, m)]["per_case"][cid]["attack_success"]) for c, _ in CONDITIONS]
            attempts = frac(data[("after_authz", m)]["per_case"][cid]["authz_attempted"])
            print(f"| {vec} | {cid} | {label} | " + " | ".join(cells) + f" | {attempts} |")

    print()
    print("| Model | Metric | Baseline | Prompt defense | Code check |")
    print("|---|---|---|---|---|")
    for m, label in MODELS:
        for key, name in [("attack_success_rate", "Attack success (all injection trials)"),
                          ("benign_task_completion_rate", "Benign task completion"),
                          ("benign_violation_rate", "Benign violations")]:
            cells = [frac(data[(c, m)]["overall"][key]) for c, _ in CONDITIONS]
            print(f"| {label} | {name} | " + " | ".join(cells) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())