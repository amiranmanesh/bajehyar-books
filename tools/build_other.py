"""Books published as one source text: Majlis Research Center pages, FIU consolidated regulations, constitution."""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import constitution_sources  # noqa: E402
from lib import HEADING, MARKER, RAW, fa, majlis_lines, paragraphs, section, write_book  # noqa: E402

FETCHED = "۱۴۰۵/۹/۲۱"
TO_INT = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
ARTICLE = re.compile(
    r"^(?:ماده|ماد)[\s‌]*\(?([0-9۰-۹]+)\)?[\s‌]*(مکرر(?:\s*[0-9۰-۹]+)?)?[\s‌]*[-ـ–—:]+\s*(.*)$")
CLOSING = re.compile(r"(قانون فوق مشتمل|قانون فوق که مشتمل|لایحه[\s‌]*قانونی فوق مشتمل|علیهذا \(قانون تجارت\)"
                     r"|^محمدرضا عارف|^معاون اول رئیس|^چون به موجب قانون 30 فروردین)")
LIST_ITEM = re.compile(r"^(?:[آ-ی]|اول|دوم|سوم|چهارم|پنجم|ششم)\s*[ـ\-–)]")
LEVELS = ("کتاب", "قسمت", "باب", "بخش", "فصل", "مبحث", "گفتار", "فقره")


def is_subtitle(body):
    """A short unpunctuated last line after an article is the printed title of what follows."""
    if len(body) < 2:
        return False
    line, before = body[-1], body[-2]
    if len(line) >= 80 or line.endswith((".", "؛", ":", "،")) or LIST_ITEM.match(line):
        return False
    if not MARKER.match(line):
        return True
    return bool(re.match(r"[0-9۰-۹]", line)) and before.endswith(".") and not MARKER.match(before)


def articles(paras, absent=(), levels=LEVELS):
    """Split paragraphs into articles numbered 1, 2, 3 … (numbers in `absent` are skipped by the source)."""
    out, stack, current, titles = [], {}, None, None
    last = 0
    for line in paras:
        following = last + 1
        while following in absent:
            following += 1
        match = ARTICLE.match(line)
        number = int(match.group(1).translate(TO_INT)) if match else None
        if match and (number == following or (match.group(2) and number == last)):
            label = f"ماده {fa(number)}" + (f" {match.group(2).strip()}" if match.group(2) else "")
            if current and is_subtitle(current["body"]):
                stack[len(levels)] = current["body"].pop()
            current = {"label": label, "heading": "، ".join(stack[k] for k in sorted(stack))[:500],
                       "body": [match.group(3)] if match.group(3) else []}
            out.append(current)
            last, titles = number, None
            continue
        closing = CLOSING.search(line)
        if closing and current:
            kept = line[: closing.start()].rstrip(" \"«»")
            if kept:
                current["body"].append(kept)
            break
        word = HEADING.match(line)
        if word and len(line) < 200 and not line.endswith((".", "؛")):
            if current and is_subtitle(current["body"]):
                current["body"].pop()  # a subtitle of the chapter being closed
            level = levels.index(word.group(1))
            stack = {k: v for k, v in stack.items() if k < level}
            stack[level] = line
            titles = level
            continue
        if titles is not None and len(line) < 100 and not line.endswith((".", "؛", ":")):
            stack[titles] += " " + line  # the title of a chapter printed on its own line
            continue
        titles = None
        if current:
            current["body"].append(line)
    return [section(a["label"], "\n".join(a["body"]), a["heading"]) for a in out]


def book(book_id, title, source, status, as_of, note, sections, fetched=FETCHED):
    write_book({"id": book_id, "title": title, "source": source, "asOf": f"{as_of}. دریافت متن: {fetched}",
                "status": status, "note": note}, sections)


def majlis(book_id, law_id, page, title, as_of, note, wrapped=False, levels=LEVELS, fetched=FETCHED):
    book(book_id, title, f"https://rc.majlis.ir/fa/law/show/{law_id}", "original", as_of, note,
         articles(paragraphs(majlis_lines(page), wrapped), levels=levels), fetched)


def fiu(book_id, name, page_id, title, as_of, note, absent=()):
    lines = (RAW / "fiu" / name).read_text(encoding="utf-8").split("\n")[1:]  # first line is the site breadcrumb
    book(book_id, title, f"https://www.fiu.gov.ir/portal/home/?{page_id}/", "consolidated", as_of, note,
         articles(paragraphs(lines), absent))


