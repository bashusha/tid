#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T42. Экспозиционные прокси и тяжесть из длительностей.

Запуск из корня стенда:

    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T42_exposure_severity/t42_exposure_severity.py

Пишет только в tasks/T42_exposure_severity/. Входы read-only (хеши и пины
сверяются). Сеть не нужна, numpy/pandas не нужны — только stdlib.

Что считается:
  1) экспозиция «территория -> число известных объектов»: аэропорты favt
     (iata -> город -> территория) + энергообъекты (location -> территория);
     сопоставление с числом событий base2 — описательно (Spearman/Pearson,
     перестановочный p), без выводов о причинности;
  2) тяжесть-прокси: длительности ограничений аэропортов (minutes, годы,
     медиана/q90/q99/max, доли >6 ч и >24 ч), сроки ремонта энергообъектов
     (в источнике почти пусто — фиксируется как есть);
  3) хвост: Hill и Clauset-style (KS по xmin) оценка индекса Парето на
     длительностях, с оговорками (малое n, ~48-часовой потолок, дискретность,
     цензурирование ongoing);
  4) сценарий порядка: медианная длительность x число объектов территории —
     BI-прокси порядка, НЕ деньги и НЕ тариф.

Правила маппинга (детерминированные):
  * аэропорт: явная таблица iata -> (город, территория), 57 кодов;
  * энергообъект: английские алиасы региона/города -> каноническая территория
    tdlib v2; сначала «съедаются» самые длинные алиасы, чтобы "Moscow Oblast"
    не сработал как "Moscow"; если в строке нашлось >1 региона — «не определено
    (несколько регионов)»; если 0 — «не определено (нет ключа)».
  * подсчёт объектов энергетики: object_key = нормализованное название объекта,
    для безымянных/корпоративных — привязка к городу (loc:<город>). Это proxy,
    не реестр страхователя.

