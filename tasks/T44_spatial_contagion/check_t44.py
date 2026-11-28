# -*- coding: utf-8 -*-
"""T44 — независимая самопроверка ключевых цифр (другой код, не импорт основного).

1) итоги по base2_day; 2) доли приграничных; 3) активные территории;
4) средние корреляции соседей/не-соседей — через np.corrcoef по парам;
5) коэффициент логистики — другой старт + контроль градиента.
Пишет check_report.txt.
"""
import csv, json, os, math, collections
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(BASE, "..", ".."))
DAY = os.path.join(PROJ, "work", "index2", "base2_day.csv")
res = json.load(open(os.path.join(BASE, "contagion_results.json"), encoding="utf-8"))
o = []
ok = []


def p(*a):
    o.append(" ".join(str(x) for x in a))


def chk(name, a, b, tol=1e-6):
    good = abs(float(a) - float(b)) <= tol
    ok.append(good)
    p("%-52s %s  %.8f vs %.8f" % (name, "OK " if good else "FAIL", a, b))


# --- 1. counts
rows = list(csv.DictReader(open(DAY, encoding="utf-8-sig"), delimiter=";"))
tot = collections.Counter()
for r in rows:
    tot[r["territory"]] += int(r["events"])
chk("events total", sum(tot.values()), res["data"]["events_total"], 0)
chk("n territories", len(tot), res["data"]["n_territories"], 0)
per = res["data"]["per_territory_events"]
chk("Belgorod events", tot["Белгородская область"], per["Белгородская область"], 0)

# --- 2. border share 2026 by direct filter (ISO-год, как в основном скрипте)
A5 = ["Белгородская область", "Курская область", "Брянская область",
      "Ростовская область", "Воронежская область"]


def iso_y(ds):
    return datetime.date.fromisoformat(ds).isocalendar()[0]


import datetime
y26 = sum(int(r["events"]) for r in rows if iso_y(r["date"]) == 2026)
b26 = sum(int(r["events"]) for r in rows if iso_y(r["date"]) == 2026 and r["territory"] in A5)
sy = {x["year"]: x for x in res["structure"]["by_year"]}
chk("2026 events (ISO year)", y26, sy[2026]["events"], 0)
chk("2026 border share A", b26 / y26, sy[2026]["border_share_A"], 1e-9)

# --- 3. weekly panel rebuild (independent of main script)
terr = sorted(tot)
weeks = {}
d0 = datetime.date(2023, 1, 2)
d1 = datetime.date(2026, 11, 27)
cur = d0
wlist = []
while cur <= d1:
    wlist.append(cur)
    cur += datetime.timedelta(days=7)
widx = {w.isoformat(): i for i, w in enumerate(wlist)}
C = np.zeros((len(wlist), len(terr)))
for r in rows:
    d = datetime.date.fromisoformat(r["date"])
    mon = d - datetime.timedelta(days=d.weekday())
    C[widx[mon.isoformat()], terr.index(r["territory"])] += int(r["events"])
chk("weeks", len(wlist), res["data"]["n_weeks"], 0)
chk("panel total", C.sum(), res["data"]["events_total"], 0)
act = (C >= 1).sum(axis=1)
chk("mean active/week", act.mean(), res["structure"]["active_territories_by_week"]["n_active_mean"], 1e-9)
chk("last13 mean active", act[-13:].mean(),
    res["structure"]["active_territories_by_week"]["n_active_last13_mean"], 1e-9)

# --- 4. correlation by np.corrcoef (independent path)
EXCL = {"Севастополь", "Северный Кавказ (несколько субъектов)"}
nodes = [t for t in terr if t not in EXCL]
nidx = [terr.index(t) for t in nodes]
Yd = C[:, nidx] - C[:, nidx].mean(axis=1, keepdims=True)
adj = list(csv.reader(open(os.path.join(BASE, "adjacency.csv"), encoding="utf-8"), delimiter=";"))
hdr = adj[0][1:]
M = np.array([[int(v) for v in r[1:]] for r in adj[1:]])
pos = {t: i for i, t in enumerate(hdr)}
Asub = M[np.ix_([pos[t] for t in nodes], [pos[t] for t in nodes])]