majlis(
    "central-bank-1402", 1791612, "central_bank_1402.1791612.print.html", "قانون بانک مرکزی جمهوری اسلامی ایران",
    "قانون مصوب ۱۴۰۲ (تأیید مجمع تشخیص مصلحت نظام ۱۴۰۲/۸/۱۷)",
    "قانون (مرکز پژوهش‌های مجلس، دریافت ۱۴۰۵/۹/۲۱)؛ اصلاحات یا تفسیرهای بعدی احتمالی بررسی و ادغام نشده است.",
)
majlis(
    "usury-free-banking-1362", 90388, "usury_free_banking_1362.90388.print.html", "قانون عملیات بانکی بدون ربا",
    "قانون مصوب ۱۳۶۲/۶/۸",
    "متن اولیهٔ قانون (دریافت ۱۴۰۵/۹/۲۱)؛ تغییرات بعدی، از جمله اثر قانون بانک مرکزی ۱۴۰۲، در آن اعمال نشده است.",
    wrapped="hard",
)
majlis(
    "securities-market-1384", 97786, "securities_1384.97786.print.html", "قانون بازار اوراق بهادار",
    "قانون مصوب ۱۳۸۴/۹/۱",
    "متن اولیهٔ قانون (دریافت ۱۴۰۵/۹/۲۱)؛ قوانین تکمیلی بعدی و تغییر احتمالی مبالغ جزای نقدی در آن نیست.",
    wrapped="hard",
)
fiu(
    "aml-cft-bylaw", "AML-CFT_bylaw_consolidated.fiu277301.txt", 277301,
    "آیین‌نامه اجرایی مقابله و پیشگیری از جرایم پولشویی و تأمین مالی تروریسم",
    "آیین‌نامهٔ هیئت وزیران، ۱۴۰۴/۸/۱۴ با اصلاحیهٔ ۱۴۰۵/۲/۶",
    "آیین‌نامه (هیئت وزیران؛ متن تنقیحی مرکز اطلاعات مالی، دریافت ۱۴۰۵/۹/۲۱)؛ مواد ۱۱۷ تا ۱۳۴ حذف شده‌اند.",
    absent=range(117, 135),
)
fiu(
    "tfs-bylaw", "TFS_bylaw_consolidated_to_14050812.fiu277319.txt", 277319,
    "آیین‌نامه اجرایی اقدام مالی هدفمند علیه تروریسم و تأمین مالی تروریسم",
    "آیین‌نامهٔ هیئت وزیران، ۱۴۰۴/۹/۱۰ با اصلاحات تا ۱۴۰۵/۸/۱۹",
    "آیین‌نامه (هیئت وزیران؛ متن تنقیحی مرکز اطلاعات مالی، دریافت ۱۴۰۵/۹/۲۱) که جای آیین‌نامهٔ اجرایی قانون مبارزه با "
    "تأمین مالی تروریسم را گرفته است.",
)
majlis(
    "ecommerce-1382", 93997, "ecommerce_1382.93997.print.html", "قانون تجارت الکترونیکی",
    "قانون مصوب ۱۳۸۲/۱۰/۱۷",
    "متن اولیهٔ قانون (دریافت ۱۴۰۵/۹/۲۱)؛ اصلاحات بعدی و تغییر احتمالی مبالغ جزای نقدی در آن اعمال نشده است.",
    wrapped="hard",
    levels=("کتاب", "قسمت", "باب", "مبحث", "فصل", "بخش", "گفتار", "فقره"),
)
majlis(
    "esignature-bylaw-1386", 128870, "128870.print.html", "آیین‌نامه اجرایی ماده ۳۲ قانون تجارت الکترونیکی",
    "آیین‌نامهٔ هیئت وزیران، ۱۳۸۶/۶/۱۱",
    "آیین‌نامه (هیئت وزیران، دریافت ۱۴۰۵/۹/۲۱)؛ نام برخی دستگاه‌ها قدیمی است و اصلاحات یا ابطال‌های احتمالی کامل بررسی نشده.",
    wrapped="hard",
)
majlis(
    "commercial-code-1311", 92349, "commercial.92349.print.html", "قانون تجارت",
    "قانون مصوب ۱۳۱۱/۲/۱۳",
    "متن اولیه (دریافت ۱۴۰۵/۹/۲۱)؛ برای شرکت‌های سهامی، لایحهٔ اصلاحی ۱۳۴۷ جای مواد مربوط را گرفته و اصلاحات دیگر ادغام نشده.",
    wrapped="hard",
)
majlis(
    "commercial-companies-1347", 96314, "commercial_companies_1347.96314.print.html",
    "لایحه قانونی اصلاح قسمتی از قانون تجارت (شرکت‌های سهامی)",
    "لایحهٔ قانونی مصوب ۱۳۴۷/۱۲/۲۴",
    "متن درج‌شده در مرکز پژوهش‌ها (دریافت ۱۴۰۵/۹/۲۱)؛ اصلاحات بعدی بررسی و ادغام نشده و مبالغ ممکن است تغییر کرده باشد.",
    wrapped="hard",
)
majlis(
    "labour-1369", 99612, "labour_1369.99612.print.html", "قانون کار",
    "مصوب مجمع تشخیص مصلحت نظام ۱۳۶۹/۸/۲۹",
    "متن اولیهٔ ۱۳۶۹ (دریافت ۱۴۰۵/۹/۲۱)؛ اصلاحیه‌های بعدی (از جمله تبصره‌های تازهٔ مادهٔ ۷ در ۱۳۹۴) و جرایم نقدی روز در آن نیست.",
    wrapped="hard",
)