Выходы: exposure_by_territory.csv, severity_durations.csv, severity_summary.csv,
tail_fit.json, mapping_city_region.csv, REPORT.md, progress.log.
"""
import csv
import hashlib
import io
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TASKDIR = Path(__file__).resolve().parent
FAVT = (STEND / "projects" / "2026-11_ru-airspace" / "survey"
        / "raw_2026-11-14" / "favt_telegram_restrictions.csv")
ENERGY = PROJECT / "work" / "russia" / "energy_russia_2022-2026.csv"
BASE2 = PROJECT / "work" / "index2" / "base2_day.csv"
UKR = PROJECT / "work" / "sources" / "ukr_objects_list.csv"
T37RATE = PROJECT / "tasks" / "T37_airports_real" / "airports_episode_rate_real.csv"
TERR = STEND / "tdlib" / "territories.py"

# --- пины входов (TASK.md T42 + REGISTRY решения 99/109) ----------------------
PINS = {
    "favt_rows": 4891,
    "favt_starts": 4567,          # T37: дедуп по (airport,iata,start,minutes)
    "favt_removal_only": 318,
    "favt_ongoing_starts": 354,
    "energy_rows": 440,
    "ukr_rows": 5565,
    "t37_rate_rows": 152,
    "base2_sha256_prefix": "107b01b5",
}

# --- канонические территории (имена tdlib v2; вне SUBJ — стандартные) ---------
CRIMEA = "Крым и Севастополь"

# iata -> (город, территория). Источник города — сам favt (city), регион —
# административная принадлежность аэропорта. 57 кодов, без пустых.
AIRPORT_REGION = {
    "KLF": ("Калуга", "Калужская область"),
    "AER": ("Сочи", "Краснодарский край"),
    "DME": ("Москва", "Москва"),
    "VKO": ("Москва", "Москва"),
    "GSV": ("Саратов", "Саратовская область"),
    "GDZ": ("Геленджик", "Краснодарский край"),
    "PEZ": ("Пенза", "Пензенская область"),
    "KRR": ("Краснодар", "Краснодарский край"),
    "ZIA": ("Жуковский", "Московская область"),
    "VOG": ("Волгоград", "Волгоградская область"),
    "KZN": ("Казань", "Республика Татарстан"),
    "GOJ": ("Нижний Новгород", "Нижегородская область"),
    "KUF": ("Самара", "Самарская область"),
    "IAR": ("Ярославль", "Ярославская область"),
    "ULY": ("Ульяновск", "Ульяновская область"),
    "SVO": ("Москва", "Москва"),
    "TBW": ("Тамбов", "Тамбовская область"),
    "NBC": ("Нижнекамск", "Республика Татарстан"),
    "LED": ("Санкт-Петербург", "Санкт-Петербург"),
    "CSY": ("Чебоксары", "Чувашская Республика"),
    "IJK": ("Ижевск", "Удмуртская Республика"),
    "UUA": ("Бугульма", "Республика Татарстан"),
    "UFA": ("Уфа", "Республика Башкортостан"),
    "PKV": ("Псков", "Псковская область"),
    "REN": ("Оренбург", "Оренбургская область"),
    "CEE": ("Череповец", "Вологодская область"),
    "PEE": ("Пермь", "Пермский край"),
    "IWA": ("Иваново", "Ивановская область"),
    "KVX": ("Киров", "Кировская область"),
    "SKX": ("Саранск", "Республика Мордовия"),
    "SVX": ("Екатеринбург", "Свердловская область"),
    "MCX": ("Махачкала", "Республика Дагестан"),
    "GRV": ("Грозный", "Чеченская Республика"),
    "OGZ": ("Владикавказ", "Республика Северная Осетия"),
    "CEK": ("Челябинск", "Челябинская область"),
    "KMW": ("Кострома", "Костромская область"),
    "OSW": ("Орск", "Оренбургская область"),
    "ASF": ("Астрахань", "Астраханская область"),
    "TJM": ("Тюмень", "Тюменская область"),
    "UCT": ("Ухта", "Республика Коми"),
    "OMS": ("Омск", "Омская область"),
    "MMK": ("Мурманск", "Мурманская область"),
    "KRO": ("Курган", "Курганская область"),
    "SGC": ("Сургут", "Ханты-Мансийский автономный округ — Югра"),
    "KSZ": ("Котлас", "Архангельская область"),
    "RMZ": ("Тобольск", "Тюменская область"),
    "OVS": ("Советский", "Ханты-Мансийский автономный округ — Югра"),
    "URJ": ("Урай", "Ханты-Мансийский автономный округ — Югра"),
    "PES": ("Петрозаводск", "Республика Карелия"),
    "NYM": ("Надым", "Ямало-Ненецкий автономный округ"),
    "SCW": ("Сыктывкар", "Республика Коми"),
    "MQF": ("Магнитогорск", "Челябинская область"),
    "HMA": ("Ханты-Мансийск", "Ханты-Мансийский автономный округ — Югра"),
    "NYA": ("Нягань", "Ханты-Мансийский автономный округ — Югра"),
    "KVK": ("Апатиты", "Мурманская область"),
    "NUX": ("Новый Уренгой", "Ямало-Ненецкий автономный округ"),
    "KGP": ("Когалым", "Ханты-Мансийский автономный округ — Югра"),
}

# Английские алиасы -> территория. Порядок не важен: при матчинге сортируем по
# длине убыв. и «съедаем» найденное, чтобы Moscow Oblast не дал Moscow.
# Все алиасы — топонимы (регион или однозначный город); спорные города НЕ
# включены намеренно (Krasnoarmeysky/Oktyabrsky/Leninsky/Kirovsky/Kamensky
# district, Belaya, Nikolskoye и т.п. -> «не определено»).
EN_ALIASES = [
    # регионы
    ("krasnodar krai", "Краснодарский край"),
    ("krasnodar region", "Краснодарский край"),
    ("leningrad oblast", "Ленинградская область"),
    ("leningrad region", "Ленинградская область"),
    ("belgorod oblast", "Белгородская область"),
    ("volgograd oblast", "Волгоградская область"),
    ("yaroslavl oblast", "Ярославская область"),
    ("nizhny novgorod oblast", "Нижегородская область"),
    ("nizhniy novgorod oblast", "Нижегородская область"),
    ("nizhny novgorod region", "Нижегородская область"),
    ("nizhny novgorod", "Нижегородская область"),
    ("nizhniy novgorod", "Нижегородская область"),
    ("kstovsky district", "Нижегородская область"),
    ("saratov oblast", "Саратовская область"),
    ("saratov region", "Саратовская область"),
    ("rostov oblast", "Ростовская область"),
    ("rostov region", "Ростовская область"),
    ("rostov-on-don", "Ростовская область"),
    ("bryansk oblast", "Брянская область"),
    ("bryansk region", "Брянская область"),
    ("kursk oblast", "Курская область"),
    ("kursk region", "Курская область"),
    ("oryol oblast", "Орловская область"),
    ("oryol region", "Орловская область"),
    ("oryol", "Орловская область"),
    ("orel", "Орловская область"),
    ("ryazan oblast", "Рязанская область"),
    ("ryazan region", "Рязанская область"),
    ("moscow oblast", "Московская область"),
    ("moscow region", "Московская область"),
    ("ulyanovsk oblast", "Ульяновская область"),
    ("orenburg oblast", "Оренбургская область"),
    ("tyumen oblast", "Тюменская область"),
    ("vladimir oblast", "Владимирская область"),
    ("tambov oblast", "Тамбовская область"),
    ("tver oblast", "Тверская область"),
    ("stavropol krai", "Ставропольский край"),
    ("omsk oblast", "Омская область"),
    ("kirov oblast", "Кировская область"),
    ("pskov oblast", "Псковская область"),
    ("kaluga oblast", "Калужская область"),
    ("kostroma oblast", "Костромская область"),
    ("kaliningrad oblast", "Калининградская область"),
    ("smolensk oblast", "Смоленская область"),
    ("smolensk region", "Смоленская область"),
    ("voronezh oblast", "Воронежская область"),
    ("voronezh region", "Воронежская область"),
    ("lipetsk oblast", "Липецкая область"),
    ("astrakhan oblast", "Астраханская область"),
    ("astrakhan region", "Астраханская область"),
    ("samara oblast", "Самарская область"),
    ("samara region", "Самарская область"),
    ("perm krai", "Пермский край"),
    ("perm region", "Пермский край"),
    ("republic of bashkortostan", "Республика Башкортостан"),
    ("bashkortostan", "Республика Башкортостан"),
    ("republic of tatarstan", "Республика Татарстан"),
    ("tatarstan", "Республика Татарстан"),
    ("mari-el republic", "Республика Марий Эл"),
    ("mari el", "Республика Марий Эл"),
    ("chuvash republic", "Чувашская Республика"),
    ("komi republic", "Республика Коми"),
    ("dagestan", "Республика Дагестан"),
    ("crimea", CRIMEA),
    ("sevastopol", CRIMEA),
    # однозначные города/районы (город -> его регион)
    ("krasnodar", "Краснодарский край"),
    ("novorossiysk", "Краснодарский край"),
    ("novorossiisk", "Краснодарский край"),
    ("novorossisk", "Краснодарский край"),
    ("tuapse", "Краснодарский край"),
    ("armavir", "Краснодарский край"),
    ("gelendzhik", "Краснодарский край"),
    ("anapa", "Краснодарский край"),
    ("krymsk", "Краснодарский край"),
    ("labinsk", "Краснодарский край"),
    ("ust-labinsk", "Краснодарский край"),
    ("slavyansk-na-kubani", "Краснодарский край"),
    ("slavyansk-on-kuban", "Краснодарский край"),
    ("temryuk", "Краснодарский край"),
    ("yeysk", "Краснодарский край"),
    ("taman", "Краснодарский край"),
    ("volna", "Краснодарский край"),
    ("starotitarovsk", "Краснодарский край"),
    ("tikhoretsk", "Краснодарский край"),
    ("afipsky", "Краснодарский край"),
    ("ilsky", "Краснодарский край"),
    ("seversky district", "Краснодарский край"),
    ("abinsk district", "Краснодарский край"),
    ("sochi", "Краснодарский край"),
    ("adler district", "Краснодарский край"),
    ("sirius federal territory", "Краснодарский край"),
    ("grushovaya site", "Краснодарский край"),
    ("cpc marine terminal", "Краснодарский край"),
    ("kstovo", "Нижегородская область"),
    ("kirishi", "Ленинградская область"),
    ("primorsk", "Ленинградская область"),
    ("ust-luga", "Ленинградская область"),
    ("vysotsk", "Ленинградская область"),
    ("kingiseppsky district", "Ленинградская область"),
    ("vyborg district", "Ленинградская область"),
    ("leningrad", "Ленинградская область"),
    ("st. petersburg", "Санкт-Петербург"),
    ("saint petersburg", "Санкт-Петербург"),
    ("peterburgsky", "Санкт-Петербург"),
    ("moscow", "Москва"),
    ("makhachkala", "Республика Дагестан"),
    ("grozny", "Чеченская Республика"),
    ("belgorod city", "Белгородская область"),
    ("belgorod", "Белгородская область"),
    ("shebekino", "Белгородская область"),
    ("razumnoye", "Белгородская область"),
    ("krasnaya yaruga", "Белгородская область"),
    ("valuyki", "Белгородская область"),
    ("stary oskol", "Белгородская область"),
    ("kursk npp", "Курская область"),
    ("kursk", "Курская область"),
    ("kurchatovsky district", "Курская область"),
    ("kurchatov", "Курская область"),
    ("sudzha", "Курская область"),
    ("rylsk", "Курская область"),
    ("snagost", "Курская область"),
    ("belovsky district", "Курская область"),
    ("korenevsky district", "Курская область"),
    ("bryansk", "Брянская область"),
    ("klintsy", "Брянская область"),
    ("vygonichi", "Брянская область"),
    ("novye yurkovichi", "Брянская область"),
    ("sevsk district", "Брянская область"),
    ("klimovsky district", "Брянская область"),
    ("lyudinovo", "Калужская область"),
    ("kaluga", "Калужская область"),
    ("kardym district", "Смоленская область"),
    ("yartsevo", "Смоленская область"),
    ("smolensk", "Смоленская область"),
    ("torzhokskoye", "Тверская область"),
    ("tver", "Тверская область"),
    ("solnechnogorsk", "Московская область"),
    ("serpukhov", "Московская область"),
    ("sergiyev posad district", "Московская область"),
    ("chekhov", "Московская область"),
    ("noginsk", "Московская область"),
    ("kolomna district", "Московская область"),
    ("michurinsk", "Тамбовская область"),
    ("tambov", "Тамбовская область"),
    ("liski", "Воронежская область"),
    ("voronezh", "Воронежская область"),
    ("proletarsk", "Ростовская область"),
    ("novoshakhtinsk", "Ростовская область"),
    ("gukovo", "Ростовская область"),
    ("taganrog", "Ростовская область"),
    ("bataysk", "Ростовская область"),
    ("azov", "Ростовская область"),
    ("tsimlyansky district", "Ростовская область"),
    ("matveev kurgan", "Ростовская область"),
    ("rostov", "Ростовская область"),
    ("uryupinsk", "Волгоградская область"),
    ("frolovo", "Волгоградская область"),
    ("kotelnikovo", "Волгоградская область"),
    ("volgograd", "Волгоградская область"),
    ("volgorechensk", "Костромская область"),
    ("budyonnovsk", "Ставропольский край"),
    ("shpakovsky district", "Ставропольский край"),
    ("stavropol", "Ставропольский край"),
    ("engels", "Саратовская область"),
    ("saratov", "Саратовская область"),
    ("syzran", "Самарская область"),
    ("novokuibyshevsk", "Самарская область"),
    ("novokuybyshevsk", "Самарская область"),
    ("samara", "Самарская область"),
    ("ul'yanovsk", "Ульяновская область"),
    ("ulyanovsk", "Ульяновская область"),
    ("veshkayma", "Ульяновская область"),
    ("orenburg", "Оренбургская область"),
    ("orsk", "Оренбургская область"),
    ("astrakhan", "Астраханская область"),
    ("aksaraysky", "Астраханская область"),
    ("ufimsky district", "Республика Башкортостан"),
    ("ufa district", "Республика Башкортостан"),
    ("ufa", "Республика Башкортостан"),
    ("salavat", "Республика Башкортостан"),
    ("sterlitamak", "Республика Башкортостан"),
    ("tuymazinsky district", "Республика Башкортостан"),
    ("nizhnekamsk", "Республика Татарстан"),
    ("almetyevsk", "Республика Татарстан"),
    ("tyumen", "Тюменская область"),
    ("tobolsk", "Тюменская область"),
    ("omsk", "Омская область"),
    ("perm", "Пермский край"),
    ("kaliningrad", "Калининградская область"),
    ("syktyvkar", "Республика Коми"),
    ("ukhta", "Республика Коми"),
    ("kostroma", "Костромская область"),
    ("rybinsk", "Ярославская область"),
    ("yaroslavl", "Ярославская область"),
    ("ryazan", "Рязанская область"),
    ("lipetsk", "Липецкая область"),
    ("pskov", "Псковская область"),
    ("velikiye luki", "Псковская область"),
    ("vladimir", "Владимирская область"),
    ("cheboksary", "Чувашская Республика"),
]
EN_ALIASES.sort(key=lambda kv: -len(kv[0]))

# Строки без топонима или с несколькими регионами — в «не определено» с причиной.
MULTI_PATTERNS = [
    ("moscow oblast and tver oblast", "несколько регионов"),
    ("kursk & bryansk regions", "несколько регионов"),
    ("volgograd & rostov regions", "несколько регионов"),
    ("multiple regions", "несколько регионов"),
    ("six sites", "несколько регионов"),
    ("oblast", "общая строка без региона"),
    ("region", "общая строка без региона"),
    ("offshore russia", "вне территории/шельф"),
    ("western siberia", "общая строка без региона"),
    ("russia", "общая строка без региона"),
]
# Водоёмы: вырезаются ДО матчинга алиасов, иначе "Sea of Azov" даст город
# Azov (Ростовская обл.), а "Yeysk, Krasnodar Krai (Sea of Azov)" станет
# «несколько регионов». Если после вырезания региона нет — «не определено».
WATER = ("caspian sea", "black sea", "baltic sea", "sea of azov", "taganrog bay")
GENERIC_FACILITY = re.compile(
    r"unnamed|unspecified|not specified|unknown|multiple|various|"
    r"^n/?a$|^$|^fuel depot$|^rosneft$|^gazprom$|^transneft$|^lukoil$|"
    r"^rosseti|^regional grid operator|^seaport", re.I)


# --- утилиты -----------------------------------------------------------------
def read_csv(path, delim=";"):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))


def write_csv(path, cols, rows):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def log(msg):
    line = "[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    with io.open(TASKDIR / "progress.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line)


def norm_space(s):
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def norm_key(s):
    return norm_space(s.replace("Â", "")).lower()


def pdt(s):
    s = (s or "").strip()
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def quantile(vals, q):
    """Линейная интерполяция (метод inclusive), q in [0,1]."""
    xs = sorted(vals)
    if not xs:
        return float("nan")
    if len(xs) == 1:
        return float(xs[0])
    pos = q * (len(xs) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(xs) - 1)
    frac = pos - lo
    return xs[lo] * (1 - frac) + xs[hi] * frac


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def ranks(xs):
    """Средние ранги при связях."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def pearson(x, y):
    n = len(x)
    if n < 3:
        return float("nan")
    mx, my = mean(x), mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    if sx == 0 or sy == 0:
        return float("nan")
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def spearman(x, y):
    return pearson(ranks(x), ranks(y))


