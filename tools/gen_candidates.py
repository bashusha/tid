#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Генератор кандидатов username по регионам (только генерация списка)."""
import io
import sys

REGIONS = [
    ("Татарстан", "16", ["tatarstan", "tatar"]),
    ("Башкортостан", "02", ["bashkortostan", "bashkiria", "bashkort"]),
    ("Удмуртия", "18", ["udmurtia", "udmurt"]),
    ("Чувашия", "21", ["chuvashia", "chuvash"]),
    ("Марий Эл", "12", ["mariel", "mariy_el", "mari"]),
    ("Мордовия", "13", ["mordovia", "mordov"]),
    ("Саратовская", "64", ["saratov", "saratovskaya"]),
    ("Самарская", "63", ["samara", "samarskaya"]),
    ("Ульяновская", "73", ["ulyanovsk", "ulsk"]),
    ("Пензенская", "58", ["penza", "penzenskaya"]),
    ("Оренбургская", "56", ["orenburg", "orenburgskaya"]),
    ("Пермский край", "59", ["perm", "permsky", "perm_kray"]),
    ("Свердловская", "66", ["sverdlovsk", "sverdlovskaya", "ekb"]),
    ("Челябинская", "74", ["chelyabinsk", "chelyabinskaya", "chel"]),
    ("Курганская", "45", ["kurgan", "kurganskaya"]),
    ("Тюменская", "72", ["tyumen", "tyumenskaya"]),
    ("ХМАО", "86", ["khmao", "ugra", "khmao_ugra"]),
    ("ЯНАО", "89", ["yanao", "yamalo", "yamaln"]),
    ("Новосибирская", "54", ["novosibirsk", "nsk"]),
    ("Омская", "55", ["omsk", "omskaya"]),
    ("Томская", "70", ["tomsk", "tomskaya"]),
    ("Кемеровская", "42", ["kemerovo", "kemerovskaya", "kuzbass"]),
    ("Республика Алтай", "04", ["altai", "altaj", "resp_altai"]),
    ("Алтайский край", "22", ["altaiskiy_kray", "altai_kray", "altairegion"]),
    ("Красноярский край", "24", ["krasnoyarsk", "krsk"]),
    ("Хакасия", "19", ["khakasia", "khakassia"]),
    ("Тыва", "17", ["tyva", "tuva"]),
    ("Бурятия", "03", ["buryatia", "buryat"]),
    ("Забайкальский край", "75", ["zabaykalye", "zab", "chita"]),
    ("Иркутская", "38", ["irkutsk", "irkutskaya"]),
    ("Республика Саха (Якутия)", "14", ["sakha", "yakutia"]),
    ("Камчатский край", "41", ["kamchatka", "kamchatskiy"]),
    ("Приморский край", "25", ["primorye", "primorsky"]),
    ("Хабаровский край", "27", ["khabarovsk", "khabarovskiy"]),
    ("Амурская", "28", ["amur", "amurskaya"]),
    ("Сахалинская", "65", ["sakhalin", "sakhalinsk"]),
    ("Магаданская", "49", ["magadan", "magadanskaya"]),
    ("Чукотская АО", "87", ["chukotka", "chukotskiy", "anadyr"]),
    ("Еврейская АО", "79", ["eao", "jewish", "birobidzhan"]),
]


def main():
    out = []
    seen = set()

    def add(u):
        u = u.strip().lower()
        if u and u not in seen:
            seen.add(u)
            out.append(u)

    for name, code, slugs in REGIONS:
        add("opershtab" + code)
        add("opershtab" + str(int(code)))
        for s in slugs:
            add(s + "_opershtab")
            add("opershtab_" + s)
            add("oper" + s)
            add("shtab" + s)
    io.open(sys.argv[1], "w", encoding="utf-8").write("\n".join(out) + "\n")
    print(len(out))


if __name__ == "__main__":
    main()