#!/usr/bin/env python3
"""Check the repository: manifest, sizes, sha256, numbering, leftovers of web pages. Run: python3 -I validate.py"""
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent

# id: (first article, last article, article numbers that are legitimately absent)
EXPECT = {
    "cheque-law": (1, 25, ()),
    "vat-1400": (1, 57, ()),
    "moadian-1398": (1, 29, ()),
    "moadian-tashil-1402": (1, 10, ()),
    "speculation-tax-1404": (1, 28, ()),
    "budget-requirements-1404": (1, 6, ()),
    "central-bank-1402": (1, 67, ()),
    "usury-free-banking-1362": (1, 27, ()),
    "securities-market-1384": (1, 60, ()),
    "aml-cft-bylaw": (1, 164, tuple(range(117, 135))),  # 117-134 deleted by decree of 1404/8/14
    "tfs-bylaw": (1, 30, ()),
    "ecommerce-1382": (1, 81, ()),
    "esignature-bylaw-1386": (1, 20, ()),
    "commercial-code-1311": (1, 600, ()),
    "commercial-companies-1347": (1, 300, ()),
    "labour-1369": (1, 203, ()),
    "constitution": (1, 177, ()),
    "civil-code-1307": (1, 1335, ()),
    "direct-tax-1366": (1, 282, ()),
    "computer-crimes-1388": (1, 56, ()),
    "customs-1390": (1, 165, ()),
    "municipal-income-1401": (1, 17, ()),
    "production-finance-1402": (1, 46, ()),
}

CATEGORIES = {"banking", "finance", "tax", "duties", "fintech", "commerce", "civil", "labor", "constitution",
              "penal", "other"}
STATUSES = {"consolidated", "original", "partial"}
CHROME = ("چاپ قانون", "rc.majlis", "مرکز پژوهش‌ها - ", "طرح ها و لوایح", "طرح‌ها و لوایح", "کپی رایت",
          "&zwnj;", "&nbsp;", "&quot;", "ويرايش", "</", "<br", "<p", "<span", "[[", "]]", "{{", "}}", "'''")
BAD_CHARS = re.compile("[يىك­﻿�-<>\t\r]")
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
NUMBER = re.compile(r"^(ماده|اصل) ([۰-۹]+)( مکرر( [۰-۹]+)?)?$")
APPENDIX = re.compile(r"^پیوست [۰-۹]+$")

errors = []


def check(ok, message):
    if not ok:
        errors.append(message)


def numbering(book_id, sections):
    first, last, absent = EXPECT[book_id]
    seen, order = set(), []
    appendix = False
    for s in sections:
        number = s["number"]
        if APPENDIX.match(number):
            appendix = True
            continue
        match = NUMBER.match(number)
        if not match:
            errors.append(f"{book_id}: unexpected number {number!r}")
            continue
        check(not appendix, f"{book_id}: article after appendix: {number}")
        check(number not in seen, f"{book_id}: duplicate {number}")
        seen.add(number)
        base = int(match.group(2).translate(DIGITS))
        if match.group(3):
            check(order and order[-1] == base, f"{book_id}: {number} is not after its base article")
        else:
            order.append(base)
    wanted = [n for n in range(first, last + 1) if n not in absent]
    missing = sorted(set(wanted) - set(order))
    extra = sorted(set(order) - set(wanted))
    check(order == wanted, f"{book_id}: numbering not continuous (missing {missing}, unexpected {extra})")


def main():
    raw = (ROOT / "manifest.json").read_bytes()
    check(len(raw) <= 512 * 1024, "manifest too large")
    manifest = json.loads(raw)
    check(manifest.get("schema") == 1, "manifest schema")
    ids = [b["id"] for b in manifest["books"]]
    check(len(ids) == len(set(ids)), "duplicate id in manifest")
    files = {f"books/{p.name}" for p in (ROOT / "books").glob("*.json")}
    check(files == {b["file"] for b in manifest["books"]}, "books/ and manifest list different files")

    for entry in manifest["books"]:
        book_id = entry["id"]
        check(bool(re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", book_id)), f"{book_id}: bad id")
        check(entry["file"] == f"books/{book_id}.json", f"{book_id}: bad file path")
        data = (ROOT / entry["file"]).read_bytes()
        check(len(data) == entry["size"], f"{book_id}: size differs")
        check(len(data) <= 8 * 1024 * 1024, f"{book_id}: file too large")
        check(hashlib.sha256(data).hexdigest() == entry["sha256"], f"{book_id}: sha256 differs")
        book = json.loads(data)
        check(book.get("schema") == 1 and book.get("id") == book_id, f"{book_id}: schema or id")
        for key in ("title", "source", "asOf", "status", "note"):
            check(book.get(key) == entry.get(key) and bool(entry.get(key)), f"{book_id}: {key} empty or differs")
        check(entry["category"] in CATEGORIES, f"{book_id}: category")
        check(entry["status"] in STATUSES, f"{book_id}: status")
        check(entry["source"].startswith("https://"), f"{book_id}: source")
        check(len(entry["asOf"]) <= 500, f"{book_id}: asOf too long")
        check(len(entry["note"]) <= 1000, f"{book_id}: note too long")
        check("۱۴۰۵" in entry["note"] or "۱۴۰۵" in entry["asOf"], f"{book_id}: fetch date not stated")
        sections = book["sections"]
        check(len(sections) == entry["sections"], f"{book_id}: section count differs")
        for s in sections:
            where = f"{book_id} {s['number']}"
            check(bool(s["text"].strip()), f"{where}: empty text")
            check(len(s["text"]) <= 100_000, f"{where}: text too long")
            check(len(s["heading"]) <= 500 and len(s["number"]) <= 500, f"{where}: heading or number too long")
            for key in ("heading", "number", "text"):
                bad = BAD_CHARS.search(s[key])
                check(not bad, f"{where}: forbidden character {bad and hex(ord(bad.group()))} in {key}")
                for mark in CHROME:
                    check(mark not in s[key], f"{where}: leftover {mark!r} in {key}")
        if book_id in EXPECT:
            numbering(book_id, sections)
        else:
            errors.append(f"{book_id}: no numbering expectation in validate.py")

    for line in errors:
        print("ERROR", line)
    print(f"{len(manifest['books'])} books checked, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