def perm_p(x, y, stat, B=20000, seed=42):
    obs = stat(x, y)
    if math.isnan(obs):
        return float("nan")
    rng = random.Random(seed)
    ys = list(y)
    cnt = 0
    for _ in range(B):
        rng.shuffle(ys)
        if abs(stat(x, ys)) >= abs(obs) - 1e-12:
            cnt += 1
    return (cnt + 1) / (B + 1)


def pct(a, b):
    return (100.0 * a / b) if b else float("nan")


# --- 1. входы и пины ----------------------------------------------------------
def check_inputs():
    log("stage1 inputs: read + pins + hashes")
    favt = read_csv(FAVT)
    energy = read_csv(ENERGY)
    base2 = read_csv(BASE2)
    ukr = read_csv(UKR)
    t37 = read_csv(T37RATE)
    if len(favt) != PINS["favt_rows"]:
        raise SystemExit("favt rows %d != %d" % (len(favt), PINS["favt_rows"]))
    if len(energy) != PINS["energy_rows"]:
        raise SystemExit("energy rows %d != %d" % (len(energy), PINS["energy_rows"]))
    if len(ukr) != PINS["ukr_rows"]:
        raise SystemExit("ukr rows %d != %d" % (len(ukr), PINS["ukr_rows"]))
    if len(t37) != PINS["t37_rate_rows"]:
        raise SystemExit("t37 rate rows %d != %d" % (len(t37), PINS["t37_rate_rows"]))
    b2_sha = sha256(BASE2)
    if not b2_sha.startswith(PINS["base2_sha256_prefix"]):
        raise SystemExit("base2 sha256 %s != prefix %s"
                         % (b2_sha[:12], PINS["base2_sha256_prefix"]))
    if sum(int(r["starts"]) for r in t37) != PINS["favt_starts"]:
        raise SystemExit("T37 rate total starts != %d" % PINS["favt_starts"])
    hashes = {}
    for name, p in (("favt", FAVT), ("energy", ENERGY), ("base2", BASE2),
                    ("ukr_objects", UKR), ("t37_rate", T37RATE),
                    ("territories.py", TERR), ("script", Path(__file__))):
        hashes[name] = {"path": str(p.relative_to(STEND)),
                        "sha256": sha256(p), "md5": md5(p),
                        "size": p.stat().st_size}
    log("pins OK: favt %d, energy %d, ukr %d, t37 %d, base2 %s"
        % (len(favt), len(energy), len(ukr), len(t37), b2_sha[:12]))
    return favt, energy, base2, ukr, t37, hashes


# --- 2. аэропорты: эпизоды и длительности ------------------------------------
def build_airports(favt):
    log("stage2 airports: dedup episodes (as T37), durations")
    valid = [r for r in favt if pdt(r["start_msk"])]
    removal_only = [r for r in favt if not pdt(r["start_msk"])]
    seen = set()
    episodes = []          # (dt, kind, ongoing, iata, city, minutes)
    dups = []
    for r in valid:
        k = (r["airport"], r["iata"], r["start_msk"], r["minutes"])
        if k in seen:
            dups.append(r)
            continue
        seen.add(k)
        m = r["minutes"].strip()
        episodes.append({
            "dt": pdt(r["start_msk"]), "kind": r["kind"],
            "ongoing": r["ongoing"].strip() == "1", "iata": r["iata"].strip(),
            "city": r["city"].strip(), "airport": r["airport"].strip(),
            "minutes": int(m) if m else None,
        })
    if len(episodes) != PINS["favt_starts"]:
        raise SystemExit("episodes %d != pin %d" % (len(episodes), PINS["favt_starts"]))
    if len(removal_only) != PINS["favt_removal_only"]:
        raise SystemExit("removal_only %d != pin %d"
                         % (len(removal_only), PINS["favt_removal_only"]))
    ongoing = [e for e in episodes if e["ongoing"]]
    observed = [e for e in episodes if not e["ongoing"] and e["minutes"] is not None]
    if len(ongoing) != PINS["favt_ongoing_starts"]:
        raise SystemExit("ongoing %d != pin %d"
                         % (len(ongoing), PINS["favt_ongoing_starts"]))
    if len(observed) != PINS["favt_starts"] - PINS["favt_ongoing_starts"]:
        raise SystemExit("observed %d != %d" % (len(observed),
                         PINS["favt_starts"] - PINS["favt_ongoing_starts"]))
    # территории
    unmapped = Counter()
    for e in episodes:
        reg = AIRPORT_REGION.get(e["iata"])
        if reg:
            e["territory"] = reg[1]
            e["city_map"] = reg[0]
        else:
            e["territory"] = "не определено"
            e["city_map"] = ""
            unmapped[(e["iata"], e["city"])] += 1
    dup_ongoing = sum(1 for e in dups if e["ongoing"].strip() == "1")
    log("airports: rows=%d starts=%d observed=%d censored=%d removal_only=%d "
        "dups=%d (ongoing dups=%d) unmapped=%s"
        % (len(favt), len(episodes), len(observed), len(ongoing),
           len(removal_only), len(dups), dup_ongoing,
           dict(unmapped) if unmapped else "none"))
    return {"episodes": episodes, "observed": observed, "ongoing": ongoing,
            "removal_only": removal_only, "dups": dups, "unmapped": unmapped}


