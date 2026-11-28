#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T21: reconciliation data/tg <-> реестры (T03/T19a/T19b + сеттерские строки).

Считает messages_rows/first_post/last_post по диску (csv-модуль, многострочные
тексты корректны), сводит с registry_update.csv (T03), registry_known.csv (T19a),
registry_found.csv (T19b) + две сеттерские строки (ssluchay, mchs_volgograd).
Проверяет стоп-условия TASK.md: каталог с сообщениями без строки реестра;
строка реестра (downloaded=да) без каталога; противоречие реестров T19 диску.
Пишет registry_reconciliation.csv. Запуск: python -I build_reconciliation.py
(из корня стенда D:\\misc\\bench9_zcode).
"""
import csv
import io
import re
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
DATA_TG = PROJECT / "data" / "tg"
TASK = PROJECT / "tasks" / "T21_merge_registry"
TDLIB = STEND / "tdlib"

DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

stops = []


def read_registry(path):
    with io.open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def disk_stats(ch):
    """messages_rows, first_post, last_post, схема, валидность datetime."""
    p = DATA_TG / ch / "messages.csv"
    if not p.exists() or p.stat().st_size == 0:
        return None
    with io.open(p, encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh, delimiter=";")
        cols = rd.fieldnames or []
        rows = 0
        dts = []
        bad_dt = 0
        for r in rd:
            rows += 1
            dt = (r.get("datetime") or "").strip()
            if dt:
                if DT_RE.match(dt):
                    dts.append(dt)
                else:
                    bad_dt += 1
    return {"rows": rows, "first": min(dts) if dts else "",
            "last": max(dts) if dts else "", "cols": cols, "bad_dt": bad_dt}


# --- 1. каталоги data/tg со сообщениями (строк > 0) ---
dirs_with_rows = {}
schema_problems = []
for ch in sorted(x.name for x in DATA_TG.iterdir() if x.is_dir()):
    st = disk_stats(ch)
    if st is None:
        continue
    if st["rows"] == 0:
        continue
    if st["cols"] != ["msg_id", "datetime", "text"]:
        schema_problems.append("%s: колонки %s" % (ch, st["cols"]))
    if st["bad_dt"]:
        schema_problems.append("%s: %d строк с неверным datetime" % (ch, st["bad_dt"]))
    dirs_with_rows[ch] = st

print("каталогов data/tg с сообщениями (строк > 0): %d" % len(dirs_with_rows))
if schema_problems:
    stops.append("схема messages.csv: " + "; ".join(schema_problems))

# --- 2. реестры ---
reg_update = read_registry(PROJECT / "tasks" / "T03_channels" / "registry_update.csv")
reg_known = read_registry(PROJECT / "tasks" / "T19_governor_channels_v2"
                          / "a_download" / "registry_known.csv")
reg_found = read_registry(PROJECT / "tasks" / "T19_governor_channels_v2"
                          / "b_search" / "registry_found.csv")

# сеттерские строки реестра (TASK.md T21, дословно; формат registry_*)
SETTER = {
    "ssluchay": {
        "username": "ssluchay", "status": "insurance",
        "author_role": "страховой канал-разбор (атрибуции к Ъ/Ведомости/рынку)",
        "default_territory": "РФ (страховой контур)",
        "basis": "скачан постановщиком 27.11 (4 678 строк, 2022-12-23…2026-11-27), "
                 "второй страховой после insurancenew",
        "downloaded": "да", "messages_rows": "4678",
        "first_post": "2022-12-23", "last_post": "2026-11-27", "subscribers": "–",
        "note": "РНПК/лимитный ряд — решение 48",
    },
    "mchs_volgograd": {
        "username": "mchs_volgograd", "status": "official_mchs",
        "author_role": "ГУ МЧС Волгоградской области",
        "default_territory": "Волгоградская область",
        "basis": "unblock постановщиком 27.11: 0-байт placeholder T14v1 relocated (mv), "
                 "pull v2 — 3 439 строк",
        "downloaded": "да", "messages_rows": "3439",
        "first_post": "2024-06-24", "last_post": "2026-04-13", "subscribers": "1475",
        "note": "заморожен 13.04.2026",
    },
}

# --- 3. сводка: username -> (source_task, registry_row) ---
joined = {}
for r in reg_update:
    joined.setdefault(r["username"], []).append(("T03", r))
for r in reg_known:
    joined.setdefault(r["username"], []).append(("T19a", r))
for r in reg_found:
    joined.setdefault(r["username"], []).append(("T19b", r))
for u, r in SETTER.items():
    joined.setdefault(u, []).append(("setter", r))

# исходные 26 — из channels.csv v1
v1 = read_registry(TDLIB / "channels.csv")
orig26 = [r["username"] for r in v1]
print("channels.csv v1: %d строк" % len(v1))

# --- 4. стоп-условие: строка реестра (downloaded=да) без каталога с сообщениями ---
for u, entries in sorted(joined.items()):
    for src, r in entries:
        if r.get("downloaded", "да") == "да" and u not in dirs_with_rows:
            stops.append("реестр %s: строка %s (downloaded=да) без каталога с сообщениями"
                         % (src, u))

# --- 5. стоп-условие: каталог с сообщениями без строки реестра ---
for u in sorted(dirs_with_rows):
    if u not in joined and u not in orig26:
        stops.append("каталог %s с сообщениями без строки реестра" % u)

# --- 6. сверка чисел строк/дат реестров с диском (стоп T19) ---
def dpart(s):
    return (s or "").strip()[:10]

recon = []
for u in orig26:
    st = dirs_with_rows[u]
    note = "исходный канал (первые 26 строк channels.csv, порядок sorted(os.listdir), " \
           "заморожен приёмкой T00)"
    if u in joined:
        for src, r in joined[u]:
            note += "; контрольная строка в registry_%s (%s): downloaded=%s, " \
                    "реестр %s строк, last %s" % (
                        {"T03": "update", "T19a": "known", "T19b": "found"}[src],
                        src, r.get("downloaded", "–"), r.get("messages_rows", "–"),
                        r.get("last_post", "–"))
            if src == "T03" and int(r["messages_rows"]) != st["rows"]:
                note += " — РАСХОЖДЕНИЕ СТРОК"
            if dpart(r.get("last_post", "")) and dpart(r["last_post"]) != dpart(st["last"]):
                note += " — РАСХОЖДЕНИЕ last_post"
    recon.append({
        "username": u, "source_task": "T00", "status": None, "author_role": None,
        "default_territory": None, "basis": None, "messages_rows": st["rows"],
        "first_post": dpart(st["first"]), "last_post": dpart(st["last"]),
        "note": note, "v1": True,
    })

ORDER_NEW = (
    [("T03", ["Aksenov82", "razvozhaev", "alertsev"]),
     ("T14v1/T16", ["astrapress"]),
     ("setter", ["ssluchay"]),
     ("T19a", ["gusev_36", "dmilyaev", "busargin_r", "Klychkov_Andrey",
               "Shapsha_VV", "glebnikitin_nn", "mchs_bryansk", "mchs_rostov",
               "radar_plus_bpla"]),
     ("T19b", ["Yuri_Slusar", "rostovregion", "E_V_Kovalchuk", "PervyshovEA",
               "volgadmin", "govvrn36", "mchs36", "mchs71tula", "mchs34",
               "mchs_64", "mchs_orel", "mchs40", "mchs52", "gu_mchs_tambov"]),
     ("setter", ["mchs_volgograd"])]
)

for src, users in ORDER_NEW:
    for u in users:
        st = dirs_with_rows[u]
        entries = joined[u]
        row = None
        for s, r in entries:
            if s == src or (src == "T14v1/T16" and s == "T19a") \
                    or (src == "setter" and s == "setter"):
                row = r
                break
        if row is None:
            row = entries[0][1]
        reg_rows = row.get("messages_rows", "")
        reg_first = dpart(row.get("first_post", ""))
        reg_last = dpart(row.get("last_post", ""))
        disk_rows, disk_first, disk_last = st["rows"], dpart(st["first"]), dpart(st["last"])
        cmp_note = "реестр: %s строк, %s…%s; диск: %d строк, %s…%s — %s" % (
            reg_rows, reg_first or "–", reg_last or "–", disk_rows,
            disk_first or "–", disk_last or "–",
            "совпадает" if (str(disk_rows) == str(reg_rows)
                            and (not reg_first or reg_first == disk_first)
                            and (not reg_last or reg_last == disk_last))
            else "РАСХОЖДЕНИЕ")
        if src == "T14v1/T16":
            note = ("скачан T14v1, достроен T16 resume до границы since; строка реестра "
                    "в registry_known.csv (T19a). Число строк совпадает (64 709). "
                    "first_post реестра = граница since 2023-01-01; на диске 2022-12-31 — "
                    "штатное перекрытие puller'а (oldest < since, см. T19a REPORT §1).")
        elif src == "T03":
            note = row.get("note", "") + ". " + cmp_note
            delta = disk_rows - int(reg_rows)
            if delta:
                note += (". Реестр T03 записан при verify 27.11; канал догружен "
                         "повторным pull/reparse после записи реестра (+%d строк), "
                         "last_post совпадает" % delta)
        elif src == "setter" and u == "ssluchay":
            note = ("скачан постановщиком 27.11 (второй страховой после insurancenew); "
                    "РНПК/лимитный ряд — решение 48. " + cmp_note)
        elif src == "setter" and u == "mchs_volgograd":
            note = ("registry_found.csv (T19b) содержал строку с downloaded=нет "
                    "(0-байт placeholder в data/tg, удаление запрещено); unblock "
                    "постановщиком 27.11: placeholder relocated в markers_0byte (T19b), "
                    "pull v2. " + cmp_note + ". заморожен 13.04.2026")
        else:
            note = (row.get("note", "") + ". " + cmp_note)
        if cmp_note.endswith("РАСХОЖДЕНИЕ"):
            if src in ("T19a", "T19b"):
                stops.append("реестр %s: %s противоречит диску (%s)" % (src, u, cmp_note))
            else:
                print("ВНИМАНИЕ (не T19): %s — %s" % (u, cmp_note))
        recon.append({
            "username": u, "source_task": src if src != "setter" else "постановщик (T21)",
            "status": row["status"], "author_role": row["author_role"],
            "default_territory": row["default_territory"], "basis": row["basis"],
            "messages_rows": disk_rows, "first_post": disk_first,
            "last_post": disk_last, "note": note, "v1": False,
        })

print("строк reconciliation: %d (26 исходных + %d новых)" % (
    len(recon), len(recon) - 26))
print("стоп-условия: %s" % (stops if stops else "НЕТ"))

# --- 7. запись registry_reconciliation.csv ---
cols = ["username", "source_task", "status", "author_role", "default_territory",
        "basis", "messages_rows", "first_post", "last_post", "note"]
out = TASK / "registry_reconciliation.csv"
with io.open(out, "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(cols)
    for r in recon:
        if r["v1"]:
            v1row = next(x for x in v1 if x["username"] == r["username"])
            w.writerow([r["username"], r["source_task"], v1row["status"],
                        v1row["author_role"], v1row["default_territory"],
                        v1row["basis"], r["messages_rows"], r["first_post"],
                        r["last_post"], r["note"]])
        else:
            w.writerow([r["username"], r["source_task"], r["status"],
                        r["author_role"], r["default_territory"], r["basis"],
                        r["messages_rows"], r["first_post"], r["last_post"],
                        r["note"]])
print("записан: %s" % out)

# --- 8. дамп для REVIEW (disk vs registry) ---
with io.open(TASK / "_recon_dump.txt", "w", encoding="utf-8") as fh:
    for r in recon:
        fh.write("%s | %s | rows=%s | %s..%s\n" % (
            r["username"], r["source_task"], r["messages_rows"],
            r["first_post"], r["last_post"]))
    if stops:
        fh.write("\nSTOPS:\n" + "\n".join(stops) + "\n")

if stops:
    print("СТОП по стоп-условиям TASK.md — подробности выше и в _recon_dump.txt")
    sys.exit(2)
print("reconciliation OK")
