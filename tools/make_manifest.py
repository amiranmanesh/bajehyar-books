"""Write manifest.json from books/*.json. Order and category of each book are set here."""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
UPDATED = "1405-09-22"

# (id, category, version) in display order
CATALOG = [
    ("cheque-law", "banking", 1),
    ("vat-1400", "tax", 1),
    ("moadian-1398", "tax", 1),
    ("moadian-tashil-1402", "tax", 1),
    ("speculation-tax-1404", "tax", 1),
    ("budget-requirements-1404", "finance", 1),
]

books = []
for book_id, category, version in CATALOG:
    data = (ROOT / "books" / f"{book_id}.json").read_bytes()
    book = json.loads(data)
    books.append({
        "id": book_id,
        "title": book["title"],
        "category": category,
        "version": version,
        "file": f"books/{book_id}.json",
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "sections": len(book["sections"]),
        "source": book["source"],
        "asOf": book["asOf"],
        "status": book["status"],
        "note": book["note"],
    })

manifest = {"schema": 1, "updated": UPDATED, "books": books}
(ROOT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"manifest: {len(books)} books")