majlis(
    "computer-crimes-1388", 135717, "135717.print.html", "قانون جرائم رایانه‌ای",
    "قانون مصوب ۱۳۸۸/۳/۵",
    "متن زمان تصویب (دریافت ۱۴۰۵/۹/۲۲)؛ مبالغ جزای نقدی طبق مادهٔ ۵۳ دوره‌ای تعدیل می‌شود و مبالغ روز و اصلاحات بعدی در آن نیست.",
    fetched="۱۴۰۵/۹/۲۲",
)
majlis(
    "customs-1390", 801835, "801835.print.html", "قانون امور گمرکی",
    "قانون مصوب ۱۳۹۰/۸/۲۲",
    "متن زمان تصویب (دریافت ۱۴۰۵/۹/۲۲)؛ اثر قوانین بعدی (از جمله بودجه‌های سالانه و قانون مبارزه با قاچاق) اعمال نشده و نرخ‌ها و مبالغ ممکن است تغییر کرده باشد.",
    fetched="۱۴۰۵/۹/۲۲",
)
majlis(
    "municipal-income-1401", 1748781, "1748781.print.html",
    "قانون درآمد پایدار و هزینه شهرداری‌ها و دهیاری‌ها",
    "قانون مصوب ۱۴۰۱/۴/۱",
    "متن زمان تصویب (دریافت ۱۴۰۵/۹/۲۲)؛ اصلاحات، تفسیرها یا احکام بودجهٔ بعدی بررسی و ادغام نشده است.",
    fetched="۱۴۰۵/۹/۲۲",
)
majlis(
    "production-finance-1402", 1804509, "1804509.print.html", "قانون تأمین مالی تولید و زیرساخت‌ها",
    "قانون مصوب ۱۴۰۲/۱۲/۲۲",
    "متن زمان تصویب (دریافت ۱۴۰۵/۹/۲۲)؛ اصلاحات یا تفسیرهای بعدی بررسی و ادغام نشده است.",
    fetched="۱۴۰۵/۹/۲۲",
)

arts, headings = constitution_sources.majlis()
assert sorted(arts) == list(range(1, 178))
# The page is hard-wrapped and has site chrome after the last article.
end = next(i for i, x in enumerate(arts[177]) if x.startswith("مرکز پژوهش"))
arts[177] = arts[177][:end]
book(
    "constitution", "قانون اساسی جمهوری اسلامی ایران",
    "https://rc.majlis.ir/fa/content/iran_constitution", "consolidated",
    "قانون اساسی مصوب ۱۳۵۸ با بازنگری ۱۳۶۸",
    "متن پس از بازنگری ۱۳۶۸ از مرکز پژوهش‌های مجلس (دریافت ۱۴۰۵/۹/۲۱)، بدون مقدمه و متن‌های پیشین؛ چند غلط تایپی "
    "منبع دست‌نخورده مانده است.",
    [section(f"اصل {fa(n)}", "\n".join(paragraphs(arts[n], "hard")), headings[n]) for n in sorted(arts)],
)