for lag in (0, 1):
    n = Yd.shape[0]
    nbr, non = [], []
    for a in range(len(nodes)):
        for b in range(a + 1, len(nodes)):
            if lag == 0:
                x, y = Yd[:, a], Yd[:, b]
                r = float(np.corrcoef(x, y)[0, 1])
            else:
                # симметризация: среднее corr(a_t,b_{t-k}) и corr(b_t,a_{t-k})
                r1 = float(np.corrcoef(Yd[lag:, a], Yd[:n - lag, b])[0, 1])
                r2 = float(np.corrcoef(Yd[lag:, b], Yd[:n - lag, a])[0, 1])
                r = 0.5 * (r1 + r2)
            (nbr if Asub[a, b] else non).append(r)
    rep = res["contagion"]["lags"][lag]
    chk("lag%d mean r neighbor (np.corrcoef)" % lag, np.mean(nbr), rep["r_neighbor"], 1e-6)
    chk("lag%d mean r non-neighbor" % lag, np.mean(non), rep["r_non"], 1e-6)
    p("   n_pairs: nbr=%d non=%d (JSON %d/%d)" % (len(nbr), len(non),
                                                  rep["n_neighbor_pairs"], rep["n_non_pairs"]))

# --- 5. логистика: другой старт, контроль градиента
panel = res["activation"]["primary_week_fe"]
# восстановить панель независимо
Apos = {t: i for i, t in enumerate(nodes)}
rows_p = []
for t in range(1, len(wlist)):
    a_prev = (C[t - 1, nidx] >= 1).astype(float)
    nb = a_prev @ Asub.T
    for i in range(len(nodes)):
        rows_p.append((t, i, 1.0 if C[t, nidx[i]] >= 1 else 0.0,
                       1.0 if C[t - 1, nidx[i]] >= 1 else 0.0,
                       1.0 if nb[i] > 0 else 0.0))
byw = collections.defaultdict(list)
for r in rows_p:
    byw[r[0]].append(r[2])
keep = sorted(w for w, v in byw.items() if 0 < sum(v) < len(v))
kset = set(keep)
recs = [r for r in rows_p if r[0] in kset]
cols = []
for w in keep[1:]:
    cols.append(np.array([1.0 if r[0] == w else 0.0 for r in recs]))
cols.append(np.array([r[3] for r in recs]))
cols.append(np.array([r[4] for r in recs]))
X = np.column_stack(cols)
y = np.array([r[2] for r in recs])
beta = np.full(X.shape[1], 0.05)
for it in range(300):
    pr = 1 / (1 + np.exp(-np.clip(X @ beta, -30, 30)))
    w = np.maximum(pr * (1 - pr), 1e-12)
    g = X.T @ (y - pr)
    H = (X.T * w) @ X
    H.flat[:: X.shape[1] + 1] += 1e-9
    beta = beta + np.linalg.solve(H, g)
    if np.max(np.abs(g)) < 1e-9:
        break
pr = 1 / (1 + np.exp(-np.clip(X @ beta, -30, 30)))
gn = float(np.max(np.abs(X.T @ (y - pr))))
p("logit: iters=%d, max|grad|=%.3e" % (it + 1, gn))
chk("logit nbr beta (other init)", beta[-1], panel["coef"]["nbr"]["beta"], 1e-6)
chk("logit own beta (other init)", beta[-2], panel["coef"]["own"]["beta"], 1e-6)
chk("logit n_obs", len(recs), panel["n_obs"], 0)
chk("logit n_weeks", len(keep), panel["n_weeks_used"], 0)

p("")
p("ИТОГ: %d/%d проверок OK" % (sum(ok), len(ok)))
open(os.path.join(BASE, "check_report.txt"), "w", encoding="utf-8").write("\n".join(o) + "\n")
print("checks %d/%d" % (sum(ok), len(ok)))