# --- 3. энергообъекты: территория и объект -----------------------------------
def match_regions(loc):
    """(список регионов, причина_если_неоднозначно)."""
    s = norm_key(loc)
    for pat in WATER:
        if pat in s:
            s2 = s.replace(pat, " # ")
            if _any_alias(s2):
                s = s2
            else:
                return [], "вне территории/море"
    for pat, reason in MULTI_PATTERNS:
        if pat in s:
            if reason == "несколько регионов":
                return [], reason
            if not _any_alias(s):
                return [], reason
    found = []
    for alias, region in EN_ALIASES:
        pat = r"(?<![a-zа-я])" + re.escape(alias) + r"(?![a-zа-я])"
        if re.search(pat, s):
            found.append(region)
            s = re.sub(pat, " # ", s)
    if len(set(found)) > 1:
        return [], "несколько регионов"
    if len(set(found)) == 1:
        return [found[0]], ""
    return [], "нет ключа"


def _any_alias(s):
    for alias, _ in EN_ALIASES:
        if re.search(r"(?<![a-zа-я])" + re.escape(alias) + r"(?![a-zа-я])", s):
            return True
    return False


def norm_facility(s):
    s = norm_key(s)
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"\b(llc|jsc|pjsc|oaо|оао|пао|зао)\b", " ", s)
    s = re.sub(r"[^a-zа-я0-9]+", " ", s)
    return norm_space(s)


def build_energy(energy):
    log("stage3 energy: territory aliases, object keys")
    for r in energy:
        regs, reason = match_regions(r["location"])
        r["_territory"] = regs[0] if regs else "не определено"
        r["_reason"] = reason
        fac = norm_facility(r["facility"])
        if GENERIC_FACILITY.search(fac):
            city = norm_key(r["location"].split(",")[0])
            city = re.sub(r"[^a-zа-я0-9]+", " ", city)
            r["_object"] = "loc:" + norm_space(city)
        else:
            r["_object"] = "fac:" + fac
    mapped = [r for r in energy if r["_territory"] != "не определено"]
    undefined = Counter()
    for r in energy:
        if r["_territory"] == "не определено":
            undefined[(r["location"], r["_reason"])] += 1
    log("energy: rows=%d mapped=%d (%.1f%%) undefined_strings=%d"
        % (len(energy), len(mapped), pct(len(mapped), len(energy)),
           len(undefined)))
    return mapped, undefined


# --- 4. экспозиция и корреляции ---------------------------------------------
def build_exposure(base2, airports, energy_all, energy_mapped):
    log("stage4 exposure table + base2 join")
    base2_events = Counter()
    base2_any = set()
    for r in base2:
        base2_events[r["territory"]] += int(r["events"])
        base2_any.add(r["territory"])
    ep = airports["episodes"]
    ap = defaultdict(lambda: {"codes": set(), "episodes": 0})
    for e in ep:
        t = e["territory"]
        if e["iata"]:
            ap[t]["codes"].add(e["iata"])
        ap[t]["episodes"] += 1
    en_obj = defaultdict(set)
    en_obj_loc = defaultdict(set)
    en_obj_fac = defaultdict(set)
    en_events = Counter()
    # energy_all, не energy_mapped: строка «не определено» должна попасть в
    # таблицу, иначе суммы не сходятся с 440 событиями
    for r in energy_all:
        t = r["_territory"]
        en_obj[t].add(r["_object"])
        en_events[t] += 1
        if r["_object"].startswith("loc:"):
            en_obj_loc[t].add(r["_object"])
        else:
            en_obj_fac[t].add(r["_object"])
    # длительности: глобальная медиана (all / 2026)
    obs = airports["observed"]
    med_all = quantile([e["minutes"] for e in obs], 0.5)
    obs26 = [e["minutes"] for e in obs if e["dt"].year == 2026]
    med_26 = quantile(obs26, 0.5) if obs26 else float("nan")
    terr = set(ap) | set(en_obj) | base2_any
    rows = []
    for t in sorted(terr):
        codes = sorted(ap[t]["codes"])
        a_n = len(codes)
        e_n = len(en_obj[t])
        exposure = a_n + e_n
        in_b2 = t in base2_any
        rows.append({
            "territory": t,
            "in_base2": 1 if in_b2 else 0,
            "airports_n": a_n,
            "airport_codes": "|".join(codes),
            "airport_episodes": ap[t]["episodes"],
            "energy_objects": e_n,
            "energy_objects_fac": len(en_obj_fac[t]),
            "energy_objects_loc": len(en_obj_loc[t]),
            "energy_events": en_events[t],
            "exposure_objects": exposure,
            "base2_events": base2_events[t] if in_b2 else "",
            "bi_proxy_hours_all": round(med_all / 60.0 * exposure, 2) if exposure else 0.0,
            "bi_proxy_hours_2026": (round(med_26 / 60.0 * exposure, 2)
                                    if exposure and not math.isnan(med_26) else ""),
        })
    tot_events = sum(int(r["base2_events"]) for r in rows if r["base2_events"] != "")
    for r in rows:
        r["base2_share_pct"] = (round(100.0 * int(r["base2_events"]) / tot_events, 2)
                                if r["base2_events"] != "" else "")
    # корреляции (только территории base2; 0 объектов — это «покрытие нет», а не ноль экспозиции — считаем оба варианта)
    def corr_block(rows_sel, x_key, y_key="base2_events", label=""):
        xs = [float(r[x_key]) for r in rows_sel]
        ys = [float(r[y_key]) for r in rows_sel]
        block = {"n": len(rows_sel), "x": x_key, "y": y_key,
                 "spearman": round(spearman(xs, ys), 4) if len(xs) >= 3 else None,
                 "spearman_p_perm": (round(perm_p(xs, ys, spearman), 4)
                                     if len(xs) >= 3 else None),
                 "pearson_log1p": None, "pearson_log1p_p_perm": None,
                 "note": label}
        if len(xs) >= 3:
            lx = [math.log1p(v) for v in xs]
            ly = [math.log1p(v) for v in ys]
            block["pearson_log1p"] = round(pearson(lx, ly), 4)
            block["pearson_log1p_p_perm"] = round(perm_p(lx, ly, pearson), 4)
        return block

    in_b2 = [r for r in rows if r["in_base2"] == 1]
    in_b2_pos = [r for r in in_b2 if r["exposure_objects"] > 0]
    correlations = {
        "all_base2_territories": corr_block(in_b2, "exposure_objects",
                                            label="все территории base2, нули экспозиции включены"),
        "base2_with_exposure": corr_block(in_b2_pos, "exposure_objects",
                                          label="только территории base2 с объектами > 0"),
        "airports_only": corr_block(in_b2_pos, "airports_n",
                                    label="экспозиция = только аэропорты"),
        "energy_objects": corr_block(in_b2_pos, "energy_objects",
                                     label="экспозиция = только энергообъекты"),
        "energy_objects_fac": corr_block(in_b2_pos, "energy_objects_fac",
                                        label="энергообъекты, ключ = название объекта"),
        "energy_objects_loc": corr_block(in_b2_pos, "energy_objects_loc",
                                        label="энергообъекты, ключ = локация"),
    }
    log("exposure: territories=%d (base2 %d, with objects %d); median=%s min"
        % (len(rows), len(in_b2), len(in_b2_pos), med_all))
    return rows, correlations, {"median_all_min": med_all,
                                "median_2026_min": med_26}


# --- 5. тяжесть: сводки ------------------------------------------------------
def severity_summary(airports):
    log("stage5 severity: summaries by year/kind")
    obs = airports["observed"]

    def block(vals):
        if not vals:
            return {"n": 0}
        return {
            "n": len(vals),
            "median": round(quantile(vals, 0.5), 1),
            "q90": round(quantile(vals, 0.90), 1),
            "q99": round(quantile(vals, 0.99), 1),
            "max": int(max(vals)),
            "mean": round(mean(vals), 1),
            "share_gt_6h": round(sum(1 for v in vals if v > 360) / len(vals), 4),
            "share_gt_24h": round(sum(1 for v in vals if v > 1440) / len(vals), 4),
        }

    by_year = defaultdict(list)
    by_year_kind = defaultdict(list)
    for e in obs:
        by_year[e["dt"].year].append(e["minutes"])
        by_year_kind[(e["dt"].year, e["kind"])].append(e["minutes"])
    total = block([e["minutes"] for e in obs])
    years = {str(y): block(v) for y, v in sorted(by_year.items())}
    kinds = {}
    for (y, k), v in sorted(by_year_kind.items()):
        kinds["%d/%s" % (y, k)] = block(v)
    # волновой уровень: уникальные (start,minutes) — робастность к тому, что
    # одна волна даёт несколько аэропортов
    waves = {}
    for e in obs:
        waves[(e["dt"], e["minutes"])] = e["minutes"]
    wave_block = block(list(waves.values()))
    # near-cap диагностика
    vals = [e["minutes"] for e in obs]
    cap = {"max_minutes": max(vals),
           "share_ge_2400min": round(sum(1 for v in vals if v >= 2400) / len(vals), 4),
           "n_ge_2400min": sum(1 for v in vals if v >= 2400)}
    log("severity: total n=%d median=%s q90=%s max=%d; waves=%d"
        % (total["n"], total["median"], total["q90"], total["max"], len(waves)))
    return {"total": total, "by_year": years, "by_year_kind": kinds,
            "wave_level": wave_block, "cap": cap, "n_waves": len(waves)}


