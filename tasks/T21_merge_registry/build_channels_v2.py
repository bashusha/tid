#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T21: сборка tdlib/channels.csv v2 (26 исходных дословно + 29 новых).

Порядок новых строк (TASK.md п.2): T03 (3), astrapress, ssluchay, T19a (9),
T19b (14), mchs_volgograd. status/author_role/default_territory/basis — дословно
из исходных реестров (registry_update.csv T03, registry_known.csv T19a,
registry_found.csv T19b); для ssluchay и mchs_volgograd basis — дословно из
TASK.md T21 п.2. Первые 27 строк (заголовок + 26) копируются байтом из v1.
Запуск: python -I build_channels_v2.py (из корня стенда).
"""
import csv
import hashlib
import io
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TDLIB = STEND / "tdlib"
TASK = PROJECT / "tasks" / "T21_merge_registry"

V2_COLS = ["username", "status", "author_role", "default_territory", "basis"]
VOCAB = {"official_gov", "official_mchs", "radar_private", "insurance",
         "independent_media"}

# basis для сеттерских строк — дословно из TASK.md T21 п.2
SETTER_BASIS = {
    "ssluchay": "страховой канал-разбор (атрибуции к Ъ/Ведомости/рынку), "
                "второй страховой после insurancenew",
    "mchs_volgograd": "ГУ МЧС Волгоградской области; unblock постановщиком 27.11 "
                      "(0-байт placeholder T14v1 relocated, pull v2 — 3 439 строк)",
}


def read_registry(path):
    with io.open(path, encoding="utf-8-sig", newline="") as fh:
        return {r["username"]: r for r in csv.DictReader(fh, delimiter=";")}


reg_update = read_registry(PROJECT / "tasks" / "T03_channels" / "registry_update.csv")
reg_known = read_registry(PROJECT / "tasks" / "T19_governor_channels_v2"
                          / "a_download" / "registry_known.csv")
reg_found = read_registry(PROJECT / "tasks" / "T19_governor_channels_v2"
                          / "b_search" / "registry_found.csv")

# сеттерские строки реестра (TASK.md T21 «Сеттерские строки реестра»)
SETTER_ROWS = {
    "ssluchay": {"status": "insurance",
                 "author_role": "страховой канал-разбор (атрибуции к Ъ/Ведомости/рынку)",
                 "default_territory": "РФ (страховой контур)"},
    "mchs_volgograd": {"status": "official_mchs",
                       "author_role": "ГУ МЧС Волгоградской области",
                       "default_territory": "Волгоградская область"},
}

NEW_ORDER = (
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


def pick(src, username):
    if src == "T03":
        return reg_update[username]
    if src == "T19a":
        return reg_known[username]
    if src == "T19b":
        return reg_found[username]
    if src == "T14v1/T16":
        return reg_known[username]          # строка реестра astrapress — в registry_known
    return SETTER_ROWS[username]            # setter


new_rows = []
for src, users in NEW_ORDER:
    for u in users:
        r = pick(src, u)
        if u in SETTER_BASIS:
            basis = SETTER_BASIS[u]
        else:
            basis = r["basis"]
        new_rows.append([u, r["status"], r["author_role"],
                         r["default_territory"], basis])

# --- v1 байтом + новые строки ---
v1_path = TDLIB / "channels.csv"
v1_bytes = v1_path.read_bytes()
assert v1_bytes.endswith(b"\n"), "v1 должен заканчиваться LF"
v1_lines = v1_bytes.decode("utf-8").splitlines(keepends=True)
assert len(v1_lines) == 27, "ожидалось 27 строк в v1 (заголовок + 26), got %d" % len(v1_lines)

out_path = TDLIB / "channels.csv"
buf = io.StringIO(newline="")
buf.write(v1_bytes.decode("utf-8"))          # первые 27 строк — байт-в-байт из v1
w = csv.writer(buf, delimiter=";", lineterminator="\n")
for row in new_rows:
    w.writerow(row)
v2_bytes = buf.getvalue().encode("utf-8")
assert v2_bytes.startswith(v1_bytes), "v1-часть искажена"
out_path.write_bytes(v2_bytes)

# --- проверка ---
with io.open(out_path, encoding="utf-8-sig", newline="") as fh:
    rows = list(csv.DictReader(fh, delimiter=";"))
assert len(rows) == 55, "v2 строк %d != 55" % len(rows)
assert v2_bytes.startswith(v1_bytes), "первые 26 строк не байт-в-байт"
seen = set()
for r in rows:
    assert r["status"] in VOCAB, "статус вне vocab: %s" % r
    assert r["username"] not in seen, "дубль %s" % r["username"]
    seen.add(r["username"])
    assert r["basis"].strip() and r["author_role"].strip() \
        and r["default_territory"].strip(), "пустое поле у " + r["username"]
need = ["ssluchay", "mchs_volgograd", "astrapress", "Aksenov82", "razvozhaev",
        "alertsev", "gusev_36", "Yuri_Slusar", "E_V_Kovalchuk", "PervyshovEA",
        "volgadmin", "govvrn36", "mchs36", "mchs71tula", "radar_plus_bpla"]
for u in need:
    assert u in seen, "нет " + u
for u in ["exilenova_plus", "oko_gora", "deepstateua", "boroshno", "cyberboroshno"]:
    assert u not in seen, "ukr-канал попал в реестр: " + u

md5_v1 = hashlib.md5(v1_bytes).hexdigest()
md5_v2 = hashlib.md5(v2_bytes).hexdigest()
print("channels.csv v2 записан: %d строк (26 исходных байт-в-байт + 29 новых)" % len(rows))
print("MD5 v1: %s" % md5_v1)
print("MD5 v2: %s" % md5_v2)
print("порядок новых: " + ", ".join(r[0] for r in new_rows))
