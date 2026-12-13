"""Books taken from the Tax Administration's consolidated database (regulation.tax.gov.ir, JSON in .raw/regtax/)."""
import html
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from lib import RAW, fa, norm, section, write_book  # noqa: E402

ARTICLE = re.compile(r"^ماده\s*([0-9۰-۹]+)(\s*مکرر)?$")
PREFIX = re.compile(r"^ماده\s*[‌(]*([0-9۰-۹]+)\)?[‌ ]*(مکرر)?[‌ ]*[-ـ–—:]+\s*")
FETCHED = "۱۴۰۵/۹/۲۱"


def plain(fragment):
    s = fragment or ""
    s = re.sub(r"(?is)<table\b.*?</table>", lambda m: "\n" + re.sub(r"[\r\n]+", " ", m.group(0)) + "\n", s)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li)\s*>", "\n", s)
    s = re.sub(r"(?i)</t[dh]\s*>", " | ", s)
    s = html.unescape(re.sub(r"<[^>]*>", "", s))
    text = norm(s)
    text = "\n".join(line.rstrip(" |") for line in text.split("\n") if line.strip(" |"))
    return "" if text == "-" else text


def load(prefix):
    path = next((RAW / "regtax").glob(prefix + "*.nodes.json"))
    nodes = json.loads(path.read_text(encoding="utf-8"))
    ids = {n["tk"] for n in nodes}
    children, root = {}, None
    for n in nodes:
        if n["pcode"] in ids:
            children.setdefault(n["pcode"], []).append(n)
        else:
            assert root is None
            root = n
    for group in children.values():
        group.sort(key=lambda n: float(n["ord"]))
    return root, children


def gather(node, children):
    """Text of a node followed by all its notes and clauses, in order."""
    out = []
    for child in children.get(node["tk"], []):
        own = plain(child["s80512493"]) or norm(child["ti"])
        out.append(own)
        out += gather(child, children)
    return out


def sections_of(prefix):
    root, children = load(prefix)
    out = []

    def walk(node, heading):
        for child in children.get(node["tk"], []):
            title = norm(child["ti"])
            match = ARTICLE.match(title)
            if match:
                number = int(match.group(1))
                label = f"ماده {fa(number)}" + (" مکرر" if match.group(2) else "")
                own = plain(child["s80512493"])
                found = PREFIX.match(own)
                if found and int(found.group(1)) == number:
                    own = own[found.end():]
                out.append(section(label, "\n".join(p for p in [own, *gather(child, children)] if p), heading))
            elif children.get(child["tk"]):
                walk(child, title)
            elif title != "مؤخره":
                raise SystemExit(f"{prefix}: unexpected node {title!r}")

    walk(root, "")
    return root, out


def build(book_id, prefix, title, status, as_of, note, extra=()):
    root, sections = sections_of(prefix)
    for extra_prefix, label, heading in extra:
        extra_root, _ = load(extra_prefix)
        sections.append(section(label, plain(extra_root["s80512493"]), heading))
    write_book(
        {
            "id": book_id,
            "title": title,
            "source": f"https://regulation.tax.gov.ir/lwvi?lid={root['tk']}&ty=qh",
            "asOf": f"{as_of}. دریافت متن: {FETCHED}",
            "status": status,
            "note": note,
        },
        sections,
    )


