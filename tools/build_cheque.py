"""Consolidate the cheque law from the official 1355 text and the official amending acts (Majlis pages in .raw/).

Every operation is mechanical: a whole article or note is taken from the amending act, or an exact phrase quoted
by the act is replaced or removed. Each phrase must occur exactly once, otherwise the build stops.
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from lib import ROOT, ZWNJ, fa, majlis_lines, paragraphs, section, write_book  # noqa: E402

BASE = paragraphs(majlis_lines("cheque_1355.97463.print.html"), wrapped=True)
A72 = paragraphs(majlis_lines("92322.print.html"), wrapped=True)
A76 = paragraphs(majlis_lines("92871.print.html"), wrapped=True)
A82 = paragraphs(majlis_lines("93967.print.html"), wrapped=True)
A97 = paragraphs(majlis_lines("cheque_amend_1397.1091223.print.html"))

PREFIX = re.compile(r"^ماده\s*[0-9۰-۹]+(\s*مکرر)?\s*[-ـ–]\s*")
changes = []  # (article, act, what)


def body(paras, start, stop):
    """Paragraphs from the one matching `start` up to (not including) the one matching `stop`."""
    i = next(n for n, p in enumerate(paras) if re.match(start, p))
    j = next(n for n in range(i + 1, len(paras)) if re.match(stop, paras[n]))
    out = paras[i:j]
    out[0] = PREFIX.sub("", out[0])
    return out


def log(article, act, what):
    changes.append((article, act, what))


def replace_phrase(paras, old, new):
    """Replace one phrase, ignoring differences in spaces and half-spaces between words."""
    words = [w for w in re.split(rf"[\s{ZWNJ}]+", old) if w]
    pattern = rf"[\s{ZWNJ}]*".join(f"{ZWNJ}?".join(map(re.escape, w)) for w in words)
    hits = [(i, m) for i, p in enumerate(paras) for m in re.finditer(pattern, p)]
    if len(hits) != 1:
        raise SystemExit(f"phrase found {len(hits)} times: {old}")
    i, m = hits[0]
    paras[i] = re.sub(r" +", " ", paras[i][: m.start()] + new + paras[i][m.end():]).replace(" .", ".")


# 1355 act: 22 articles.
arts = {}
current = None
for p in BASE[1:]:
    m = re.match(r"ماده (\d+) -", p)
    if m:
        current = int(m.group(1))
        arts[current] = [PREFIX.sub("", p)]
    elif p.startswith("قانون فوق مشتمل"):
        break
    else:
        arts[current].append(p)
assert list(arts) == list(range(1, 23)), list(arts)

# 1372/08/11
arts = {str(k + 1): v for k, v in arts.items()}
arts["1"] = body(A72, r"ماده 1 - انواع چک", r"ماده 2 - ماده 6")
log("۱ تا ۲۳", "۱۳۷۲", "مادهٔ جدید ۱ (انواع چک) افزوده و شمارهٔ مواد قبلی یک واحد بیشتر شد")
log("۱", "۱۳۷۲", "الحاق (ماده ۱ قانون اصلاحی)")
for new_no, start, stop, what in [
    ("7", r"ماده 7 - هر کس", r"ماده 3 - ماده 7", "جایگزینی متن (ماده ۲ قانون اصلاحی)"),
    ("8", r"ماده 8 - چکهایی", r"ماده 4 - ماده 9", "جایگزینی متن (ماده ۳)"),
    ("10", r"ماده 10 - هر کس", r"ماده 5 - ماده 12", "جایگزینی متن (ماده ۴)"),
    ("13", r"ماده 13 - صدور چک", r"ماده 6 - ماده 13", "جایگزینی متن (ماده ۵)"),
    ("14", r"ماده 14 - صادرکننده", r"ماده 7 - ماده 17", "جایگزینی متن و دو تبصره (ماده ۶)"),
    ("18", r"ماده 18 - در صورتی", r"ماده 8 - ماده 20", "جایگزینی متن؛ تبصرهٔ ۲ حذف شد (ماده ۷)"),
    ("21", r"ماده 21 - بانکها", r"قانون فوق مشتمل", "جایگزینی متن و دو تبصره (ماده ۸)"),
]:
    arts[new_no] = body(A72, start, stop)
    log(fa(new_no), "۱۳۷۲", what)

# 1376/03/10 (Expediency Council)
note76 = [p for p in A76 if p.startswith("تبصره")]
assert len(note76) == 1
arts["2"] += note76
log("۲", "۱۳۷۶/۳/۱۰", "الحاق تبصرهٔ خسارات و هزینه‌ها (مصوبهٔ مجمع؛ متن مصوبه آن را به «ماده ۲ قانون اصلاحی ۱۳۷۵/۲/۱۲» الحاق کرده)")

# 1382/06/02
new_words = next(p for p in A82 if p.startswith("صادرکننده چک باید در تاریخ مندرج"))
replace_phrase(
    arts["3"],
    "صادرکننده چک باید در تاریخ صدور معادل مبلغ چک در بانک محال علیه محل (نقد یا اعتبار قابل استفاده) داشته باشد",
    new_words.rstrip("."),
)
log("۳", "۱۳۸۲", "تغییر عبارت ابتدای ماده: «در تاریخ مندرج در آن … وجه نقد داشته باشد» (ماده ۱)")
arts["3 مکرر"] = body(A82, r"ماده 3 مکرر - ", r"ماده 3 - ماده \(7\)")
log("۳ مکرر", "۱۳۸۲", "الحاق (ماده ۲)")
arts["7"] = body(A82, r"ماده 7 - هرکس", r"ماده 4 - عبارت")
log("۷", "۱۳۸۲", "جایگزینی متن و تبصره (ماده ۳)")
replace_phrase(arts["12"], "از قرار صدی دوازده در سال", "")
arts["12"] = [p.replace("( ", "(") for p in arts["12"]]
note82 = [p for p in A82 if p.startswith("تبصره - میزان خسارت")]
assert len(note82) == 1
arts["12"] += note82
log("۱۲", "۱۳۸۲", "حذف «از قرار صدی دوازده در سال» (قانون اصلاحی: «از قراری…») و الحاق تبصره (ماده ۴)")
arts["13"] = body(A82, r"ماده 13 - در موارد", r"ماده 6 - ماده \(18\)")
log("۱۳", "۱۳۸۲", "جایگزینی متن (ماده ۵)")
arts["18"] = body(A82, r"ماده 18 - مرجع", r"ماده 7 - از متن")
log("۱۸", "۱۳۸۲", "حذف متن و تبصرهٔ قبلی و جایگزینی (ماده ۶)")
i = arts["22"][0].index("مگر آنکه")
j = arts["22"][0].index("تعیین کرده باشد", i) + len("تعیین کرده باشد")
arts["22"][0] = arts["22"][0][:i].rstrip() + arts["22"][0][j:]
log("۲۲", "۱۳۸۲", "حذف عبارت «مگر آنکه متهم … نشانی دیگری تعیین کرده باشد» (ماده ۷)")

# 1397/08/13
note = [p for p in A97 if p.startswith("تبصره ـ قوانین و مقررات مرتبط")]
assert len(note) == 1
arts["1"] += note
log("۱", "۱۳۹۷", "الحاق تبصرهٔ چک الکترونیک (ماده ۱)")
for new_no, start, stop, what, art_in_act in [
    ("4", r"ماده۴ـ هرگاه", r"ماده۳ـ", "جایگزینی متن", "۲"),
    ("5", r"ماده۵ ـ در صورتی", r"ماده۴ـ متن", "جایگزینی متن", "۳"),
    ("5 مکرر", r"ماده۵ مکررـ", r"ماده۵ ـ ماده \(۶\)", "الحاق با پنج تبصره", "۴"),
    ("6", r"ماده۶ ـ بانکها", r"ماده۶ ـ عبارت", "جایگزینی متن و سه تبصره", "۵"),
    ("21 مکرر", r"ماده۲۱ مکررـ", r"ماده۹ـ", "الحاق با دو تبصره", "۸"),
    ("23", r"ماده۲۳ـ دارنده", r"ماده ۱۰ـ", "جایگزینی متن (متن قبلی: نسخ قانون ۱۳۴۴)", "۹"),
    ("24", r"ماده۲۴ـ در صورت", r"ماده۱۱ـ", "الحاق", "۱۰"),
]:
    arts[new_no] = body(A97, start, stop)
    log(fa(new_no), "۱۳۹۷", f"{what} (ماده {art_in_act} قانون اصلاحی)")
start = next(p for p in arts["21"] if p.startswith("مسئولین شعب"))
arts["21"].remove(start)
log("۲۱", "۱۳۹۷", "حذف جملهٔ «مسئولین شعب هر بانکی … محکوم خواهند شد» (ماده ۶)")
note97 = [p for p in A97 if p.startswith("تبصره۱ـ بانک مرکزی مکلف است با تجمیع")]
assert len(note97) == 1
k = next(n for n, p in enumerate(arts["21"]) if p.startswith("تبصره 1 -"))
arts["21"][k] = note97[0]
log("۲۱ تبصرهٔ ۱", "۱۳۹۷", "جایگزینی تبصرهٔ ۱ (ماده ۷)")
log("۴، ۵، ۶، ۲۳", "۱۳۹۷", "لغو متن‌های پیشین این مواد (ماده ۱۱)؛ متن تازه جای آن‌هاست")

WARN = {
    "2": "توجه: «ماده ۳» و «ماده ۴» در این متن شماره‌گذاری پیش از سال ۱۳۷۲ است و اکنون مواد ۴ و ۵ است.",
    "6": "هشدار: این ماده در سال ۱۴۰۰ اصلاح شده و متن زیر آن اصلاح را ندارد (از جمله دربارهٔ مدت اعتبار چک).",
    "11": "توجه: «ماده ۳ و۴» در این متن شماره‌گذاری پیش از سال ۱۳۷۲ است و اکنون مواد ۴ و ۵ است.",
    "14": "هشدار: تبصره‌های این ماده بعداً تغییر کرده‌اند (تبصرهٔ ۳ دربارهٔ چک تضمین‌شده و مسافرتی در این نسخه نیست).",
    "21 مکرر": "هشدار: تبصرهٔ ۱ این ماده در سال ۱۴۰۰ اصلاح شده و متن زیر آن اصلاح را ندارد.",
    "24": "هشدار: اصلاحیهٔ ۱۴۰۰ مادهٔ ۲۴ تازه‌ای (چک تضمین‌شده) افزوده و این ماده را ۲۵ کرده است؛ آن ماده اینجا نیست.",
}


def order(key):
    number, _, rest = key.partition(" ")
    return int(number), bool(rest)


sections = []
for key in sorted(arts, key=order):
    sections.append(section(f"ماده {fa(key)}", "\n".join(arts[key]), WARN.get(key, "")))

write_book(
    {
        "id": "cheque-law",
        "title": "قانون صدور چک",
        "source": "https://rc.majlis.ir/fa/law/show/97463",
        "asOf": "مصوب ۱۳۵۵/۴/۱۶ با اصلاحات ۱۳۷۲، ۱۳۷۶ (تبصرهٔ ماده ۲)، ۱۳۸۲ و ۱۳۹۷؛ اصلاحیهٔ ۱۴۰۰ اعمال نشده است. دریافت متن: ۱۴۰۵/۹/۲۱",
        "status": "partial",
        "note": "ناقص: اصلاحیهٔ ۱۴۰۰ (مواد ۶ و ۲۱ مکرر و مادهٔ تازهٔ چک تضمین‌شده) و تغییرات بعدی تبصره‌های مادهٔ ۱۴ در این متن نیست (دریافت: ۱۴۰۵/۹/۲۱).",
    },
    sections,
)

table = ["# جدول تغییرات اعمال‌شده بر قانون صدور چک", "", "| ماده | قانون اصلاحی | تغییر |", "|---|---|---|"]
table += [f"| {a} | {b} | {c} |" for a, b, c in changes]
table += [
    "",
    "منابع (مرکز پژوهش‌های مجلس): متن ۱۳۵۵: https://rc.majlis.ir/fa/law/show/97463 · ۱۳۷۲: https://rc.majlis.ir/fa/law/show/92322 · "
    "۱۳۷۶: https://rc.majlis.ir/fa/law/show/92871 · ۱۳۸۲: https://rc.majlis.ir/fa/law/show/93967 · ۱۳۹۷: https://rc.majlis.ir/fa/law/show/1091223",
    "",
    "## اعمال‌نشده (متن رسمی دریافت نشد)",
    "- اصلاحیهٔ ۱۴۰۰/۱/۲۹: مادهٔ ۶، تبصرهٔ ۱ مادهٔ ۲۱ مکرر، مادهٔ ۲۴ تازه و تغییر شمارهٔ ماده ۲۴ به ۲۵.",
    "- اصلاح تبصرهٔ ۱ و الحاق تبصرهٔ ۳ مادهٔ ۱۴ (در نسخه‌های غیررسمی با تاریخ ۱۳۷۶).",
    "- استفساریهٔ مجمع دربارهٔ تبصرهٔ الحاقی ۱۳۷۶ (خسارت تأخیر بر مبنای نرخ تورم).",
]
table += [
    "",
    "## مقایسه با نسخهٔ غیررسمی (فقط برای کنترل؛ شناسنامهٔ قانون، به‌روز تا ۱۴۰۰/۱/۲۹)",
    "تفاوت‌های فاصله‌گذاری کنار گذاشته شد. در همهٔ موارد زیر متن رسمی نگه داشته شد:",
    "- اصلاحیهٔ ۱۴۰۰ (مواد ۶، ۲۱ مکرر، ۲۴ و ۲۵) و تبصره‌های مادهٔ ۱۴: در منابع رسمیِ دریافت‌شده نیست (بالا).",
    "- ارجاع‌های «ماده ۳ و ۴» در مواد ۲ و ۱۱: نسخهٔ غیررسمی آن‌ها را ۴ و ۵ نوشته؛ قانون ۱۳۷۲ فقط تغییر شمارهٔ مواد را گفته است.",
    "- مادهٔ ۴: رسمی «ماده (۳)»، غیررسمی «ماده (۲)».",
    "- مادهٔ ۱: رسمی «صادر و دارنده آن» (احتمالاً «می‌کنند» از متن مجلس افتاده) و «عبارت است از».",
    "- مادهٔ ۲: رسمی «به هر علت دیگری»؛ مادهٔ ۳: متن مجلس «را به دهد» (احتمالاً «بدهد»)؛ مادهٔ ۱۱: «در صورتی که دارنده چک را به وسیله…» بدون «بخواهد».",
    "- مادهٔ ۵ مکرر تبصرهٔ ۱: رسمی «محدودیت‌های»، غیررسمی «محرومیت‌های».",
    "- مادهٔ ۸: متن رسمی ۱۳۷۲ عبارت «واقع در خارج کشور … و منتهی به گواهی عدم پرداخت» را دارد که در نسخهٔ غیررسمی نیست. بررسی انسانی لازم است.",
    "- مواد ۱۰، ۱۲، ۱۳، ۱۸، ۱۹، ۲۱، ۲۲، ۲۳: اختلاف چند واژه؛ متن مصوبه‌ها ملاک شد (مثلاً مادهٔ ۱۹ «صاحب حساب»، نه «صاحب امضا»).",
]
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs" / "cheque-law-changes.md").write_text("\n".join(table) + "\n", encoding="utf-8")
