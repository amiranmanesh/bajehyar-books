"""Parse the two copies of the constitution: the Majlis Research Center page (official) and Wikisource."""
import re

from lib import RAW, ZWNJ, html_to_text, norm

ONES = ["", "اول", "دوم", "سوم", "چهارم", "پنجم", "ششم", "هفتم", "هشتم", "نهم"]
TEENS = ["دهم", "یازدهم", "دوازدهم", "سیزدهم", "چهاردهم", "پانزدهم", "شانزدهم", "هفدهم", "هجدهم", "نوزدهم"]
TENS = {2: ("بیست", "بیستم"), 3: ("سی", "سیم"), 4: ("چهل", "چهلم"), 5: ("پنجاه", "پنجاهم"), 6: ("شصت", "شصتم"),
        7: ("هفتاد", "هفتادم"), 8: ("هشتاد", "هشتادم"), 9: ("نود", "نودم")}


def ordinal(n):
    """Spellings of the ordinal word(s) used for article n."""
    hundred, rest = divmod(n, 100)
    words = []
    if hundred:
        if not rest:
            return ["صدم", "یکصدم"]
        words.append("یکصد")
    if rest < 10:
        words.append("یکم" if rest == 1 and hundred else ONES[rest])
    elif rest < 20:
        words.append(TEENS[rest - 10])
    else:
        ten, one = divmod(rest, 10)
        if not one:
            words.append(TENS[ten][1])
        else:
            words += [TENS[ten][0], {1: "یکم", 3: "سوم"}.get(one, ONES[one])]
    spellings = [words]
    if 30 == rest:
        spellings += [words[:-1] + ["سی ام"]]
    if "هجدهم" in words:
        spellings += [[x.replace("هجدهم", "هیجدهم") for x in words]]
    return [" ".join(x) for x in spellings]


def head_pattern(n):
    gap = rf"[\s{ZWNJ}]*(?:و[\s{ZWNJ}]*)?"
    options = []
    for spelling in ordinal(n):
        options.append(gap.join("".join(re.escape(c) + "\u0651?" for c in part if c != " ") for part in spelling.split(" ")))
    return rf"[\s{ZWNJ}]*(?:{'|'.join(options)})(?![آ-ی])[\s{ZWNJ}]*:?(.*)$"


def split(lines, prefix, chapter, old):
    """Articles 1..177 in order; blocks introduced by `old` (superseded pre-1368 text) are dropped."""
    arts, headings, current, skipping, stack = {}, {}, None, False, {}
    expected = 1
    for line in lines:
        match = chapter.match(line)
        if match:
            level = 1 if line.lstrip("= ").startswith("مبحث") else 0
            stack = {k: v for k, v in stack.items() if k < level}
            stack[level] = match.group(1).strip()
            skipping, current = False, None
            continue
        match = re.match(prefix + head_pattern(expected), line) if expected <= 177 else None
        if match:
            current, expected, skipping = expected, expected + 1, False
            headings[current] = "، ".join(stack[k] for k in sorted(stack))
            body = match.group(1).strip(" =")
            arts[current] = [body] if body else []
            continue
        if old.match(line):
            skipping = True
        if current and not skipping:
            arts[current].append(line)
    return arts, headings


def majlis():
    page = (RAW / "majlis" / "constitution.page.html").read_text(encoding="utf-8", errors="replace")
    lines = [norm(x) for x in html_to_text(page).split("\n")]
    lines = [x for x in lines if x]
    start = next(i for i, x in enumerate(lines) if re.match(r"فصل اول", x))
    end = next(i for i in range(start, len(lines)) if lines[i].startswith("فصلنامه"))
    return split(lines[start:end], "اصل",
                 re.compile(r"^((?:فصل|مبحث) .+)$"), re.compile(r"^.{0,4}اصل سابق"))


def wikisource():
    text = (RAW / "wikisource" / "constitution_1368.wikitext").read_text(encoding="utf-8")
    text = text.split("== منابع ==")[0]
    lines = []
    for line in text.split("\n"):
        line = norm(re.sub(r"\{\{[^}]*\}\}|'''|\[\[|\]\]", "", line))
        if line:
            lines.append(line)
    return split(lines, r"^=+ ?اصل",
                 re.compile(r"^=+ ?((?:فصل|مبحث).+?) ?=+$"), re.compile(r"^[*#: ]*اصل سابق"))