build(
    "vat-1400", "02a", "قانون مالیات بر ارزش افزوده", "consolidated",
    "قانون مصوب ۱۴۰۰/۳/۲ با اصلاحات درج‌شده در سامانهٔ سازمان امور مالیاتی؛ تفسیر جزء ۱۳ بند «ب» مادهٔ ۹ در پیوست",
    "قانون (متن تجمیعی سازمان مالیاتی، دریافت ۱۴۰۵/۹/۲۱). توجه: نرخ مادهٔ ۷ در متن ۹٪ است ولی طبق احکام مالیاتی بودجهٔ ۱۴۰۵ "
    "یک واحد درصد به آن افزوده شده (۱۰٪)؛ احکام جداگانهٔ دیگر (مانند معافیت مواد اولیهٔ دارو) در متن ادغام نشده است.",
    extra=[("02c", "پیوست ۱", "قانون تفسیر جزء ۱۳ بند «ب» مادهٔ ۹ (۱۴۰۴)")],
)
build(
    "moadian-1398", "03a", "قانون پایانه‌های فروشگاهی و سامانه مؤدیان", "consolidated",
    "قانون مصوب ۱۳۹۸ با اصلاحات تا قانون مالیات بر سوداگری و سفته‌بازی (۱۴۰۴)",
    "قانون (متن تجمیعی سازمان مالیاتی، دریافت ۱۴۰۵/۹/۲۱)؛ بخشی از تغییرات ۱۴۰۴ (سوداگری و سفته‌بازی) هنوز اجرایی نشده و "
    "منوط به مهلت یا آماده‌شدن زیرساخت است.",
)
build(
    "moadian-tashil-1402", "03c", "قانون تسهیل تکالیف مؤدیان (پایانه‌های فروشگاهی و سامانه مؤدیان)", "consolidated",
    "قانون مصوب ۱۴۰۲/۸/۲۳ با اصلاح مادهٔ ۱ (۱۴۰۲/۱۰/۱۸)",
    "قانون (متن تجمیعی سازمان مالیاتی، دریافت ۱۴۰۵/۹/۲۱)؛ برخی مهلت‌ها و احکام آن موقت است و ممکن است سپری شده باشد.",
)
build(
    "speculation-tax-1404", "04-", "قانون مالیات بر سوداگری و سفته‌بازی", "original",
    "قانون مصوب ۱۴۰۴/۴/۸ مجلس، تأیید شورای نگهبان ۱۴۰۴/۴/۳۱",
    "قانون مصوب ۱۴۰۴ (منبع: سازمان مالیاتی، دریافت ۱۴۰۵/۹/۲۱)؛ اجرای مالیات بر عایدی سرمایه منوط به استقرار بستر اجرایی است "
    "و اعلام رسمی آغاز آن در بررسی ما دیده نشد.",
)
build(
    "budget-requirements-1404", "05f", "قانون الزامات و احکام مورد نیاز قوانین بودجه‌های سنواتی", "original",
    "قانون مصوب ۱۴۰۴/۹/۳۰",
    "قانون (منبع: سازمان مالیاتی، دریافت ۱۴۰۵/۹/۲۱)؛ این قانون چارچوب است و ارقام و نرخ‌های سال ۱۴۰۵ را که در جدول‌های "
    "قانون بودجه آمده ندارد.",
)


# Direct tax code: the portal text is kept word for word. What it does not reflect is named in the section
# heading (never edited into the article), and the same list is written to docs/direct-tax-changes.md.
DECREE = "تصویب‌نامهٔ ۱۵۷۵۷۰/ت۶۴۶۹۷هـ مورخ ۱۴۰۴/۹/۱۲ هیأت وزیران (پیوست ۱)"
FROM_1405 = "هشدار: عدد متن زیر قدیمی است. از ۱۴۰۵/۱/۱ طبق " + DECREE + " "
SPECULATION_NEW = ("هشدار: این ماده را قانون مالیات بر سوداگری و سفته‌بازی (۱۴۰۴) افزوده و اجرای آن منوط به استقرار بستر "
                   "اجرایی است؛ آغاز اجرای آن در بررسی ما دیده نشد.")
SPECULATION = ("توجه: قانون مالیات بر سوداگری و سفته‌بازی (۱۴۰۴) این ماده را تغییر داده و همهٔ تغییرات آن هنوز اجرایی نشده است؛ "
               "متن پیشین در اینجا نیست.")