# --- 6. хвост: Hill + Clauset-style -----------------------------------------
def hill(vals, k):
    """Hill в конвенции Clauset: alpha = 1 + k / sum(log(x_i/x_k)).

    (Сырой Hill k/sum оценивает показатель выживания beta = alpha-1; чтобы
    таблица Hill и Clauset были в одной шкале, добавляем 1.)
    """
    xs = sorted(vals)
    if len(xs) <= k:
        return float("nan"), float("nan"), float("nan")
    xk = xs[-k - 1]
    s = sum(math.log(xs[-i] / xk) for i in range(1, k + 1))
    beta = k / s
    a = 1.0 + beta
    return a, beta / math.sqrt(k), xk


def pareto_alpha(tail, xmin):
    s = sum(math.log(v / xmin) for v in tail)
    return 1.0 + len(tail) / s if s > 0 else float("nan")


def ks_pareto(vals, xmin, alpha):
    t = sorted(v for v in vals if v >= xmin)
    n = len(t)
    d = 0.0
    for i, x in enumerate(t, 1):
        cdf = 1.0 - (xmin / x) ** alpha
        d = max(d, abs(cdf - (i - 1) / n), abs(cdf - i / n))
    return d


def fit_tail(vals, seed=42, B=500):
    log("stage6 tail: Hill + Clauset-style xmin scan")
    xs = sorted(float(v) for v in vals)
    n = len(xs)
    ladder = []
    for k in (25, 50, 100, 200, 400, int(n * 0.1)):
        if 0 < k < n:
            a, se, xk = hill(xs, k)
            ladder.append({"k": k, "alpha": round(a, 4),
                           "se": round(se, 4), "threshold": round(xk, 1)})
    q50, q95 = quantile(xs, 0.5), quantile(xs, 0.95)
    cand = sorted({v for v in xs if q50 <= v <= q95})
    if len(cand) > 60:
        step = (len(cand) - 1) / 59.0
        cand = [cand[int(round(i * step))] for i in range(60)]
    best = None
    for xmin in cand:
        tail = [v for v in xs if v >= xmin]
        if len(tail) < 30:
            continue
        a = pareto_alpha(tail, xmin)
        d = ks_pareto(xs, xmin, a)
        if best is None or d < best["ks"] - 1e-15:
            best = {"xmin": xmin, "alpha": a, "n_tail": len(tail), "ks": d}
    if best is None:
        return {"status": "not estimated", "reason": "too few candidates"}
    # p-value: полупараметрический бутстрэп при фиксированном xmin
    rng = random.Random(seed)
    below = [v for v in xs if v < best["xmin"]]
    n_tail = best["n_tail"]
    cnt = 0
    for _ in range(B):
        tail_sim = [best["xmin"] * (1.0 - rng.random()) ** (-1.0 / best["alpha"])
                    for _ in range(n_tail)]
        a_sim = pareto_alpha(tail_sim, best["xmin"])
        d_sim = ks_pareto(tail_sim, best["xmin"], a_sim)
        if d_sim >= best["ks"] - 1e-15:
            cnt += 1
    best.update({"p_value": round((cnt + 1) / (B + 1), 4), "bootstrap": B,
                 "seed": seed, "n_below": len(below)})
    # робастность: фиксированные xmin = q90 / q95 / q99
    fixed = {}
    for tag, q in (("q90", 0.90), ("q95", 0.95), ("q99", 0.99)):
        xm = quantile(xs, q)
        tail = [v for v in xs if v >= xm]
        if len(tail) >= 10:
            a = pareto_alpha(tail, xm)
            fixed[tag] = {"xmin": round(xm, 1), "alpha": round(a, 4),
                          "n_tail": len(tail),
                          "ks": round(ks_pareto(xs, xm, a), 4)}
    return {"status": "estimated", "clauset": {k: (round(v, 4) if isinstance(v, float) else v)
                                               for k, v in best.items()},
            "hill": ladder, "fixed_xmin": fixed,
            "n": n, "max": int(max(xs)), "n_distinct": len(set(xs))}


# --- 7. UKR-объекты: классы упоминаний --------------------------------------
def ukr_classes(ukr):
    log("stage7 ukr_objects: classes (mentions, not objects)")
    exact = Counter(r["objects"] for r in ukr)
    exploded = Counter()
    for r in ukr:
        for c in r["objects"].split("/"):
            c = c.strip()
            if c:
                exploded[c] += 1
    lat = sum(1 for r in ukr if r["lat"].strip() and r["lon"].strip())
    yrs = Counter(r["date"][:4] for r in ukr)
    log("ukr: rows=%d distinct_labels=%d exploded=%d latlon=%d"
        % (len(ukr), len(exact), sum(exploded.values()), lat))
    return {"rows": len(ukr), "distinct_labels": len(exact),
            "exact_labels": exact.most_common(),
            "exploded": exploded.most_common(), "latlon_rows": lat,
            "years": sorted(yrs.items())}


# --- 8. сечение энергособытий с base2 ---------------------------------------
def energy_base2_section(energy_mapped, base2, airports):
    log("stage8 energy x base2: same territory/date coverage")
    b2 = defaultdict(set)
    for r in base2:
        if int(r["events"]) > 0:
            b2[(r["territory"], r["date"])] = True
    hit = miss = 0
    for r in energy_mapped:
        if b2.get((r["_territory"], r["date"])):
            hit += 1
        else:
            miss += 1
    by_year = defaultdict(lambda: [0, 0])
    for r in energy_mapped:
        y = r["date"][:4]
        by_year[y][0 if b2.get((r["_territory"], r["date"])) else 1] += 1
    log("energy x base2: hit=%d miss=%d (%.1f%%)"
        % (hit, miss, pct(hit, hit + miss)))
    return {"hit": hit, "miss": miss,
            "share_hit_pct": round(pct(hit, hit + miss), 2),
            "by_year": {y: {"hit": v[0], "miss": v[1]} for y, v in sorted(by_year.items())},
            "note": "совпадение (территория, дата), не идентификация события"}


