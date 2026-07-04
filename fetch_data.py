"""One-shot: fetch real drug labels from openFDA and write them as monographs.

Each drug becomes a markdown file in data/openfda/ with the same 5 sections as
the synthetic monographs, so ingest.py needs only one parser. Run once and
check the resulting files in.
"""

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

DRUGS = ["metformin", "lisinopril", "atorvastatin", "omeprazole"]

SECTIONS = {
    "indications_and_usage": "Indications",
    "dosage_and_administration": "Dosage",
    "contraindications": "Contraindications",
    "drug_interactions": "Interactions",
    "adverse_reactions": "Adverse Effects",
}

MAX_SECTION_CHARS = 2000  # labels are huge; keep chunks embedding-friendly

OUT_DIR = Path(__file__).parent / "data" / "openfda"


def fetch_label(drug):
    query = urllib.parse.quote(f'openfda.generic_name:"{drug}"')
    url = f"https://api.fda.gov/drug/label.json?search={query}&limit=1"
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.loads(resp.read())["results"][0]


def clean(text):
    # Labels repeat the section title in the body; strip that and squeeze
    # whitespace.
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^[0-9.]*\s*[A-Z][A-Z &/]+[A-Z]\s", "", text)
    if len(text) > MAX_SECTION_CHARS:
        text = text[:MAX_SECTION_CHARS].rsplit(" ", 1)[0] + " […truncated]"
    return text


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for drug in DRUGS:
        label = fetch_label(drug)
        parts = [f"# {drug.capitalize()}\n"]
        parts.append(
            "<!-- Derived from the openFDA drug label API. "
            "Educational use only. -->\n"
        )
        missing = []
        for field, section in SECTIONS.items():
            value = label.get(field)
            if not value:
                missing.append(section)
                continue
            parts.append(f"## {section}\n\n{clean(value[0])}\n")
        if missing:
            print(f"  {drug}: missing sections {missing}")
        path = OUT_DIR / f"{drug}.md"
        path.write_text("\n".join(parts))
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
