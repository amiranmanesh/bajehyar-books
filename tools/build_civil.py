"""Consolidate the civil code.

Words come only from the Majlis Research Center: its page of the code (which mixes old and new wording) and the
amending acts. A second, non-official consolidated copy (Shahr-e Danesh institute) is used to decide which of the
official wordings is the current one, to restore the spaces the Majlis page lost, and to flag differences.
"""
import collections
import difflib
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from lib import RAW, ROOT, ZWNJ, fa, html_to_text, majlis_lines, norm, paragraphs, section, write_book  # noqa: E402

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹ˏ", "0123456789/")
FETCHED = "۱۴۰۵/۹/۲۲"
SECOND_URL = "https://sdil.ac.ir/civil-code/"
MAIN_URL = "https://rc.majlis.ir/fa/law/show/97937"

# amending acts in the order they were passed: (Majlis id, date)
ACTS = [
    (94791, "۱۳۳۷/۱۱/۱۱"), (96410, "۱۳۴۸/۸/۲۹"), (96439, "۱۳۴۸/۱۱/۲۷"), (90625, "۱۳۶۱/۱۰/۸"), (91969, "۱۳۷۰/۸/۱۴"),
    (92919, "۱۳۷۶/۴/۲۹"), (93003, "۱۳۷۶/۸/۱۱"), (93814, "۱۳۸۱/۴/۲۹"), (93845, "۱۳۸۱/۸/۱۹"), (93983, "۱۳۸۲/۹/۸"),
    (135895, "۱۳۸۷/۱۱/۶"), (789888, "۱۳۸۹/۵/۲۶"),
]

ANNOTATION = re.compile(
    r"\(\s*(?:اصلاحی|الحاقی|مصوب|منسوخه?|حذف|نسخ)[^()]{0,40}(?:\([^()]{0,20})?\)?\s*|[&*]")
HEADING = re.compile(
    r"(?<!\S)(?:مقدمه|(?:جلد|کتاب|قسمت|باب|فصل|مبحث|فقره|گفتار)\s*(?:اول|دوم|سوم|چهارم|پنجم|ششم|هفتم|هشتم|نهم|دهم|یازدهم))(?!\S)")
MARKER = re.compile(r"(?<!\S)ماد[هةۀ]ٔ?\s*\(?\s*([0-9۰-۹]+)\s*\)?\s*(مکرر)?\s*[-ـ–:]")
LEVELS = ("جلد", "کتاب", "قسمت", "باب", "فصل", "مبحث", "فقره", "گفتار")


def fold(text):
    """Letters and digits only, with spelling variants folded, plus the position of each in the original text."""
    out, where = [], []
    for i, ch in enumerate(text):
        ch = {"آ": "ا", "أ": "ا", "إ": "ا", "ؤ": "و", "ئ": "ی", "ة": "ه", "ۀ": "ه"}.get(ch, ch).translate(DIGITS)
        if ch.isalnum() and ch not in "ـء":
            out.append(ch)
            where.append(i)
    return "".join(out), where


def ratio(a, b):
    return difflib.SequenceMatcher(None, fold(a)[0], fold(b)[0], autojunk=False).ratio()


