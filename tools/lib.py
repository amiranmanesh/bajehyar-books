"""Shared helpers for building the books. Only encoding and whitespace are normalised; wording is never edited."""
import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / ".raw"
BOOKS = ROOT / "books"

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
ZWNJ = "‌"


def fa(n):
    return str(n).translate(FA_DIGITS)


def norm(s):
    """Arabic yeh/kaf to Persian, soft hyphen (used by the sources as half-space) to ZWNJ, tidy whitespace."""
    s = s.replace("ي", "ی").replace("ى", "ی").replace("ك", "ک")
    s = s.replace("­", ZWNJ).replace("\xa0", " ").replace("\r", "")
    s = re.sub("[​‎‏‪-‮⁦-⁩﻿]", "", s)
    s = re.sub("[-]", "", s)  # private-use bullets left over from Word
    s = re.sub(r"[ \t\f\v]+", " ", s)
    s = re.sub(ZWNJ + "{2,}", ZWNJ, s)
    s = re.sub(ZWNJ + "(?= |\n|$)|(?<= )" + ZWNJ + "|(?<=\n)" + ZWNJ + "|^" + ZWNJ, "", s)
    s = re.sub("(?<=[(«])" + ZWNJ, "", s)
    s = re.sub(r" +", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    return s.strip()


def html_to_text(fragment):
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", fragment)
    s = re.sub(r"(?s)<!--.*?-->", "", s)
    s = re.sub(r"[\r\n]+", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|h\d|li|tr|table)\s*>", "\n", s)
    s = re.sub(r"(?i)</t[dh]\s*>", " | ", s)
    s = re.sub(r"<[^>]*>", "", s)
    return html.unescape(s)


def majlis_lines(name):
    """Raw lines of the law body of a Majlis page (site header, footer and buttons excluded)."""
    s = (RAW / "majlis" / name).read_text(encoding="utf-8", errors="replace")
    start = s.index('id="law_print"') if 'id="law_print"' in s else None
    if start is None:
        raise ValueError(f"{name}: law body not found")
    body = s[s.index(">", start) + 1:]
    end = body.find("چاپ قانون")
    if end < 0:
        raise ValueError(f"{name}: end of law body not found")
    body = body[: body.rfind("<", 0, end)]
    body = re.sub(r"(?i)<br\s*/?>", "\x01", body)
    text = html_to_text(body).replace("\x01", "\n")
    return text.split("\n")


MARKER = re.compile(
    r"^(ماده\s*[0-9۰-۹]+(\s*مکرر(\s*[0-9۰-۹]+)?)?\s*[-ـ–—]|ماده واحده|تبصره\s*[0-9۰-۹]*\s*(مکرر)?\s*[-ـ–—:]"
    r"|(الف|ب|پ|ت|ث|ج|چ|ح|خ|د|ذ|ر|ز|ه|هـ|و|ی)\s*[-ـ–]|[0-9۰-۹]+\s*[-ـ–]|(باب|فصل|مبحث|کتاب)\s)"
)


HEADING = re.compile(r"^(کتاب|قسمت|باب|بخش|فصل|مبحث|گفتار|فقره)(?=[\s:(ـ–-]|\u200c|$)")


def paragraphs(lines, wrapped=False):
    """Normalised paragraphs. For sources that hard-wrap lines:
    wrapped=True: a new paragraph is a marker line, or a ZWNJ-prefixed line following a finished sentence.
    wrapped="hard": a new paragraph is a marker line, or any line following a finished sentence."""
    out = []
    for raw in lines:
        flagged = raw.lstrip(" \t\xa0").startswith(ZWNJ)
        line = norm(raw)
        if not line:
            continue
        if wrapped and out:
            finished = out[-1][-1] in ".:؛"
            marker = MARKER.match(line) and (finished or not HEADING.match(line) or HEADING.match(out[-1]))
            new = marker or (finished and (flagged or wrapped == "hard"))
            if not new:
                out[-1] = out[-1] + " " + line
                continue
        out.append(line)
    return out


def section(number, text, heading=""):
    return {"heading": heading, "number": number, "text": text}


def write_book(meta, sections):
    BOOKS.mkdir(exist_ok=True)
    book = {"schema": 1, "id": meta["id"]}
    for key in ("title", "source", "asOf", "status", "note"):
        book[key] = meta[key]
    book["sections"] = sections
    path = BOOKS / f"{meta['id']}.json"
    path.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{meta['id']}: {len(sections)} sections, {path.stat().st_size} bytes")
