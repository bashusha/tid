# -*- coding: utf-8 -*-
"""T41. Самопроверка сданных артефактов (без сети, только чтение).

Проверяет: пины входов, структуру и ключевые числа multibreak.json,
power_sim.json, PREREGISTRATION.md, exploration.csv; порядок «регистрация
раньше разведки» по mtime; воспроизводимость multibreak.json по MD5.

Запуск:
  .venv/Scripts/python.exe -I .../T41_multibreak_prereg/selfcheck.py
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

TASKDIR = Path(__file__).resolve().parent
STEND = TASKDIR.parents[3]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
SYNC = PROJECT / "work" / "index2" / "sync_weekly.csv"
BASE_DAY = PROJECT / "work" / "index2" / "base2_day.csv"
ACLED = PROJECT / "work" / "sources" / "acled_relevant_weekly.csv"
ENERGY = PROJECT / "work" / "sources" / "energy_monthly.csv"
AIRPORTS = PROJECT / "tasks" / "T37_airports_real" / "airports_episode_rate_real.csv"
UKR = PROJECT / "work" / "sources" / "ukr_objects_weekly.csv"
BREAKS = STEND / "wxlib" / "breaks.py"

EXPECT = {
    SYNC: ("77c9f013fda55911f6a2396dbd82b0b3", "2b197cbaa3844c61b9b29cd528e1b6ce0dba1bec8f59ca1b4f2fc5232620fe9f"),
    BASE_DAY: ("2129de4b1c12e0af88c2c40a63924a49", "107b01b58ff84e093f43822c143872082ec0e14b22bcb0e90d0dfa0ad465eb88"),
    ACLED: ("27ccf0b3d6604819a225faebfebe4557", "ae5d61733e47ad28ea617cf55dca4e6c23e7689850768315379547b044c5c395"),
    ENERGY: ("f59d1d0e4fb4077bbcc8c36f2c33872a", "5da107713df65844dcc507ff9f9f5fbfd30baa35564e5c8cb6fc5e86a8041d2e"),
    AIRPORTS: ("b01e0d0c461f84c314ad4d570af7819d", "31fb1ed717d1730e487449cebe021bc03b8876c1d5b252af73493d133dbc4772"),
    UKR: ("01e0a550e5d898e64e85c6fdf6839b84", "eefb4b999d170b44db58a6509a6fde405a57ca4f461a033bb5449ccd69e81df6"),
    BREAKS: ("3c5d4b0a552edf26c45a3128d2879c51", "084acb0789955dc5394e20fc56e6b47eabb898349daf718764389c7039fcc501"),
}
FILES = {
    "multibreak.json": "f186cc37dd92f90cbce9ae20f06159b7",
    "power_sim.json": "3e46b7061409b15f515511b4804bc6ce",
    "PREREGISTRATION.md": "a014e7583ae0f719eee7aab32cd7a45b",
    "exploration.csv": "44639952b427d979e9ef25510a1f8070",
}
fails = []


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + (("  [" + detail + "]") if detail else ""))
    if not cond:
        fails.append(name)


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    print("== T41 selfcheck ==")
    for p, (em, es) in EXPECT.items():
        check("md5 %s" % p.name, md5(p) == em, md5(p))
        check("sha256 %s" % p.name, sha(p) == es, sha(p))
    for name, em in FILES.items():
        p = TASKDIR / name
        check("exists %s" % name, p.exists())
        if p.exists():
            check("md5 %s" % name, md5(p) == em, md5(p))

    mb = json.load(open(TASKDIR / "multibreak.json", encoding="utf-8"))
    check("sync n=203 complete weeks", mb["input"]["sync_weekly"]["n"] == 203,
          str(mb["input"]["sync_weekly"]["n"]))
    check("partial week dropped = 2026W048", mb["input"]["sync_weekly"]["dropped_partial"] == ["2026W048"])
    check("sum=17247", mb["input"]["sync_weekly"]["sum"] == 17247.0, str(mb["input"]["sync_weekly"]["sum"]))
    for kind, reps in (("G", 500), ("P", 1000)):
        r = mb["models"][kind]
        check("%s selected K=3 (boundary flagged)" % kind,
              r["selected_k"] == 3 and r["bic_min_at_boundary"] is True)
        check("%s BIC table monotone decreasing" % kind,
              all(r["table"][i]["bic"] > r["table"][i + 1]["bic"] for i in range(3)))
        check("%s bootstrap reps=%d" % (kind, reps), r["bootstrap"]["reps"] == reps)
        share = sum(r["bootstrap"]["k_share"].values())
        check("%s bootstrap K shares sum=1" % kind, abs(share - 1.0) < 1e-9, "%.6f" % share)
        for k, arr in r["marginal_by_k"].items():
            s = sum(arr["p"])
            check("%s marginal K=%s sums to K" % (kind, k), abs(s - int(k)) < 1e-6, "%.9f" % s)
    comp = mb["priors_comparison"]
    check("2024-08 Gaussian nearest W31 dist 1", comp["2024-08"]["G"]["nearest_break"] == "2024W031"
          and comp["2024-08"]["G"]["distance_weeks"] == 1)
    check("2026-W23 Gaussian exact", comp["2026-W23"]["G"]["nearest_break"] == "2026W023"
          and comp["2026-W23"]["G"]["distance_weeks"] == 0)
    check("2024-08 Poisson exact W32", comp["2024-08"]["P"]["nearest_break"] == "2024W032"
          and comp["2024-08"]["P"]["distance_weeks"] == 0)
    check("2026-W23 Poisson W20 (3 wk early)", comp["2026-W23"]["P"]["nearest_break"] == "2026W020"
          and comp["2026-W23"]["P"]["distance_weeks"] == 3)
    check("G boot W23 share_exact > 0.9", comp["2026-W23"]["G"]["share_exact_boot"] > 0.9)

    ps = json.load(open(TASKDIR / "power_sim.json", encoding="utf-8"))
    check("registration date 2026-11-28", ps["registration_date"] == "2026-11-28")
    check("5 hypotheses (H1+S1..S4)", len(ps["hypotheses"]) == 5)
    h1 = [h for h in ps["hypotheses"] if h["id"] == "H1"][0]
    check("H1 X=0.9%", h1["x_rel_pct"] == 0.9, str(h1["x_rel_pct"]))
    check("H1 null share >= X ~5%", 0.03 <= h1["null_share_ge_X"] <= 0.06, "%.3f" % h1["null_share_ge_X"])
    check("H1 power d=0.20=0.667", abs(h1["power"]["0.20"]["share_ge_X"] - 0.6666666666666666) < 1e-9)
    check("H1 power d=0.10=0.067", abs(h1["power"]["0.10"]["share_ge_X"] - 0.06666666666666667) < 1e-9)
    check("path seeds", ps["design"]["null_simulation"]["seed"] == 20261128 and
          ps["design"]["conditional_power"]["seed"] == 20261129)

    pre = (TASKDIR / "PREREGISTRATION.md").read_text(encoding="utf-8")
    check("prereg contains X=0.9", "X = 0.9" in pre)
    check("prereg contains power_sim MD5", FILES["power_sim.json"] in pre)
    check("prereg date", "2026-11-28" in pre)
    check("prereg Holm", "Holm" in pre)
    check("prereg 'only data after'", "только на данных" in pre)

    rows = list(csv.DictReader(open(TASKDIR / "exploration.csv", encoding="utf-8-sig"), delimiter=";"))
    check("exploration rows=104", len(rows) == 104, str(len(rows)))
    check("all rows exploratory", all(r["status"] == "exploratory_not_confirmatory" for r in rows))
    agg = [r for r in rows if r["indicator"] == "acled" and r["h"] == "4" and r["spec"] == "growth_avg8"][0]
    check("ACLED h=4 coef=-0.0932", agg["coef"] == "-0.0932", agg["coef"])
    check("ACLED h=4 z=-3.66", agg["z"] == "-3.66", agg["z"])
    check("ACLED h=4 p_boot=0.005", agg["p_boot"] == "0.005", agg["p_boot"])
    pw = [r for r in rows if r["spec"] == "growth_avg8_preregwindow"][0]
    check("prereg-window historical dLS=-1.21", pw["delta_logscore_rel_pct"] == "-1.21", pw["delta_logscore_rel_pct"])
    lvl = [r for r in rows if r["spec"] == "level_lags8_preregwindow"][0]
    check("level-lag historical dLS=-11.98", lvl["delta_logscore_rel_pct"] == "-11.98", lvl["delta_logscore_rel_pct"])

    # порядок: power_sim < prereg < exploration
    import datetime as dt
    t_ps = (TASKDIR / "power_sim.json").stat().st_mtime
    t_pre = (TASKDIR / "PREREGISTRATION.md").stat().st_mtime
    t_exp = (TASKDIR / "exploration.csv").stat().st_mtime
    check("order power_sim < prereg < exploration", t_ps < t_pre < t_exp,
          "%s <%s <%s" % (dt.datetime.fromtimestamp(t_ps).strftime("%H:%M:%S"),
                          dt.datetime.fromtimestamp(t_pre).strftime("%H:%M:%S"),
                          dt.datetime.fromtimestamp(t_exp).strftime("%H:%M:%S")))

    print("== %d failures ==" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