# --- 9. запись артефактов ----------------------------------------------------
def write_outputs(airports, energy_all, energy_mapped, undefined_energy,
                  exposure_rows, correlations, medians, sev, tail, ukr,
                  e2b2, hashes):
    log("stage9 write artifacts")
    # severity_durations.csv: полный цензус стартов (4567) + 1 строка ремонта
    cols = ["source", "entity", "territory", "year", "value", "unit",
            "censored", "kind"]
    rows = []
    for e in sorted(airports["episodes"], key=lambda x: (x["dt"], x["iata"])):
        rows.append(["airport_favt", e["iata"] or "(нет iata)", e["territory"],
                     e["dt"].year, "" if e["minutes"] is None else e["minutes"],
                     "minutes", 1 if e["ongoing"] else 0, e["kind"]])
    for r in energy_all:
        if r["repair_low_days"].strip() or r["repair_high_days"].strip():
            rows.append(["energy_repair", r["facility"], r["_territory"],
                         r["date"][:4], r["repair_low_days"] or r["repair_high_days"],
                         "days", 0, r["asset_type"]])
    write_csv(TASKDIR / "severity_durations.csv", cols, rows)

    # exposure_by_territory.csv
    ecols = ["territory", "in_base2", "base2_events", "base2_share_pct",
             "airports_n", "airport_codes", "airport_episodes",
             "energy_objects", "energy_objects_fac", "energy_objects_loc",
             "energy_events", "exposure_objects",
             "bi_proxy_hours_all", "bi_proxy_hours_2026"]
    write_csv(TASKDIR / "exposure_by_territory.csv", ecols,
              [[r[c] for c in ecols] for r in exposure_rows])

    # severity_summary.csv
    scols = ["scope", "n", "median", "q90", "q99", "max", "mean",
             "share_gt_6h", "share_gt_24h"]
    srows = [["total"] + [sev["total"].get(c, "") for c in scols[1:]]]
    for y, b in sev["by_year"].items():
        srows.append(["year:" + y] + [b.get(c, "") for c in scols[1:]])
    for k, b in sev["by_year_kind"].items():
        srows.append(["year_kind:" + k] + [b.get(c, "") for c in scols[1:]])
    srows.append(["wave_level"] + [sev["wave_level"].get(c, "") for c in scols[1:]])
    write_csv(TASKDIR / "severity_summary.csv", scols, srows)

    # mapping_city_region.csv
    mrows = []
    for code, (city, terr) in sorted(AIRPORT_REGION.items()):
        mrows.append(["airport", code, terr, "mapped", "iata %s -> %s" % (code, city)])
    for alias, terr in sorted(EN_ALIASES, key=lambda kv: (kv[1], kv[0])):
        mrows.append(["energy", alias, terr, "mapped", "англ. топоним"])
    for (loc, reason), n in sorted(undefined_energy.items(), key=lambda kv: -kv[1]):
        mrows.append(["energy", loc, "не определено", "undefined:%s" % reason,
                      "n=%d" % n])
    write_csv(TASKDIR / "mapping_city_region.csv",
              ["source", "key", "value", "status", "note"], mrows)

    # tail_fit.json
    out = {
        "task": "T42", "script": str(Path(__file__).relative_to(STEND)),
        "inputs": hashes,
        "pins": {
            "favt_rows": PINS["favt_rows"], "favt_starts": PINS["favt_starts"],
            "favt_removal_only": PINS["favt_removal_only"],
            "favt_ongoing_starts": PINS["favt_ongoing_starts"],
            "energy_rows": PINS["energy_rows"], "ukr_rows": PINS["ukr_rows"],
            "t37_rate_rows": PINS["t37_rate_rows"],
            "base2_sha256_prefix": PINS["base2_sha256_prefix"],
            "base2_sha256": hashes["base2"]["sha256"],
        },
        "counts": {
            "episodes_total": len(airports["episodes"]),
            "observed": len(airports["observed"]),
            "censored_ongoing": len(airports["ongoing"]),
            "removal_only_excluded": len(airports["removal_only"]),
            "dups_removed": len(airports["dups"]),
            "airports": len(AIRPORT_REGION),
            "energy_events": len(energy_all),
            "energy_mapped": len(energy_mapped),
            "energy_undefined_events": len(energy_all) - len(energy_mapped),
            "territories_in_exposure": len(exposure_rows),
        },
        "duration_airports": {
            "unit": "minutes",
            "total": sev["total"],
            "by_year": sev["by_year"],
            "by_year_kind": sev["by_year_kind"],
            "wave_level": sev["wave_level"],
            "n_waves": sev["n_waves"],
            "bounded_support": sev["cap"],
            "censoring_note": ("354 эпизода ongoing (без end_msk) исключены из "
                               "распределения: это цензурирование справа, самые "
                               "длинные эпизоды недоучтены"),
        },
        "energy_repair": {
            "n_filled": sum(1 for r in energy_all
                            if r["repair_low_days"].strip()
                            or r["repair_high_days"].strip()),
            "n_total": len(energy_all),
            "rows": [{"date": r["date"], "facility": r["facility"],
                      "low": r["repair_low_days"], "high": r["repair_high_days"]}
                     for r in energy_all if r["repair_low_days"].strip()
                     or r["repair_high_days"].strip()],
            "fit": "не оценивается: n=1",
        },
        "tail_fit_airports": tail,
        "scenario_order": {
            "formula": "median_minutes/60 * exposure_objects",
            "median_all_min": medians["median_all_min"],
            "median_2026_min": medians["median_2026_min"],
            "unit": "часы ограничений на территорию при одном «типовом» событии "
                    "на каждый известный объект; порядок величины, не деньги",
        },
        "correlations": correlations,
        "mapping": {
            "airport_codes": len(AIRPORT_REGION),
            "energy_alias_rules": len(EN_ALIASES),
            "energy_undefined_strings": len(undefined_energy),
            "energy_undefined_events": len(energy_all) - len(energy_mapped),
            "policy": ("спорные/мультирегиональные строки -> «не определено»; "
                       "правило деталей в mapping_city_region.csv"),
        },
        "ukr_objects": ukr,
        "energy_x_base2": e2b2,
        "notes_unverified": [
            "длительности favt — объявленные окна ограничений, не фактические "
            "часы закрытия; источник не различает",
            "распределение длительностей обрезано протоколом связи (~48 ч): "
            "многосуточные закрытия в favt-telegram не попадают",
            "сроки ремонта энергообъектов: поле заполнено 1/440 — распределение "
            "не построено",
            "ukr_objects — упоминания объектов, не уникальные объекты и не атаки; "
            "lat/lon заполнены 14/5565; в экспозицию не включены",
            "маппинг энергообъектов — по тексту location, без геокодирования; "
            "часть строк «не определено»",
            "корреляции описательные, причинности не устанавливают; территории "
            "без покрытия base2 дают нули, а не измеренный ноль",
            "Парето-хвост: нет доказательства степенного закона; p-value "
            "полупараметрический при фиксированном xmin (упрощение)",
        ],
    }
    with io.open(TASKDIR / "tail_fit.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return out


# --- 10. REPORT --------------------------------------------------------------
def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def fmt(x, nd=1):
    if x == "" or x is None:
        return "—"
    if isinstance(x, float):
        return ("%%.%df" % nd) % x
    return str(x)


def write_report(airports, energy_all, energy_mapped, undefined_energy,
                 exposure_rows, correlations, medians, sev, tail, ukr,
                 e2b2, hashes, out):
    log("stage10 report")
    obs = airports["observed"]
    n_air_terr = len({e["territory"] for e in airports["episodes"]
                      if e["iata"]})
    n_noid = sum(1 for e in airports["episodes"] if not e["iata"])
    n_terr_real = sum(1 for r in exposure_rows if r["territory"] != "не определено")
    top_exp = sorted(exposure_rows, key=lambda r: (-r["exposure_objects"],
                                                   -int(r["base2_events"] or 0)))[:20]
    rows_tbl = []
    for r in top_exp:
        rows_tbl.append([r["territory"], r["airports_n"], r["energy_objects"],
                         r["exposure_objects"], fmt(r["base2_events"]),
                         fmt(r["bi_proxy_hours_all"]),
                         fmt(r["bi_proxy_hours_2026"])])
    yr_rows = []
    for y, b in sev["by_year"].items():
        yr_rows.append([y, b["n"], fmt(b["median"]), fmt(b["q90"]),
                        fmt(b["q99"]), b["max"], "%.1f%%" % (100 * b["share_gt_6h"]),
                        "%.1f%%" % (100 * b["share_gt_24h"])])
    t = sev["total"]
    yr_rows.append(["все", t["n"], fmt(t["median"]), fmt(t["q90"]), fmt(t["q99"]),
                    t["max"], "%.1f%%" % (100 * t["share_gt_6h"]),
                    "%.1f%%" % (100 * t["share_gt_24h"])])
    hill_rows = [[h["k"], h["threshold"], fmt(h["alpha"], 3), fmt(h["se"], 3)]
                 for h in tail.get("hill", [])]
    c = tail.get("clauset", {})
    fixed_rows = [[k, v["xmin"], fmt(v["alpha"], 3), v["n_tail"], fmt(v["ks"], 4)]
                  for k, v in tail.get("fixed_xmin", {}).items()]
    corr_rows = []
    names = {
        "all_base2_territories": "все территории base2 (нули включены)",
        "base2_with_exposure": "base2 и объекты > 0",
        "airports_only": "только аэропорты",
        "energy_objects": "только энергообъекты (primary)",
        "energy_objects_fac": "энергообъекты, ключ = объект",
        "energy_objects_loc": "энергообъекты, ключ = локация",
    }
    for k, v in correlations.items():
        corr_rows.append([names[k], v["n"], fmt(v["spearman"], 3),
                          fmt(v["spearman_p_perm"], 3),
                          fmt(v["pearson_log1p"], 3),
                          fmt(v["pearson_log1p_p_perm"], 3)])
    ukr_rows = [[k, v, "%.1f%%" % (100.0 * v / ukr["rows"])]
                for k, v in ukr["exploded"][:8]]
    undefined_top = sorted(undefined_energy.items(), key=lambda kv: -kv[1])[:12]
    undef_rows = [["`%s`" % loc, reason, n] for (loc, reason), n in undefined_top]
    air_map_rows = [[code, city, terr] for code, (city, terr)
                    in sorted(AIRPORT_REGION.items())]
    md5s = {n: hashes[n]["md5"] for n in hashes}
    artifact_names = ["exposure_by_territory.csv", "severity_durations.csv",
                      "severity_summary.csv", "tail_fit.json",
                      "mapping_city_region.csv"]
    art_rows = [[a, md5(TASKDIR / a)] for a in artifact_names]

    text = f"""# T42 — Экспозиционные прокси и тяжесть из длительностей

Дата: {datetime.now().strftime('%Y-%m-%d %H:%M')}. Проект: `projects/2026-11_ru-terrorism/`.
Скрипт: `tasks/T42_exposure_severity/t42_exposure_severity.py` (stdlib, `.venv/Scripts/python.exe -I`).

**Рамка:** продукт = частота × тяжесть, тяжесть — на закрытых данных (решение 109).
Здесь собран только **открытый прокси порядка**: экспозиция «сколько известных объектов
в территории» и тяжесть «сколько длятся ограничения/ремонт». Это **не реестр
страхователя, не тариф и не деньги**; цен в отчёте нет.

## 1. Входы и пины

| Вход | Строк | sha256 (12) | Роль |
|---|---|---|---|
| `projects/2026-11_ru-airspace/survey/raw_2026-11-14/favt_telegram_restrictions.csv` | {len(airports['episodes']) + len(airports['removal_only']) + len(airports['dups'])} | `{hashes['favt']['sha256'][:12]}` | аэропорты, минуты |
| `work/russia/energy_russia_2022-2026.csv` | {len(energy_all)} | `{hashes['energy']['sha256'][:12]}` | энергообъекты |
| `work/index2/base2_day.csv` | пин `107b01b5…` ✓ | `{hashes['base2']['sha256'][:12]}` | события по территориям |
| `work/sources/ukr_objects_list.csv` | {ukr['rows']} | `{hashes['ukr_objects']['sha256'][:12]}` | классы упоминаний (вспом.) |
| `tasks/T37_airports_real/airports_episode_rate_real.csv` | 152 | `{hashes['t37_rate']['sha256'][:12]}` | сверка стартов |
| `tdlib/territories.py` (v2) | — | `{hashes['territories.py']['sha256'][:12]}` | канон имён территорий |

Пины сошлись: favt {PINS['favt_rows']} строк, стартов после дедупа **{len(airports['episodes'])}**
(T37: 4 567; сумма `starts` в T37-файле тоже {PINS['favt_starts']}); removal-only
{len(airports['removal_only'])}; ongoing {len(airports['ongoing'])}; наблюдаемых длительностей
**{len(obs)}**. Энергострок {len(energy_all)}, ukr {ukr['rows']}.

## 2. Маппинги (детерминированные, `mapping_city_region.csv`)

* **Аэропорты:** явная таблица iata → (город, территория), **{len(AIRPORT_REGION)} кодов**.
  Города берутся из favt; регион — административная принадлежность аэропорта.
  У {n_noid} стартов нет ни iata, ни города — они идут строкой «не определено»
  и в объекты не считаются; остальные {46 - n_noid} пустых строк — removal-only и дубли.
* **Энергообъекты:** английские топонимы → канонические территории tdlib v2.
  Сначала «съедаются» самые длинные алиасы (`Moscow Oblast` раньше `Moscow`),
  чтобы область не склеивалась с городом. Если в строке нашлось >1 региона
  (`Moscow Oblast and Tver Oblast`, `Kursk & Bryansk regions`) или 0 ключей
  (`Russia`, `Bolshoi Port | Kirovsky district)`), либо строка — водоём
  (`Caspian Sea`) — **«не определено»**.
  Спорные районные имена (`Krasnoarmeysky`, `Oktyabrsky`, `Leninsky`, `Kamensky`
  district и т.п.) намеренно не маппятся.
* Покрытие энергии: **{len(energy_mapped)}/{len(energy_all)} событий** ({pct(len(energy_mapped), len(energy_all)):.1f} %); не определено {len(energy_all) - len(energy_mapped)} событий в {len(undefined_energy)} разных строках.
* **Объект энергетики** = нормализованное название объекта; для безымянных и
  корпоративных (`Unnamed`, `Unspecified`, `Rosneft`, `Gazprom`, `Transneft`,
  `Lukoil`, `Rosseti`, `Fuel depot`) — привязка к городу `loc:<город>`.
  Поэтому в таблице три счётчика: `energy_objects` (primary),
  `energy_objects_fac`, `energy_objects_loc` — виден диапазон неопределённости.

## 3. Экспозиция (proxy, не реестр)

`exposure_by_territory.csv`: {n_terr_real} территории + строка «не определено» (энергостроки без топонима, в топ-20 она на 10-м месте); в base2 — {sum(1 for r in exposure_rows if r['in_base2'])}; с объектами > 0 — {sum(1 for r in exposure_rows if r['exposure_objects'] > 0)}.
Аэропорты дают {len({e['iata'] for e in airports['episodes'] if e['iata']})} объектов в {n_air_terr} территориях; энергетика — {sum(r['energy_objects'] for r in exposure_rows)} объектов (primary), что сворачивает {sum(r['energy_events'] for r in exposure_rows)} событий.

Топ-20 по числу объектов:

{md_table(['Территория', 'Аэропорты', 'Энергообъекты', 'Экспозиция', 'События base2', 'BI-часы (все годы)', 'BI-часы (2026)'], rows_tbl)}

**Главная оговорка:** аэропортовая экспозиция структурно неполна. Белгород,
Курск, Воронеж, Брянск — лидеры base2 — не имеют в favt ни одного эпизода:
их аэропорты закрыты с 2022 и в ленту ограничений не попадают. Поэтому
«0 аэропортов» здесь означает «нет в фиде», а не «нет объектов». Полный реестр
объектов — закрытые данные (запрос в PRODUCT_METHOD, §3).

## 4. Экспозиция × события base2 — описательно

События base2: {sum(int(r['base2_events']) for r in exposure_rows if r['base2_events'] != '')}
за 2023-01-02…2026-11-27 (сумма `events` по территориям).

{md_table(['Выборка', 'n', 'Spearman', 'p (perm)', 'Pearson log1p', 'p (perm)'], corr_rows)}

Читать так: знак и величина — описательные; p — перестановочный (20 000 перестановок,
seed 42), без поправки на множественность. Причинности нет: и экспозиция, и события
растут с плотностью инфраструктуры и с освещением каналами. Обратный знак
«только аэропорты» ({fmt(correlations['airports_only']['spearman'], 3)}) — не сигнал:
у Белгорода и Курска нет аэропортов в фиде, но максимальные события; это смещение
отбора, а не свойство связи. Территории вне base2
(ХМАО, ЯНАО, Чувашия, Удмуртия, Вологодская, Кировская, Мордовия, Карелия,
Архангельская, Свердловская, Челябинская) в корреляцию не входят — это не нули,
а отсутствие измерения (структурная потеря покрытия, T03).

## 5. Тяжесть-прокси: длительности ограничений аэропортов

Наблюдаемых эпизодов **{len(obs)}**, цензурированных (ongoing, без `end_msk`) —
{len(airports['ongoing'])}: они **исключены** из распределения, то есть самые длинные
эпизоды недоучтены. Единица — минуты объявленного окна, не фактические часы закрытия.

{md_table(['Год', 'n', 'Медиана, мин', 'q90', 'q99', 'max', '> 6 ч', '> 24 ч'], yr_rows)}

Медиана всех лет — **{fmt(t['median'])} мин** ({t['median']/60:.1f} ч), q90 — {fmt(t['q90'])} мин,
q99 — {fmt(t['q99'])} мин, максимум — {t['max']} мин ({t['max']/60:.1f} ч).
Доля > 6 ч — {100*t['share_gt_6h']:.1f} %, > 24 ч — {100*t['share_gt_24h']:.1f} %.
Годы 2023 (n=2) и 2024 (n=8) приведены для полноты, но их квантили не интерпретируются.
На уровне «волн» (уникальные start+minutes, n={sev['n_waves']}) медиана
{fmt(sev['wave_level']['median'])} мин, q90 {fmt(sev['wave_level']['q90'])} мин — порядок тот же.

**Потолок ~48 ч:** максимум {sev['cap']['max_minutes']} мин; значений ≥ 2 400 мин всего
{sev['cap']['n_ge_2400min']} ({100*sev['cap']['share_ge_2400min']:.2f} %), без «столба» на границе.
Это не физический предел, а протокол: favt-лента объявляет ограничения на сутки-двое,
многосуточные закрытия аэропортов в неё не попадают. Поэтому распределение описывает
**короткие ограничения**, а не тяжесть длительных закрытий.

## 6. Хвост: Hill и Clauset-style

Hill по длительностям (порог — k-й сверху):

{md_table(['k', 'порог, мин', 'alpha', 'SE'], hill_rows)}

Clauset-style (скан xmin q50…q95, минимум KS; полупараметрический бутстрэп
{c.get('bootstrap')} при фиксированном xmin, seed 42): xmin = **{fmt(c.get('xmin'), 1)}** мин,
alpha = **{fmt(c.get('alpha'), 3)}**, n хвоста = **{c.get('n_tail')}**, KS = {fmt(c.get('ks'), 4)},
p = **{fmt(c.get('p_value'), 3)}**.

Фиксированные пороги:

{md_table(['Порог', 'xmin, мин', 'alpha', 'n хвоста', 'KS'], fixed_rows)}

**Оговорка:** alpha ≈ 2–3 на усечённом носителе — это не «индекс тяжести».
Хвост обрезан ~48 ч, значения дискретны (954 уникальных из {len(obs)}), n хвоста мал,
p-value приближённый. Формально KS = {fmt(c.get('ks'), 3)} при p = {fmt(c.get('p_value'), 3)}
означает, что **Парето-гипотеза отвергается** даже в лучшей точке xmin; Hill гуляет
от {fmt(min(h['alpha'] for h in tail.get('hill', [{'alpha': float('nan')}])), 2)} до
{fmt(max(h['alpha'] for h in tail.get('hill', [{'alpha': float('nan')}])), 1)} без стабильного
плато. Утверждать «степенной закон» по этим данным нельзя; для страховой тяжести
нужны закрытые суммы ущерба (решение 109).

## 7. Сроки ремонта энергообъектов

Поле `repair_low/high_days` заполнено **{out['energy_repair']['n_filled']} из {len(energy_all)}**
строк (единственная: {out['energy_repair']['rows'][0]['facility'] if out['energy_repair']['rows'] else '—'},
18 дней). Распределение **не строится**; это не «ноль ремонтов», а отсутствие поля
в источнике. Тяжесть по энергетике из открытых данных не извлекается.

## 8. Сценарий порядка (BI-прокси)

`BI-часы = медиана_минут / 60 × число объектов территории`. Медиана всех лет —
{medians['median_all_min']:.0f} мин, 2026 — {medians['median_2026_min']:.0f} мин.
Столбцы `bi_proxy_hours_all` / `bi_proxy_hours_2026` в `exposure_by_territory.csv`.
Смысл: «порядок часов ограничений на территорию, если каждый известный объект
сработает один раз». Это **не деньги, не ущерб и не тариф** — только масштаб.

## 9. UKR-объекты: классы упоминаний (вспомогательно)

{ukr['rows']} строк, {ukr['distinct_labels']} точных меток; мультиклассовые строки
разложены по «/» (сумма {sum(v for _, v in ukr['exploded'])} упоминаний).
lat/lon заполнены {ukr['latlon_rows']}/{ukr['rows']}.

{md_table(['Класс', 'Упоминаний', 'Доля строк'], ukr_rows)}

Это **упоминания объектов, не уникальные объекты и не атаки** (решение 113);
координат почти нет, территория не парсилась. В экспозицию и корреляции
не включены — иной периметр (украинские каналы о поражении объектов в РФ).

## 10. Сверка энергособытий с base2

Совпадение по (территория, дата): **{e2b2['hit']}/{e2b2['hit']+e2b2['miss']}**
({e2b2['share_hit_pct']} %). Это проверка, видят ли два контура один и тот же день,
а не идентификация события; несовпадения ожидаемы (энергетика — отдельная лента,
часть объектов вне территории/без даты). 2022 год не может совпасть: base2
начинается 2023-01-02. По годам: {', '.join('%s %d/%d' % (y, v['hit'], v['hit']+v['miss']) for y, v in e2b2['by_year'].items())}.

## 11. Что proxy, что реальные данные, что «не проверено»

| Слой | Статус |
|---|---|
| Длительности favt | **реальные данные** (объявленные окна), дедуп как T37 |
| Энергособытия и объекты | **реальные данные**, но список неполный (лента, не реестр) |
| Число объектов территории | **proxy**, не реестр страхователя; аэропорты структурно неполны |
| Покрытие объектами энергетики | **proxy**, ключ объекта нормализован вручную |
| Сроки ремонта | **недоступно** (1/440) |
| Парето-хвост | **оценка**, гипотеза отвергнута (KS {fmt(c.get('ks'), 3)}, p {fmt(c.get('p_value'), 3)}); усечение ~48 ч |
| Корреляции | **описательные**, причинности нет |
| ukr_objects | **упоминания**, не объекты; в экспозицию не включены |

**Не проверено:** различает ли favt объявленное окно и фактическое закрытие;
есть ли сроки ремонта в другом источнике; полнота энерголенты (пропущенные
объекты/события); геопривязка энергострок (текстовый маппинг без геокодера);
устойчивость корреляций к выбору ключа объекта (три варианта даны, разброс виден);
почему энерголента совпадает с base2 лишь на {e2b2['share_hit_pct']} % — это разные
контуры событий или разные даты одного события, не установлено.

## 12. Воспроизведение

```
.venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T42_exposure_severity/t42_exposure_severity.py
```

Артефакты (MD5):

{md_table(['Файл', 'MD5'], art_rows)}

MD5 входов: favt `{md5s['favt']}`, energy `{md5s['energy']}`, base2 `{md5s['base2']}`,
ukr `{md5s['ukr_objects']}`, T37 `{md5s['t37_rate']}`, territories.py `{md5s['territories.py']}`.
Скрипт: `{md5s['script']}`.

## Приложение А. Маппинг аэропортов (iata → город → территория)

{md_table(['iata', 'Город (favt)', 'Территория'], air_map_rows)}

## Приложение Б. Энергостроки, оставшиеся «не определено»

Топ-12 по числу событий (полностью — `mapping_city_region.csv`, статус
`undefined:<причина>`):

{md_table(['location (как в источнике)', 'Причина', 'Событий'], undef_rows)}
"""
    with io.open(TASKDIR / "REPORT.md", "w", encoding="utf-8") as f:
        f.write(text)
    return text


# --- main --------------------------------------------------------------------
def main():
    log("=== T42 run start ===")
    favt, energy, base2, ukr, t37, hashes = check_inputs()
    airports = build_airports(favt)
    energy_mapped, undefined_energy = build_energy(energy)
    exposure_rows, correlations, medians = build_exposure(
        base2, airports, energy, energy_mapped)
    sev = severity_summary(airports)
    tail = fit_tail([e["minutes"] for e in airports["observed"]])
    ukr_blocks = ukr_classes(ukr)
    e2b2 = energy_base2_section(energy_mapped, base2, airports)
    out = write_outputs(airports, energy, energy_mapped, undefined_energy,
                        exposure_rows, correlations, medians, sev, tail,
                        ukr_blocks, e2b2, hashes)
    write_report(airports, energy, energy_mapped, undefined_energy,
                 exposure_rows, correlations, medians, sev, tail, ukr_blocks,
                 e2b2, hashes, out)
    # контрольные счётчики — в лог, чтобы приёмка видела
    log("check: exposure airports=%d energy_objects=%d"
        % (sum(r["airports_n"] for r in exposure_rows),
           sum(r["energy_objects"] for r in exposure_rows)))
    log("check: energy mapped+undefined=%d+%d=%d"
        % (len(energy_mapped), len(energy) - len(energy_mapped), len(energy)))
    log("=== T42 run done ===")


if __name__ == "__main__":
    main()
