#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Выгрузка истории публичного телеграм-канала через t.me/s/<u>?before=<id>.

Схема (T16): messages.csv — msg_id;datetime;text; datetime — полное
%Y-%m-%d %H:%M:%S из <time datetime> (логика tools/tg_reparse.py: первые 19
символов, T -> пробел); пустой datetime допускается. Resume: существующий
messages.csv читается (колонка datetime или date), dedup по msg_id (первая
встреча побеждает), порядок строк сохраняется; date-only/пустые datetime
поднимаются из сохранённых p*.html; выкачка продолжается назад от минимального
msg_id файла до границы --since или исчерпания; лимит --pages (дефолт 5000).
Новые HTML-страницы нумеруются от max(существующих)+1, старые не перезаписываются.
Идемпотентность: повторный прогон на полном канале — «новых 0», файл байт-в-байт.

Запуск:
    python -I tools/tg_pull.py operativno31 data/tg/operativno31 [--since 2023-01-01] [--pages 5000]
    python -I tools/tg_pull.py --file channels.txt data/tg
"""
import csv, html, io, os, re, ssl, sys, time, urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
SINCE = "2023-01-01"
PAGES = 5000


def fetch(url):
    """GET-страница t.me/s."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25, context=CTX) as r:
        return r.read().decode("utf-8", "replace")


def clean(s):
    """Текст сообщения из HTML-фрагмента."""
    s = re.sub(r'<br\s*/?>', '\n', s)
    s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(s).strip()


def parse(html_text):
    """Сообщения страницы: (msg_id, datetime, text); блок — до следующего data-post."""
    out = []
    divs = list(re.finditer(
        r'<div class="tgme_widget_message[^"]*"[^>]*data-post="([^"]+)"', html_text))
    for idx, m in enumerate(divs):
        idm = re.search(r'/(\d+)$', m.group(1))
        if not idm:
            continue
        end = divs[idx + 1].start() if idx + 1 < len(divs) else len(html_text)
        block = html_text[m.start():end]
        dm = re.search(r'<time datetime="([^"]+)"', block)
        dt = dm.group(1)[:19].replace("T", " ") if dm else ""
        tm = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', block, re.S)
        out.append((idm.group(1), dt, clean(tm.group(1)) if tm else ""))
    return out


def load_rows(csvp):
    """Строки существующего CSV: [msg_id, datetime, text], dedup — первая встреча."""
    rows = []
    if not os.path.exists(csvp):
        return rows
    with io.open(csvp, encoding="utf-8-sig", newline="") as f:
        rd = csv.reader(f, delimiter=";")
        next(rd, None)
        for r in rd:
            if r:
                rows.append([r[0].strip(), r[1].strip() if len(r) > 1 else "",
                             r[2] if len(r) > 2 else ""])
    seen, dedup = set(), []
    for row in rows:
        if row[0] not in seen:
            seen.add(row[0])
            dedup.append(row)
    return dedup


def html_map(outdir):
    """Карта msg_id -> полный datetime по сохранённым p*.html."""
    dtmap = {}
    if not os.path.isdir(outdir):
        return dtmap
    for fn in os.listdir(outdir):
        if re.match(r'p\d+\.html$', fn):
            with io.open(os.path.join(outdir, fn), encoding="utf-8", errors="replace") as f:
                for mid, dt, text in parse(f.read()):
                    if dt and mid not in dtmap:
                        dtmap[mid] = dt
    return dtmap


def max_page(outdir):
    """Номер последней сохранённой страницы (0 — страниц нет)."""
    mx = 0
    if os.path.isdir(outdir):
        for fn in os.listdir(outdir):
            m = re.match(r'p(\d+)\.html$', fn)
            if m and int(m.group(1)) > mx:
                mx = int(m.group(1))
    return mx


def write_csv(csvp, rows):
    """Атомарная запись messages.csv (tmp + os.replace)."""
    tmp = csvp + ".tmp"
    with io.open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["msg_id", "datetime", "text"])
        w.writerows(rows)
    os.replace(tmp, csvp)


def pull(channel, outdir, since=SINCE, pages=PAGES):
    """Один прогон: восстановление дат, resume назад, merge, запись."""
    os.makedirs(outdir, exist_ok=True)
    csvp = os.path.join(outdir, "messages.csv")
    rows = load_rows(csvp)
    have = set(r[0] for r in rows)
    dtmap = html_map(outdir)
    for row in rows:
        if len(row[1]) == 10 or not row[1]:
            row[1] = dtmap.get(row[0], "")
    ids = [int(r[0]) for r in rows if r[0].isdigit()]
    before = min(ids) if ids else None
    pageno, page, saved, new, stop = max_page(outdir), 0, 0, 0, False
    while not stop and page < pages:
        page += 1
        url = "https://t.me/s/%s" % channel
        if before:
            url += "?before=%s" % before
        try:
            page_html = fetch(url)
        except Exception as e:  # noqa: BLE001
            print("ERR", channel, page, type(e).__name__)
            time.sleep(3)
            continue
        pageno += 1
        with io.open(os.path.join(outdir, "p%04d.html" % pageno), "w", encoding="utf-8") as f:
            f.write(page_html)
        saved += 1
        msgs = parse(page_html)
        if not msgs:
            break
        added, oldest = 0, None
        for mid, dt, text in msgs:
            if dt and (oldest is None or dt[:10] < oldest):
                oldest = dt[:10]
            if mid in have:
                continue
            if not text and not dt:
                continue
            have.add(mid)
            rows.append([mid, dt, text])
            added += 1
        new += added
        if added == 0:
            stop = True
        if oldest and oldest < since:
            print("%s: дошли до %s (стр. %d)" % (channel, oldest, saved))
            stop = True
        if not stop:
            pids = [int(m[0]) for m in msgs if m[0].isdigit()]
            nb = min(pids) if pids else None
            if nb is None or (before is not None and nb >= before):
                stop = True
            else:
                before = nb
        if saved % 20 == 0:
            write_csv(csvp, rows)
        time.sleep(0.4)
    write_csv(csvp, rows)
    print("%s: страниц %d, новых %d, всего %d" % (channel, saved, new, len(rows)))


def main():
    args = sys.argv[1:]
    since, pages = SINCE, PAGES
    if "--since" in args:
        since = args[args.index("--since") + 1]
    if "--pages" in args:
        pages = int(args[args.index("--pages") + 1])
    if "--file" in args:
        p, base = args[args.index("--file") + 1], args[-1]
        for line in io.open(p, encoding="utf-8"):
            u = line.strip()
            if u:
                pull(u, os.path.join(base, u), since, pages)
    elif len(args) >= 2:
        pull(args[0], args[1], since, pages)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
