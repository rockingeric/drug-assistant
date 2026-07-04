"""One-shot: chunk the monographs by section and load them into Chroma.

One chunk per `## Section`, carrying {drug, doc_id, section} metadata.
Uses Chroma's default local embedding function — free and offline.
Safe to re-run: the collection is rebuilt from scratch each time.
"""

import re
from pathlib import Path

import chromadb

DATA_DIRS = ["data/synthetic", "data/openfda"]
COLLECTION = "drug_monographs"

ROOT = Path(__file__).parent


def parse_monograph(path):
    """Yield (chunk_id, text, metadata) for each ## section in a monograph."""
    text = path.read_text()
    drug = re.search(r"^# (.+)$", text, re.MULTILINE).group(1).strip()
    pattern = r"^## (.+?)\n(.*?)(?=^## |\Z)"
    for match in re.finditer(pattern, text, re.MULTILINE | re.DOTALL):
        section, body = match.group(1).strip(), match.group(2).strip()
        if not body:
            continue
        chunk_id = f"{path.stem}:{section.lower().replace(' ', '_')}"
        yield (
            chunk_id,
            f"{drug} — {section}\n\n{body}",
            {
                "drug": drug,
                "doc_id": path.stem,
                "section": section,
            },
        )


def main():
    client = chromadb.PersistentClient(path=str(ROOT / "chroma_db"))
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    collection = client.create_collection(COLLECTION)

    ids, documents, metadatas = [], [], []
    for data_dir in DATA_DIRS:
        for path in sorted((ROOT / data_dir).glob("*.md")):
            for chunk_id, text, metadata in parse_monograph(path):
                ids.append(chunk_id)
                documents.append(text)
                metadatas.append(metadata)

    collection.add(ids=ids, documents=documents, metadatas=metadatas)
    drugs = sorted({m["drug"] for m in metadatas})
    print(f"Loaded {len(ids)} chunks from {len(drugs)} drugs:")
    print(f"  {', '.join(drugs)}")


if __name__ == "__main__":
    main()