def clean(text):
    text = re.sub(r"\(\s*(?:این|در) (?:تبصره|ماده|اصلاحات)[^()]{0,90}است\s*\.?\)", " ", text)
    text = ANNOTATION.sub(" ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" -ـ–:")


def respace(official, second):
    """Insert into `official` the word breaks that `second` has between the same two letters. Nothing else changes."""
    a, pa = fold(official)
    b, pb = fold(second)
    breaks = []
    for i, j, size in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(size - 1):
            left, right = pa[i + k], pa[i + k + 1]
            if any(ch in official[left + 1:right] for ch in (" ", "\n", ZWNJ)):
                continue  # already separated
            gap = second[pb[j + k] + 1: pb[j + k + 1]]
            if " " in gap or "\n" in gap:
                breaks.append((right - 1 if official[right - 1] in "(«" else right, " "))
            elif ZWNJ in gap and official[right] != ZWNJ:
                breaks.append((right, ZWNJ))
    for at, what in sorted(breaks, reverse=True):
        official = official[:at] + what + official[at:]
    return official


def trivial(official, second):
    """True when the two differ only in spelling: «به» written as «ب», or the ezafe «ی» after «ه» or «ا»."""
    a, b = fold(official)[0], fold(second)[0]
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        changed = a[i1:i2] or b[j1:j2]
        before = a[i1 - 1] if i1 else ""
        if a[i1:i2] and b[j1:j2]:
            return False
        if not ((changed == "ه" and before == "ب") or (changed == "ی" and before in ("ه", "ا"))):
            return False
    return True


NEGATORS = {"ن", "نی", "نم", "نمی", "نا", "بی", "غیر", "عدم", "لا", "مگر"}


def differing_words(official, second):
    """Word pairs that differ between the two texts (spacing and spelling variants ignored), and whether
    any of them could turn the meaning round."""
    a = [w for w in re.split(r"[^\w‌\u064b-\u0654]+", official) if fold(w)[0]]
    b = [w for w in re.split(r"[^\w‌\u064b-\u0654]+", second) if fold(w)[0]]
    matcher = difflib.SequenceMatcher(None, [fold(w)[0] for w in a], [fold(w)[0] for w in b], autojunk=False)
    pairs, serious = [], False
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        left, right = " ".join(a[i1:i2]), " ".join(b[j1:j2])
        if trivial(left, right):
            continue
        for op, x1, x2, y1, y2 in difflib.SequenceMatcher(None, fold(left)[0], fold(right)[0], autojunk=False).get_opcodes():
            if op != "equal" and {fold(left)[0][x1:x2], fold(right)[0][y1:y2]} & NEGATORS:
                serious = True
        pairs.append((left, right))
    return pairs, serious


def describe(pairs):
    shown = "؛ ".join(f"«{a[:30] or '—'}» / «{b[:30] or '—'}»" for a, b in pairs[:2])
    return f"منبع رسمی / نسخهٔ دوم: {shown}" + (" و موارد دیگر" if len(pairs) > 2 else "")


def words(text):
    return re.findall(r"[ء-ی]+", re.sub("[\u064b-\u0654]", "", text))


def run_together(word, vocabulary):
    """A word the second source never uses that reads as two of its words written without a space."""
    if word in vocabulary or len(word) < 5:
        return False
    for at in range(2, len(word) - 1):
        left, right = word[:at], word[at:]
        if left in vocabulary and right in vocabulary and all(
                len(part) >= 3 or part in ("به", "در", "از", "که", "بر", "تا") for part in (left, right)):
            return True
    return False


# ---- second source -------------------------------------------------------------------------------------------------

# Reviewed by hand: the Majlis page is right in these articles, the second copy has the typo.
KEEP_OFFICIAL = {(1196, False), (1314, False)}
# Reviewed by hand: the second copy is right although the Majlis wording comes from an amending act.
USE_SECOND = {(26, False), (163, False), (1043, False), (1219, False), (1223, False), (1236, False)}
# Sub-headings of the second copy that would otherwise stick to the end of the article before them.
TRAILING_HEADING = re.compile(r"\n(?:اول|دوم|سوم|چهارم|پنجم|ششم|هفتم|هشتم|نهم|دهم|فصل|مبحث|باب)\b[^\n]{0,60}$")
# Reviewed by hand: typos in the second copy.
SECOND_FIXES = {
    (190, False): [("جهه", "جهت")],
    (401, False): [("خیار شرط مدت نشده", "خیار شرط مدت معین نشده")],
    (1166, False): [("اَبَوبن", "اَبَوین")],
}


def second_source():
    page = (RAW / "compare" / "sdil_civil.html").read_text(encoding="utf-8", errors="replace")
    lines = [x for x in (norm(line) for line in html_to_text(page).split("\n")) if x]
    start = next(i for i, x in enumerate(lines) if re.match(r"ماده 1 \(", x))
    out, stack, current = {}, {}, None
    for line in lines[start:]:
        if line.startswith("این قانون که مشتمل"):
            break
        match = re.match(r"^ماد[هةۀ]ٔ?\s*\(?([0-9۰-۹]+)\)?\s*(مکرر)?", line)
        if match:
            key = (int(match.group(1).translate(DIGITS)), bool(match.group(2)))
            current = key if key not in out else None  # the page repeats articles 1248-1281
            if current:
                rest = line[match.end():]
                marks = re.findall(r"\((?:اصلاحی|الحاقی|منسوخه?)[^)]*\)", rest)
                out[current] = {"lines": [re.sub(r"^\s*\((?:اصلاحی|الحاقی|منسوخه?)[^)]*\)", "", rest)],
                                "heading": "، ".join(stack[k] for k in sorted(stack)), "marks": marks}
            continue
        word = HEADING.match(line)
        if word and len(line) < 120 and (not line.endswith(".") or re.match(r"\S+ \S+ ?[–ـ-]", line)):
            name = word.group(0).split()[0]
            level = LEVELS.index(name) if name in LEVELS else 0
            stack = {k: v for k, v in stack.items() if k < level}
            stack[level] = line
            current = None
            continue
        if current:
            out[current]["lines"].append(line)
    for item in out.values():
        item["text"] = TRAILING_HEADING.sub("", "\n".join(t for t in (clean(x) for x in item.pop("lines")) if t))
    for key, fixes in SECOND_FIXES.items():
        for old, new in fixes:
            out[key]["text"] = out[key]["text"].replace(old, new)
    return out


# ---- official sources ----------------------------------------------------------------------------------------------

def main_page():
    text = " ".join(norm(x) for x in majlis_lines("civil.97937.print.html"))
    text = re.sub(r"\s+", " ", text).split("این قانون که مشتمل")[0]
    marks = list(MARKER.finditer(text))
    out = collections.defaultdict(list)
    for m, nxt in zip(marks, [*marks[1:], None]):
        key = (int(m.group(1).translate(DIGITS)), bool(m.group(2)))
        out[key].append(text[m.end(): nxt.start() if nxt else len(text)])
    return out, text


INTRO = re.compile(
    r"^(?:ماده\s*[0-9۰-۹]+\s*[-ـ–]\s*(?=(?:در )?(?:ماده|مواد)[^«]{0,90}(?:اصلاح|حذف|الحاق|تبدیل|اضافه))|ماده واحده)")


def act_versions():
    """Full article texts, added notes and repeals found in the amending acts."""
    versions, notes, repealed = {}, collections.defaultdict(list), {}
    for act, date in ACTS:
        lines = paragraphs(majlis_lines(f"{act}.print.html"), "hard")
        current, note_target = None, None
        for line in lines:
            if re.match(r"(قانون فوق|تاریخ تصویب|رئیس مجلس|رییس مجلس)", line):
                current = note_target = None
                continue
            gone = re.search(r"(?:^|ماده\s*[0-9]+\s*[-ـ–]\s*)ماده\s*\(?([0-9]+)\)?\s*(مکرر)?\s*(?:قانون مدنی)?\s*[-ـ–]?\s*حذف",
                             line.translate(DIGITS))
            if gone and len(line) < 90:
                key = (int(gone.group(1)), bool(gone.group(2)))
                repealed[key] = date
                versions.pop(key, None)
                current = None
                continue
            intro = INTRO.match(line)
            if intro:
                current = note_target = None
                added = re.search(r"تبصره.{0,40}ماده\s*\(?([0-9۰-۹]+)\)?|ماده\s*\(?([0-9۰-۹]+)\)?.{0,60}تبصره", line)
                if added and "الحاق" in line:
                    note_target = (int((added.group(1) or added.group(2)).translate(DIGITS)), False)
                continue
            if note_target and line.startswith("تبصره"):
                notes[note_target].append((line, act, date))
                continue
            if note_target and notes.get(note_target) and notes[note_target][-1][1] == act:
                text, a, d = notes[note_target][-1]
                notes[note_target][-1] = (text + "\n" + line, a, d)
                continue
            start = re.match(r"^ماده\s*\(?([0-9۰-۹]+)\)?\s*(مکرر)?\s*[-ـ–]\s*", line)
            if start:
                current = (int(start.group(1).translate(DIGITS)), bool(start.group(2)))
                note_target = None
                versions[current] = (line[start.end():], act, date)
                repealed.pop(current, None)
                continue
            if current:
                text, a, d = versions[current]
                versions[current] = (text + "\n" + line, a, d)
    return versions, notes, repealed


def candidates(block):
    """A block of the main page may end with the titles of the next chapter: try cutting before each."""
    yield block
    for m in [*HEADING.finditer(block), *re.finditer(r"تبصره", block)]:
        yield block[: m.start()]


def build():
    second = second_source()
    main, whole = main_page()
    versions, notes, repealed = act_versions()
    whole_folded, whole_at = fold(whole)
    keys = sorted({(n, False) for n in range(1, 1336)} | {k for k in second if k[1]})
    sections, report = [], collections.defaultdict(list)
    vocabulary = collections.Counter(w for item in second.values() for w in words(item["text"]))
    for key in keys:
        number, again = key
        label = f"ماده {fa(number)}" + (" مکرر" if again else "")
        ref = second.get(key)
        heading = ref["heading"] if ref else ""
        warn = ""
        if ref is None:
            raise SystemExit(f"not in second source: {label}")
        gone = any("منسوخ" in m for m in ref["marks"])
        if key in repealed or (gone and key == (947, False)):
            date = repealed.get(key, "۱۳۸۷/۱۱/۶")
            text = f"[این ماده به موجب قانون اصلاح قانون مدنی مصوب {date} حذف شده است.]"
            report["repealed"].append(label)
        else:
            pool = []
            if key in versions:
                body, act, date = versions[key]
                body = "\n".join(t for t in (clean(x) for x in body.split("\n")) if t)
                pool.append((body, f"قانون {date}", True))
            for block in main.get(key, []):
                pool += [(clean(c), "صفحهٔ اصلی", False) for c in candidates(block) if clean(c)]
            for note, act, date in notes.get(key, []):
                note = "\n".join(t for t in (clean(x) for x in note.split("\n")) if t)
                pool += [(body + "\n" + note, f"{origin} + تبصرهٔ {date}", True) for body, origin, _ in list(pool)]
            scored = [(ratio(body, ref["text"]), preferred, body, origin) for body, origin, preferred in pool]
            best = max(scored, default=None, key=lambda s: (s[0], s[1]))
            if best is None or best[0] < 0.9:
                # the article marker is missing on the main page: cut the matching passage out of the whole page
                target = fold(ref["text"])[0]
                sm = difflib.SequenceMatcher(None, target, whole_folded, autojunk=False)
                m = sm.find_longest_match(0, len(target), 0, len(whole_folded))
                if m.size >= 25:
                    lo = max(0, m.b - m.a)
                    hi = min(len(whole_folded) - 1, lo + len(target) - 1)
                    piece = clean(whole[whole_at[lo]: whole_at[hi] + 1])
                    scored.append((ratio(piece, ref["text"]), False, piece, "صفحهٔ اصلی"))
                    best = max(scored, key=lambda s: (s[0], s[1]))
            if best is None:
                raise SystemExit(f"no official text for {label}")
            score, _, body, origin = best
            # the wording of an amending act wins when it is (practically) as close as anything else
            amended = [s for s in scored if s[1] and s[0] >= score - 0.005]
            if amended:
                score, _, body, origin = max(amended, key=lambda s: s[0])
            exact = fold(body)[0] == fold(ref["text"])[0]
            if exact:
                text = ref["text"]
                report["exact"].append(label)
            elif score < 0.9:
                text = ref["text"]
                report["unofficial"].append((label, score, origin))
                warn = ("هشدار: متن رسمیِ دریافت‌شدهٔ این ماده ناقص یا مخدوش است؛ متن زیر از نسخهٔ غیررسمی "
                        "(پژوهشکدهٔ شهر دانش) آمده و باید با روزنامهٔ رسمی تطبیق شود.")
            else:
                text = respace(body, ref["text"])
                pairs, serious = differing_words(text, ref["text"])
                differs = score < 0.97 or serious or (pairs and not trivial(body, ref["text"]))
                if key in USE_SECOND or (differs and not origin.startswith("قانون") and key not in KEEP_OFFICIAL):
                    text = ref["text"]
                    report["second_preferred"].append((label, score, origin))
                    warn = ("توجه: متن زیر از نسخهٔ غیررسمی (پژوهشکدهٔ شهر دانش) است، چون متن صفحهٔ مرکز "
                            f"پژوهش‌ها در این ماده تفاوت دارد و نشانهٔ غلط تایپی دارد. {describe(pairs)}")
                elif score < 0.97 or serious:
                    report["differs"].append((label, score, origin))
                    warn = (f"هشدار: دو منبع در این ماده فرق دارند و ممکن است معنا عوض شود؛ متن زیر از منبع رسمی است. "
                            f"{describe(pairs)}")
                elif pairs and not trivial(body, ref["text"]):
                    report["minor"].append((label, score, origin))
                    warn = f"توجه: متن زیر از منبع رسمی است. {describe(pairs)}"
                else:
                    report["spelling"].append((label, score, origin))
                stuck = [] if text == ref["text"] else [w for w in words(text) if run_together(w, vocabulary)]
                if stuck:
                    hint = f"توجه: در متن منبع رسمی، «{'» و «'.join(stuck[:3])}» به هم چسبیده به نظر می‌رسد."
                    warn = f"{warn} {hint}" if warn else hint
                    report["glued"].append(label)
            if key in versions and not origin.startswith("قانون"):
                report["act_not_used"].append((label, score, versions[key][2]))
            if gone:
                warn = "هشدار: طبق نسخهٔ دوم این ماده منسوخ است (متن رسمی نسخ دریافت یا پیدا نشد)؛ متن زیر را معتبر نشمارید."
                report["second_says_repealed"].append(label)
        if warn:
            heading = f"{warn} ({heading})" if heading else warn
        sections.append(section(label, text, heading[:500]))
    total = len(sections)
    note = (
        f"ناقص: تلفیق ماشینی متن مرکز پژوهش‌های مجلس و قوانین اصلاحی (دریافت {FETCHED})، نه نسخهٔ رسمی تلفیقی. "
        f"متن {fa(len(report['unofficial']) + len(report['second_preferred']))} ماده از نسخهٔ غیررسمی "
        f"پژوهشکدهٔ شهر دانش آمده و {fa(len(report['differs']) + len(report['minor']))} مادهٔ دیگر هم در دو منبع "
        "تفاوت دارد؛ همه در سرعنوان علامت خورده‌اند. اصلاحات پس از ۱۳۸۹ ممکن است در متن نیامده باشد."
    )
    write_book(
        {
            "id": "civil-code-1307",
            "title": "قانون مدنی",
            "source": MAIN_URL,
            "asOf": f"مصوب ۱۳۰۷ تا ۱۳۱۴ با اصلاحات تا ۱۳۸۹. دریافت متن: {FETCHED}",
            "status": "partial",
            "note": note,
        },
        sections,
    )
    write_report(report, total)
    return report


def write_report(report, total):
    lines = [
        "# قانون مدنی: چگونه ساخته شده و چه چیزهایی محل تردید است", "",
        f"- متن: مرکز پژوهش‌های مجلس ({MAIN_URL}) و قوانین اصلاحی آن.",
        f"- نسخهٔ دوم (غیررسمی؛ برای کنترل، و متن اصلی در موادی که صفحهٔ مجلس ناقص یا غلط‌دار است): {SECOND_URL}",
        "- در موادی که حروف متن رسمی و نسخهٔ دوم یکی است، فاصله‌گذاری و نشانه‌گذاری نسخهٔ دوم به کار رفته است.",
        "", "## قوانین اصلاحی به‌کاررفته", "",
    ]
    lines += [f"- {date}: https://rc.majlis.ir/fa/law/show/{act}" for act, date in ACTS]
    lines += [
        "", f"## شمارش ({fa(total)} ماده)", "",
        f"- حروف یکسان با نسخهٔ دوم: {fa(len(report['exact']))}",
        f"- فقط تفاوت رسم‌الخط (بدون هشدار): {fa(len(report['spelling']))}",
        f"- تفاوت در چند حرف یا واژه (توجه در سرعنوان؛ متن رسمی): {fa(len(report['minor']))}",
        f"- تفاوت بیشتر (هشدار؛ متن رسمی): {fa(len(report['differs']))}",
        f"- متن رسمی ناقص یا مخدوش (متن از نسخهٔ غیررسمی): {fa(len(report['unofficial']))}",
        f"- متن صفحهٔ مجلس متفاوت و دارای نشانهٔ غلط تایپی (متن از نسخهٔ غیررسمی): {fa(len(report['second_preferred']))}",
        f"- حذف‌شده: {'، '.join(report['repealed']) or '—'}",
        f"- منسوخ طبق نسخهٔ دوم بدون متن رسمی نسخ (با هشدار): {'، '.join(report['second_says_repealed']) or '—'}",
        f"- احتمال واژه‌های چسبیده: {'، '.join(report['glued']) or '—'}",
        "", "## مواد دارای هشدار تفاوت", "", "| ماده | شباهت | متن برگرفته از |", "|---|---|---|",
    ]
    lines += [f"| {a} | {s:.2f} | {o} |" for a, s, o in report["differs"]]
    lines += ["", "## مواد متفاوتی که متن نسخهٔ غیررسمی در آن‌ها به کار رفت", "", "| ماده | شباهت متن مجلس |", "|---|---|"]
    lines += [f"| {a} | {s:.3f} |" for a, s, o in report["second_preferred"]]
    lines += ["", "## مواد برگرفته از نسخهٔ غیررسمی (متن مجلس ناقص)", "", "| ماده | شباهت متن رسمی |", "|---|---|"]
    lines += [f"| {a} | {s:.2f} |" for a, s, o in report["unofficial"]]
    lines += ["", "## تفاوت‌های جزئی", "", "| ماده | شباهت | متن برگرفته از |", "|---|---|---|"]
    lines += [f"| {a} | {s:.3f} | {o} |" for a, s, o in report["minor"]]
    (ROOT / "docs" / "civil-code-changes.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    r = build()
    print({k: len(v) for k, v in r.items()})
    print("act not used:", r["act_not_used"])
    print("unofficial:", [a for a, s, o in r["unofficial"]])
    print("repealed:", r["repealed"], "second says repealed:", r["second_says_repealed"])
