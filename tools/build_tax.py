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