BUDGET = "توجه: احکام مالیاتی قانون بودجهٔ ۱۴۰۵ دربارهٔ این ماده حکم جداگانه دارد که در متن زیر نیامده است."
SEVENTH_PLAN = "توجه: برای ارقام ریالی این ماده به بند «چ» مادهٔ ۲۷ قانون برنامهٔ هفتم پیشرفت نگاه کنید که در متن نیامده است."

# (article, change, source, warning shown in the heading)
STALE = [
    ("۱۰۳", "نصاب‌های بند «د»: ۸۰۰ و ۲٬۴۰۰ میلیون ریال", DECREE, FROM_1405 + "نصاب‌های بند «د» ۸۰۰ و ۲٬۴۰۰ میلیون ریال است."),
    ("۱۳۰", "نصاب تبصره: ۸۰ میلیون ریال", DECREE, FROM_1405 + "نصاب تبصره ۸۰ میلیون ریال است."),
    ("۱۳۱", "طبقهٔ اول: ۴٬۰۰۰ و طبقهٔ دوم: ۸٬۰۰۰ میلیون ریال", DECREE,
     FROM_1405 + "نصاب طبقهٔ اول ۴٬۰۰۰ و طبقهٔ دوم ۸٬۰۰۰ میلیون ریال است. احکام بودجه دربارهٔ تبصرهٔ این ماده هم در متن نیست."),
    ("۱۳۲", "نصاب بند «س»: ۲۰٬۰۰۰ میلیون ریال؛ احکام بودجهٔ ۱۴۰۵ دربارهٔ بند «ث»", DECREE,
     FROM_1405 + "نصاب بند «س» ۲۰٬۰۰۰ میلیون ریال است. بند «ث» هم در بودجهٔ ۱۴۰۵ حکم جداگانه دارد."),
    ("۱۴۷", "نصاب تبصرهٔ ۳: ۴۰۰ میلیون ریال", DECREE, FROM_1405 + "نصاب تبصرهٔ ۳ ۴۰۰ میلیون ریال است."),
    ("۱۴۸", "نصاب بند ۱۰: ۵ میلیون ریال", DECREE, FROM_1405 + "نصاب بند ۱۰ ۵ میلیون ریال است."),
    ("۲۰۲", "نصاب‌های ممنوع‌الخروجی: ۴۰٬۰۰۰ و ۱۶٬۰۰۰ و ۸۰۰ میلیون ریال", DECREE,
     FROM_1405 + "نصاب‌های ممنوع‌الخروجی به ترتیب ۴۰٬۰۰۰ و ۱۶٬۰۰۰ و ۸۰۰ میلیون ریال است."),
    ("۱۱۰", "«دفاتر قانونی» ← «دفاتر و اسناد و مدارک»؛ «حوزه‌ای که اقامتگاه» ← «اداره امور مالیاتی که محل فعالیت اصلی»",
     "مادهٔ ۵۱ قانون اصلاحی ۱۳۸۰/۱۱/۲۷: https://regulation.tax.gov.ir/lwvi?lid=txs5000089712&ty=qh",
     "هشدار: قانون اصلاحی ۱۳۸۰ (مادهٔ ۵۱) «دفاتر قانونی» را «دفاتر و اسناد و مدارک» و «حوزه‌ای که اقامتگاه» را «اداره امور "
     "مالیاتی که محل فعالیت اصلی» کرده است؛ متن سامانهٔ مالیاتی که در زیر آمده این تغییر را ندارد."),
    ("۸۴", "سقف معافیت حقوق ۱۴۰۵", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵",
     "توجه: رقم معافیت حقوق سال ۱۴۰۵ در قانون بودجهٔ ۱۴۰۵ تعیین شده و در این متن نیست."),
    ("۸۵", "پلکان و نرخ‌های مالیات حقوق ۱۴۰۵", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵",
     "هشدار: پلکان و نرخ‌های مالیات حقوق سال ۱۴۰۵ را قانون بودجهٔ ۱۴۰۵ تعیین کرده و با متن این ماده فرق دارد."),
    ("۵۷", "حداکثر معافیت ۱۴۰۵", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵", BUDGET),
    ("۸۱", "حکم بودجهٔ ۱۴۰۵ دربارهٔ مشوق‌ها و معافیت‌ها", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵", BUDGET),
    ("۱۰۱", "حداکثر معافیت درآمد مشاغل ۱۴۰۵", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵", BUDGET),
    ("۱۳۹", "حکم بودجهٔ ۱۴۰۵ دربارهٔ بند «ل»", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵", BUDGET),
    ("۱۴۳", "حکم بودجهٔ ۱۴۰۵ دربارهٔ مشوق‌ها", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵", BUDGET),
    ("۱۴۳ مکرر", "حکم بودجهٔ ۱۴۰۵ دربارهٔ مشوق‌ها", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵", BUDGET),
    ("۱۴۵", "حکم بودجهٔ ۱۴۰۵ دربارهٔ مشوق‌ها", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵", BUDGET),
    ("۲۸۰", "حکم بودجهٔ ۱۴۰۵ دربارهٔ مشوق‌ها", "احکام مالیاتی قانون بودجهٔ ۱۴۰۵", BUDGET),
    ("۱۰۵", "احکام بودجه دربارهٔ تبصره‌ها؛ تبصره‌های ۸ تا ۱۴ منوط به بستر اجرایی", "بودجهٔ ۱۴۰۵ و قانون سوداگری ۱۴۰۴",
     "توجه: قانون بودجهٔ ۱۴۰۵ دربارهٔ این ماده احکام جداگانه دارد و بخشی از تبصره‌های ۸ تا ۱۴ (سوداگری ۱۴۰۴) هنوز اجرایی نشده است."),
    ("۱۶۹ مکرر", "بند ۲ تبصرهٔ ۹ برای قراردادهای ۱۴۰۳ و ۱۴۰۴ موقوف‌الاجرا؛ مهلت ثبت قراردادهای ۱۴۰۵ تا پایان فروردین ۱۴۰۶",
     "بخشنامهٔ ۲۰۰/۱۴۰۵/۶۹ سازمان امور مالیاتی (پیوست ۲)",
     "توجه: بند ۲ تبصرهٔ ۹ برای قراردادهای ۱۴۰۳ و ۱۴۰۴ موقوف‌الاجراست و مهلت ثبت قراردادهای ۱۴۰۵ تا پایان فروردین ۱۴۰۶ است "
     "(پیوست ۲). برخی تبصره‌های افزوده‌شده در ۱۴۰۴ هم منوط به بستر اجرایی است."),
]
STALE += [(a, "افزودهٔ قانون سوداگری ۱۴۰۴؛ منوط به بستر اجرایی", "قانون مالیات بر سوداگری و سفته‌بازی", SPECULATION_NEW)
          for a in ("۴۶", "۴۷", "۴۸", "۴۹", "۵۰", "۵۱")]
STALE += [(a, "تغییر قانون سوداگری ۱۴۰۴؛ بخشی هنوز اجرایی نشده", "قانون مالیات بر سوداگری و سفته‌بازی", SPECULATION)
          for a in ("۷۶", "۹۳", "۱۱۹", "۱۲۰", "۱۲۴", "۱۲۶")]
STALE += [(a, "ارقام ریالی طبق بند «چ» مادهٔ ۲۷ برنامهٔ هفتم", "قانون برنامهٔ هفتم پیشرفت", SEVENTH_PLAN)
          for a in ("۴۰", "۴۱", "۴۱ مکرر")]


def direct_tax():
    root, sections = sections_of("01a")
    by_number = {s["number"]: s for s in sections}
    for article, _, _, warning in STALE:
        target = by_number[f"ماده {article}"]
        target["heading"] = f"{warning} ({target['heading']})" if target["heading"] else warning
        assert len(target["heading"]) <= 500, article
    for prefix, label, heading in [("01e", "پیوست ۱", "متن " + DECREE.replace(" (پیوست ۱)", "")),
                                   ("01g", "پیوست ۲", "بخشنامهٔ ۲۰۰/۱۴۰۵/۶۹ سازمان امور مالیاتی دربارهٔ مادهٔ ۱۶۹ مکرر")]:
        nodes = json.loads(next((RAW / "regtax").glob(prefix + "*.nodes.json")).read_text(encoding="utf-8"))
        nodes.sort(key=lambda n: float(n.get("ord") or 0))
        text = "\n".join(p for p in (plain(n["s80512493"]) for n in nodes) if p)
        sections.append(section(label, text, heading))
    url = f"https://regulation.tax.gov.ir/lwvi?lid={root['tk']}&ty=qh"
    write_book(
        {
            "id": "direct-tax-1366",
            "title": "قانون مالیات‌های مستقیم",
            "source": url,
            "asOf": "قانون مصوب ۱۳۶۶/۱۲/۳ با اصلاحات درج‌شده در سامانهٔ سازمان امور مالیاتی (تا قانون سوداگری و سفته‌بازی "
                    f"۱۴۰۴). دریافت متن: {FETCHED}",
            "status": "partial",
            "note": "ناقص: متن رسمی سامانهٔ مالیاتی (دریافت ۱۴۰۵/۹/۲۱) است، اما این‌ها در متن مواد اعمال نشده: نصاب‌های "
                    "۱۴۰۵ در مواد ۱۰۳، ۱۳۰، ۱۳۱، ۱۳۲، ۱۴۷، ۱۴۸ و ۲۰۲؛ دو عبارت اصلاحی ۱۳۸۰ در مادهٔ ۱۱۰؛ احکام مالیاتی "
                    "بودجهٔ ۱۴۰۵ (از جمله معافیت و پلکان حقوق) و برنامهٔ هفتم. بخشی از تغییرات سوداگری ۱۴۰۴ هنوز اجرایی نیست. "
                    "هشدار هر ماده را در سرعنوان آن بخوانید؛ خطاهای دیگر ممکن است.",
        },
        sections,
    )
    lines = ["# قانون مالیات‌های مستقیم: آنچه در متن مواد اعمال نشده", "",
             f"منبع متن: {url}", "",
             "متن مواد دست‌نخورده است (تغییرهای زیر چون قانون‌گذار عبارت قدیم و جدید را کامل نقل نکرده یا حکم جداگانه است، "
             "به صورت هشدار در سرعنوان ماده آمده‌اند).", "", "| ماده | تغییر | منبع |", "|---|---|---|"]
    lines += [f"| {a} | {change} | {source} |" for a, change, source, _ in STALE]
    lines += [
        "", "## بررسی انجام‌شده",
        "- مواد ۱۵۸ تا ۲۸۲ با متن PDF غیررسمی پایگاه اختبار واژه‌به‌واژه (پس از یکسان‌سازی خطای استخراج PDF) مقایسه شد: "
        "https://www.ekhtebar.ir/wp-content/uploads/2014/07/قانون-مالیاتهای-مستقیم.pdf . تفاوت محتوایی فقط در مادهٔ ۲۰۲ بود "
        "(نسخهٔ غیررسمی نصاب‌های ۱۳۹۴ را دارد و متن سامانه نصاب‌های ۱۴۰۱ را).",
        "- مواد ۱ تا ۱۵۷ با صفحهٔ همان پایگاه مقایسه شده بود؛ تفاوت‌های واقعی در مواد ۴۰ و ۴۱ (سامانه تازه‌تر) و ۱۱۰ بود.",
        "- این مقایسه جای بازبینی حقوقی انسانی را نمی‌گیرد.",
    ]
    (RAW.parent / "docs" / "direct-tax-changes.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


direct_tax()
