# -*- coding: utf-8 -*-
"""T44 — география как контаминация (смежность, contagion, активация).

Входы read-only:
  work/index2/base2_day.csv      (sha256 107b01b5…)
  work/index2/base2_week.csv     (типы событий, для робастности alert-only)
  work/index2/sync_weekly.csv    (агрегат БПЛА+ракетная, сверка)
Выход — только в каталог этого задания.

Запуск: python -I t44_contagion.py
"""
import csv, json, math, os, datetime, collections, sys, hashlib
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(BASE, "..", ".."))
DAY = os.path.join(PROJ, "work", "index2", "base2_day.csv")
WEEKF = os.path.join(PROJ, "work", "index2", "base2_week.csv")
SYNC = os.path.join(PROJ, "work", "index2", "sync_weekly.csv")
TERRITORIES = os.path.abspath(os.path.join(PROJ, "..", "..", "tdlib", "territories.py"))

PINS = {
    DAY: "107b01b58ff84e093f43822c143872082ec0e14b22bcb0e90d0dfa0ad465eb88",
    WEEKF: "18a1f4fe356215a12f90c72ca74cf70a6695fa097b665b9112645f507e0da56a",
    SYNC: "2b197cbaa3844c61b9b29cd528e1b6ce0dba1bec8f59ca1b4f2fc5232620fe9f",
    TERRITORIES: "888913b50f96e5c073ce5573eaf0d308a2bddfed9817fab0b310492c214af818",
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

SEED = 20261128
RNG = np.random.default_rng(SEED)
LOG = []


def log(msg):
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    line = "[%s] %s" % (ts, msg)
    LOG.append(line)
    print(line.encode("ascii", "replace").decode("ascii"))


# ---------------------------------------------------------------- смежность
# Сухопутные границы субъектов РФ (ручной список по карте административных
# границ; НЕ сверялся с официальным реестром — см. REPORT, «не проверено»).
# Ключи/значения — имена субъектов; в матрицу попадают только те, что есть
# среди 36 территорий входа.
NEIGHBORS_LAND = {
    "Алтайский край": ["Новосибирская область", "Кемеровская область", "Республика Алтай"],
    "Белгородская область": ["Курская область", "Воронежская область"],
    "Брянская область": ["Калужская область", "Орловская область", "Смоленская область"],
    "Волгоградская область": ["Воронежская область", "Ростовская область", "Саратовская область",
                              "Астраханская область", "Республика Калмыкия"],
    "Воронежская область": ["Белгородская область", "Курская область", "Тамбовская область",
                            "Саратовская область", "Волгоградская область", "Ростовская область",
                            "Липецкая область"],
    "Кабардино-Балкарская Республика": ["Ставропольский край", "Республика Северная Осетия",
                                        "Республика Ингушетия", "Карачаево-Черкесская Республика"],
    "Калининградская область": [],
    "Калужская область": ["Тульская область", "Московская область", "Брянская область",
                          "Орловская область", "Смоленская область"],
    "Краснодарский край": ["Ростовская область", "Ставропольский край", "Республика Адыгея",
                           "Карачаево-Черкесская Республика"],
    "Крым и Севастополь": [],
    "Курская область": ["Белгородская область", "Воронежская область", "Орловская область"],
    "Москва": ["Московская область"],
    "Московская область": ["Москва", "Тульская область", "Калужская область", "Рязанская область",
                           "Смоленская область", "Тверская область", "Ярославская область",
                           "Владимирская область"],
    "Мурманская область": [],
    "Нижегородская область": ["Рязанская область", "Владимирская область", "Ивановская область",
                              "Костромская область", "Кировская область", "Республика Марий Эл",
                              "Чувашская Республика", "Республика Мордовия"],
    "Новгородская область": ["Ленинградская область", "Псковская область", "Тверская область",
                             "Вологодская область"],
    "Новосибирская область": ["Алтайский край", "Кемеровская область", "Томская область",
                              "Омская область"],
    "Оренбургская область": ["Челябинская область", "Республика Башкортостан", "Республика Татарстан",
                             "Самарская область", "Курганская область"],
    "Орловская область": ["Брянская область", "Калужская область", "Тульская область",
                          "Курская область", "Липецкая область"],
    "Республика Башкортостан": ["Челябинская область", "Оренбургская область", "Республика Татарстан",
                                "Пермский край", "Свердловская область", "Удмуртская Республика"],
    "Республика Дагестан": ["Ставропольский край", "Чеченская Республика", "Республика Калмыкия"],
    "Республика Коми": ["Архангельская область", "Кировская область", "Пермский край",
                        "Свердловская область", "Тюменская область",
                        "Ханты-Мансийский автономный округ", "Ямало-Ненецкий автономный округ"],
    "Республика Саха (Якутия)": ["Красноярский край", "Иркутская область", "Забайкальский край",
                                 "Амурская область", "Хабаровский край", "Магаданская область",
                                 "Чукотский автономный округ"],
    "Республика Татарстан": ["Самарская область", "Республика Башкортостан", "Оренбургская область",
                             "Ульяновская область", "Кировская область", "Удмуртская Республика",
                             "Республика Марий Эл", "Чувашская Республика"],
    "Ростовская область": ["Воронежская область", "Волгоградская область", "Краснодарский край",
                           "Ставропольский край"],
    "Рязанская область": ["Московская область", "Тульская область", "Нижегородская область",
                          "Тамбовская область", "Владимирская область", "Ивановская область",
                          "Пензенская область", "Липецкая область", "Республика Мордовия"],
    "Самарская область": ["Республика Татарстан", "Оренбургская область", "Саратовская область",
                          "Ульяновская область"],
    "Санкт-Петербург": ["Ленинградская область"],
    "Саратовская область": ["Воронежская область", "Волгоградская область", "Тамбовская область",
                            "Самарская область", "Пензенская область", "Ульяновская область"],
    "Севастополь": [],
    "Северный Кавказ (несколько субъектов)": [],
    "Ставропольский край": ["Краснодарский край", "Ростовская область", "Республика Дагестан",
                            "Чеченская Республика", "Кабардино-Балкарская Республика",
                            "Республика Калмыкия", "Республика Северная Осетия",
                            "Карачаево-Черкесская Республика"],
    "Тамбовская область": ["Воронежская область", "Рязанская область", "Саратовская область",
                           "Липецкая область", "Пензенская область"],
    "Тульская область": ["Калужская область", "Московская область", "Рязанская область",
                         "Орловская область", "Липецкая область"],
    "Челябинская область": ["Оренбургская область", "Республика Башкортостан", "Курганская область",
                            "Свердловская область"],
    "Чеченская Республика": ["Ставропольский край", "Республика Дагестан",
                             "Республика Северная Осетия", "Республика Ингушетия"],
}

# Внешние границы (для документации; в матрицу не входят)
EXTERNAL = {
    "Белгородская область": "Украина (Харьковская, Луганская обл.)",
    "Курская область": "Украина (Сумская обл.)",
    "Брянская область": "Украина (Черниговская, Сумская обл.), Беларусь (Гомельская обл.)",
    "Воронежская область": "Украина (Луганская обл.)",
    "Ростовская область": "Украина (Донецкая, Луганская обл.)",
    "Крым и Севастополь": "Украина (де-факто линия соприкосновения)",
    "Калининградская область": "Литва, Польша",
    "Мурманская область": "Финляндия, Норвегия",
    "Республика Дагестан": "Азербайджан, Грузия",
    "Республика Саха (Якутия)": "—",
    "Алтайский край": "Казахстан",
    "Волгоградская область": "Казахстан",
    "Оренбургская область": "Казахстан",
    "Челябинская область": "Казахстан",
    "Новосибирская область": "Казахстан",
    "Саратовская область": "Казахстан",
}

# Не сухопутные / вложенные связи — отдельным флагом, в основную матрицу НЕ входят
EXTRA_LINKS = [
    ("Краснодарский край", "Крым и Севастополь", "sea_bridge",
     "Керченский мост / переправа — не сухопутная граница"),
    ("Севастополь", "Крым и Севастополь", "containment",
     "Севастополь — город в составе Крыма; вложенность, не граница"),
]

# Спорные сухопутные пары (флаг, но в основной матрице остаются)
UNCERTAIN = {
    ("Оренбургская область", "Республика Татарстан"):
        "короткий участок границы; в разных источниках списки соседей расходятся",
}

BORDER_TIER_A = ["Белгородская область", "Курская область", "Брянская область",
                 "Ростовская область", "Воронежская область"]
BORDER_TIER_B = ["Крым и Севастополь"]

REGION = {
    "Белгородская область": "Юго-Запад", "Курская область": "Юго-Запад",
    "Брянская область": "Юго-Запад", "Воронежская область": "Юго-Запад",
    "Ростовская область": "Юг", "Крым и Севастополь": "Юг", "Краснодарский край": "Юг",
    "Волгоградская область": "Юг", "Ставропольский край": "Кавказ",
    "Кабардино-Балкарская Республика": "Кавказ", "Республика Дагестан": "Кавказ",
    "Чеченская Республика": "Кавказ", "Северный Кавказ (несколько субъектов)": "Кавказ",
    "Москва": "Центр", "Московская область": "Центр", "Калужская область": "Центр",
    "Тульская область": "Центр", "Орловская область": "Центр", "Рязанская область": "Центр",
    "Тамбовская область": "Центр", "Нижегородская область": "Центр",
    "Самарская область": "Поволжье", "Саратовская область": "Поволжье",
    "Республика Татарстан": "Поволжье", "Республика Башкортостан": "Поволжье",
    "Оренбургская область": "Поволжье", "Челябинская область": "Урал",
    "Мурманская область": "Север", "Республика Коми": "Север", "Санкт-Петербург": "Северо-Запад",
    "Новгородская область": "Северо-Запад", "Калининградская область": "Северо-Запад",
    "Алтайский край": "Сибирь", "Новосибирская область": "Сибирь",
    "Республика Саха (Якутия)": "Восток", "Севастополь": "Юг",
}

# Узлы, исключаемые из анализа (в матрице 36x36 остаются)
EXCLUDE_NODES = {
    "Севастополь": "нулевая дисперсия (0 событий за весь период); дубль строки Крыма",
    "Северный Кавказ (несколько субъектов)": "бакет «несколько субъектов» — граница не определена",
}
NOTE_NODES = {
    "Крым и Севастополь": "агрегат двух субъектов (Республика Крым + Севастополь), географически единый полуостров",
}


# ---------------------------------------------------------------- данные
def iso_week(d):
    y, w, _ = d.isocalendar()
    return "%dW%03d" % (y, w)


def load_day():
    rows = list(csv.DictReader(open(DAY, encoding="utf-8-sig"), delimiter=";"))
    terr = sorted({r["territory"] for r in rows})
    tot = collections.Counter()
    cells = collections.Counter()
    for r in rows:
        tot[r["territory"]] += int(r["events"])
        cells[(r["date"], r["territory"])] += int(r["events"])
    dmin = min(r["date"] for r in rows)
    dmax = max(r["date"] for r in rows)
    d0 = datetime.date.fromisoformat(dmin)
    d0 = d0 - datetime.timedelta(days=d0.weekday())          # понедельник
    d1 = datetime.date.fromisoformat(dmax)
    d1 = d1 - datetime.timedelta(days=d1.weekday())
    weeks = []
    cur = d0
    while cur <= d1:
        weeks.append(cur)
        cur += datetime.timedelta(days=7)
    widx = {w.isoformat(): i for i, w in enumerate(weeks)}
    C = np.zeros((len(weeks), len(terr)), dtype=float)
    for (ds, t), v in cells.items():
        d = datetime.date.fromisoformat(ds)
        mon = d - datetime.timedelta(days=d.weekday())
        C[widx[mon.isoformat()], terr.index(t)] += v
    return rows, terr, weeks, C, tot, dmin, dmax


def load_alert_only(terr, weeks):
    """Недельные counts только БПЛА+ракетная (типы из base2_week.csv)."""
    rows = list(csv.DictReader(open(WEEKF, encoding="utf-8-sig"), delimiter=";"))
    types = collections.Counter()
    for r in rows:
        types[r["type"]] += int(r["events"])
    keep = {t for t, v in types.items() if v > 500}   # два массовых класса
    widx = {iso_week(w): i for i, w in enumerate(weeks)}
    C = np.zeros((len(weeks), len(terr)), dtype=float)
    for r in rows:
        if r["type"] in keep and r["territory"] in terr and r["week"] in widx:
            C[widx[r["week"]], terr.index(r["territory"])] += int(r["events"])
    return C, types, sorted(keep)


# ---------------------------------------------------------------- смежность
def build_adjacency(terr):
    n = len(terr)
    idx = {t: i for i, t in enumerate(terr)}
    A = np.zeros((n, n), dtype=int)
    pairs = []
    for a, nbrs in NEIGHBORS_LAND.items():
        for b in nbrs:
            if b in idx and a in idx:
                i, j = idx[a], idx[b]
                if A[i, j] == 0:
                    A[i, j] = A[j, i] = 1
                    flag = ""
                    key = tuple(sorted((a, b)))
                    for k in UNCERTAIN:
                        if tuple(sorted(k)) == key:
                            flag = "uncertain"
                    pairs.append({"a": a, "b": b, "relation": "land_border", "flag": flag})
    for a, b, rel, note in EXTRA_LINKS:
        if a in idx and b in idx:
            pairs.append({"a": a, "b": b, "relation": rel, "flag": rel, "note": note})
    pairs.sort(key=lambda p: (p["a"], p["b"]))
    return A, pairs, idx


def bfs_dist(A, idx, nodes):
    n = len(nodes)
    D = np.full((n, n), 99, dtype=int)
    for s in range(n):
        D[s, s] = 0
        frontier = [s]
        d = 0
        while frontier:
            d += 1
            nxt = []
            for u in frontier:
                for v in range(n):
                    if A[nodes[u], nodes[v]] and D[s, v] == 99:
                        D[s, v] = d
                        nxt.append(v)
            frontier = nxt
    return D


# ---------------------------------------------------------------- contagion
def corr_lag(Y, k):
    """Матрица Pearson corr(y_i,t ; y_j,t-k) по перекрытию, симметризованная,
    диагональ NaN. Центрирование/нормировка — внутри перекрывающегося окна."""
    n = Y.shape[0]
    A = Y[k:, :].astype(float).copy()
    B = Y[:n - k, :].astype(float).copy()
    A -= A.mean(axis=0, keepdims=True)
    B -= B.mean(axis=0, keepdims=True)
    sa = A.std(axis=0, ddof=0)
    sb = B.std(axis=0, ddof=0)
    A /= np.where(sa > 0, sa, np.nan)
    B /= np.where(sb > 0, sb, np.nan)
    Ck = (A.T @ B) / (n - k)
    Ck = 0.5 * (Ck + Ck.T)
    np.fill_diagonal(Ck, np.nan)
    return Ck


def pair_diff(Ck, adj_sub, iu):
    a = adj_sub[iu].astype(bool)
    c = Ck[iu]
    ok = ~np.isnan(c)
    a, c = a[ok], c[ok]
    return float(c[a].mean()), float(c[~a].mean()), float(c[a].mean() - c[~a].mean()), int(a.sum()), int((~a).sum())


def perm_diff(Ck, adj_sub, iu, n_perm=5000):
    a0 = adj_sub[iu].astype(bool)
    c = Ck[iu]
    ok = ~np.isnan(c)
    a0, c = a0[ok], c[ok]
    obs = c[a0].mean() - c[~a0].mean()
    m = adj_sub.shape[0]
    dist = np.empty(n_perm)
    ge = 0
    for b in range(n_perm):
        p = RNG.permutation(m)
        ap = adj_sub[np.ix_(p, p)][iu][ok].astype(bool)
        d = c[ap].mean() - c[~ap].mean()
        dist[b] = d
        if d >= obs:
            ge += 1
    return float(obs), float((1 + ge) / (1 + n_perm)), float(dist.mean()), float(dist.std(ddof=1)), dist


def perm_diff_dist(Ck, D, iu, n_perm=2000):
    """Статистика mean(d=1) - mean(d>=2, связные) с перестановкой меток.
    Перестановка меток = перестановка строк/столбцов D (граф изоморфен)."""
    c = Ck[iu]
    d0 = D[iu]
    obs = c[d0 == 1].mean() - c[(d0 >= 2) & (d0 < 99)].mean()
    m = D.shape[0]
    dist = np.empty(n_perm)
    ge = 0
    for b in range(n_perm):
        p = RNG.permutation(m)
        dp = D[np.ix_(p, p)][iu]
        a = dp == 1
        bb = (dp >= 2) & (dp < 99)
        d = c[a].mean() - c[bb].mean()
        dist[b] = d
        if d >= obs:
            ge += 1
    return float(obs), float((1 + ge) / (1 + n_perm)), float(dist.mean()), float(dist.std(ddof=1))


def demean_week(C):
    return C - C.mean(axis=1, keepdims=True)


def standardize(Y):
    sd = Y.std(axis=0, ddof=1)
    sd = np.where(sd > 0, sd, np.nan)
    return Y / sd


def prewhiten(Y):
    """AR(1) по каждому узлу (без свободного члена): остатки, первая строка отброшена."""
    n = Y.shape[0]
    Z = np.zeros((n - 1, Y.shape[1]))
    for j in range(Y.shape[1]):
        y = Y[:, j]
        num = float(y[1:] @ y[:-1])
        den = float(y[:-1] @ y[:-1])
        phi = num / den if den > 0 else 0.0
        Z[:, j] = y[1:] - phi * y[:-1]
    return Z


# ---------------------------------------------------------------- логистика
def deviance(y, p):
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-2.0 * np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit_logit(X, y, beta0=None, max_iter=200, tol=1e-9):
    n, k = X.shape
    beta = np.zeros(k) if beta0 is None else beta0.copy()
    dev_old = None
    it_used = 0
    for it in range(max_iter):
        it_used = it + 1
        eta = np.clip(X @ beta, -30, 30)
        pr = 1.0 / (1.0 + np.exp(-eta))
        w = np.maximum(pr * (1 - pr), 1e-10)
        g = X.T @ (y - pr)
        H = (X.T * w) @ X
        H.flat[:: k + 1] += 1e-9
        try:
            delta = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            delta = np.linalg.lstsq(H, g, rcond=None)[0]
        dev0 = deviance(y, pr)
        step = 1.0
        for _ in range(40):
            bnew = beta + step * delta
            pr2 = 1.0 / (1.0 + np.exp(-np.clip(X @ bnew, -30, 30)))
            if deviance(y, pr2) <= dev0 + 1e-10:
                break
            step *= 0.5
        beta = beta + step * delta
        dev_new = deviance(y, 1.0 / (1.0 + np.exp(-np.clip(X @ beta, -30, 30))))
        if dev_old is not None and abs(dev_old - dev_new) < tol * (1 + abs(dev_new)):
            break
        if np.max(np.abs(step * delta)) < tol:
            break
        dev_old = dev_new
    eta = np.clip(X @ beta, -30, 30)
    pr = 1.0 / (1.0 + np.exp(-eta))
    w = np.maximum(pr * (1 - pr), 1e-10)
    H = (X.T * w) @ X
    H.flat[:: k + 1] += 1e-9
    cov_model = np.linalg.pinv(H)
    return beta, cov_model, pr, it_used, deviance(y, pr)


def cluster_robust_cov(X, y, pr, cov_model, groups):
    """Sandwich, кластеры = территории."""
    n, k = X.shape
    u = y - pr
    meat = np.zeros((k, k))
    for g in np.unique(groups):
        m = groups == g
        s = X[m].T @ u[m]
        meat += np.outer(s, s)
    return cov_model @ meat @ cov_model


def build_panel(C, terr, nodes, adj):
    """Панель территория x неделя: (t, i, active, own_lag, nbr_any, nbr_share, deg, raw)."""
    idx = [terr.index(t) for t in nodes]
    sub = C[:, idx]                                  # недели x узлы
    A = adj[np.ix_(idx, idx)]
    nW, nN = sub.shape
    act = (sub >= 1).astype(float)
    deg = A.sum(axis=1)
    rows = []
    for t in range(1, nW):
        nbr_active = act[t - 1] @ A.T                 # для каждого i: сколько соседей активно
        nbr_any = (nbr_active > 0).astype(float)
        nbr_share = np.where(deg > 0, nbr_active / np.maximum(deg, 1), 0.0)
        for i in range(nN):
            rows.append((t, i, act[t, i], act[t - 1, i], nbr_any[i], nbr_share[i],
                         int(deg[i]), sub[t, i]))
    return rows, sub


def fit_activation(rows, nN, extra_terr_fe=False, use_share=False, thr=1.0,
                   nbr_override=None):
    """Логистическая активация. nbr_override: dict {(t,i): 0/1} — для плацебо."""
    recs = list(rows)
    # недели с постоянным исходом выкидываем (не идентифицируют наклон)
    byw = collections.defaultdict(list)
    for r in recs:
        byw[r[0]].append(r[7] >= thr)
    keep_weeks = sorted(w for w, v in byw.items() if 0 < sum(v) < len(v))
    kset = set(keep_weeks)
    recs = [r for r in recs if r[0] in kset]
    if not recs:
        return None
    cols, names = [], []
    # недельные дамми (первая неделя — база)
    for w in keep_weeks[1:]:
        cols.append(np.array([1.0 if r[0] == w else 0.0 for r in recs]))
        names.append("week_%d" % w)
    own = np.array([r[3] for r in recs])
    if nbr_override is None:
        nbr = np.array([r[5] if use_share else r[4] for r in recs])
    else:
        nbr = np.array([float(nbr_override[(r[0], r[1])]) for r in recs])
    y = np.array([1.0 if r[7] >= thr else 0.0 for r in recs])
    if extra_terr_fe:
        terrs = sorted({r[1] for r in recs})
        for tt in terrs[1:]:
            cols.append(np.array([1.0 if r[1] == tt else 0.0 for r in recs]))
            names.append("terr_%d" % tt)
    cols.append(own); names.append("own_lag")
    cols.append(nbr); names.append("nbr_share" if use_share else "nbr_lag")
    X = np.column_stack(cols)
    groups = np.array([r[1] for r in recs])
    beta, covm, pr, its, dev = fit_logit(X, y)
    covc = cluster_robust_cov(X, y, pr, covm, groups)
    j = names.index("nbr_share" if use_share else "nbr_lag")
    jo = names.index("own_lag")
    out = {
        "n_obs": int(len(recs)), "n_weeks_used": len(keep_weeks),
        "week_range": [keep_weeks[0], keep_weeks[-1]],
        "n_params": int(X.shape[1]), "iters": its, "deviance": dev,
        "max_abs_week_coef": float(np.max(np.abs(beta[:len(keep_weeks) - 1]))) if len(keep_weeks) > 1 else 0.0,
        "coef": {}, "base_rate": float(y.mean()),
    }
    for nm, jj in (("nbr", j), ("own", jo)):
        b = float(beta[jj]); se = float(math.sqrt(max(covc[jj, jj], 0)))
        sem = float(math.sqrt(max(covm[jj, jj], 0)))
        out["coef"][nm] = {"beta": b, "se_cluster": se, "se_model": sem,
                           "or": float(math.exp(b)),
                           "ci95_cluster": [float(math.exp(b - 1.96 * se)), float(math.exp(b + 1.96 * se))],
                           "z": b / se if se > 0 else None}
    out["_beta"] = beta
    out["_names"] = names
    out["_rows"] = recs
    return out


# ---------------------------------------------------------------- main
def main():
    log("T44 start")
    pin_check = {}
    for path, exp in PINS.items():
        act = sha256(path)
        pin_check[os.path.basename(path)] = {"expected": exp, "actual": act, "ok": act == exp}
        log("pin %s: %s" % (os.path.basename(path), "OK" if act == exp else "MISMATCH"))
    rows, terr, weeks, C, tot, dmin, dmax = load_day()
    nT, nW = len(terr), len(weeks)
    log("data: %d territories x %d weeks, %d events" % (nT, nW, int(C.sum())))

    A, pairs, idx = build_adjacency(terr)
    log("adjacency: %d land edges, %d documented links" % (int(A.sum() / 2), len(pairs)))

    # ---- наборы узлов
    zero_var = [t for t in terr if C[:, idx[t]].std() == 0]
    analysis_nodes = [t for t in terr if t not in EXCLUDE_NODES]
    log("analysis nodes: %d (excluded %d)" % (len(analysis_nodes), len(EXCLUDE_NODES)))

    nidx = [terr.index(t) for t in analysis_nodes]
    A_sub = A[np.ix_(nidx, nidx)]
    D = bfs_dist(A, idx, nidx)

    # ---- структура
    years = sorted({w.isocalendar()[0] for w in weeks})
    yr_events = collections.Counter()
    yr_border_a = collections.Counter()
    yr_border_ab = collections.Counter()
    for wi, w in enumerate(weeks):
        y = w.isocalendar()[0]
        for t in terr:
            v = C[wi, idx[t]]
            yr_events[y] += v
            if t in BORDER_TIER_A:
                yr_border_a[y] += v
            if t in BORDER_TIER_A or t in BORDER_TIER_B:
                yr_border_ab[y] += v
    struct_years = []
    for y in years:
        e = yr_events[y]
        struct_years.append({
            "year": y, "events": int(e),
            "border_share_A": float(yr_border_a[y] / e) if e else None,
            "border_share_AB": float(yr_border_ab[y] / e) if e else None,
        })
    n_active = (C >= 1).sum(axis=1).astype(int)
    # тренд числа активных территорий
    xw = np.arange(nW, dtype=float)
    b = np.polyfit(xw, n_active.astype(float), 1)
    resid = n_active - np.polyval(b, xw)
    s2 = float(resid @ resid / (nW - 2))
    se_b = math.sqrt(s2 / float(((xw - xw.mean()) ** 2).sum()))
    first13 = float(n_active[:13].mean()); last13 = float(n_active[-13:].mean())
    struct_week = {
        "n_weeks": nW,
        "n_active_mean": float(n_active.mean()),
        "n_active_min": int(n_active.min()), "n_active_max": int(n_active.max()),
        "n_active_first13_mean": first13, "n_active_last13_mean": last13,
        "slope_per_week": float(b[0]), "slope_per_year": float(b[0] * 52),
        "slope_se_per_week": se_b, "slope_t": float(b[0] / se_b),
        "by_year": [],
        "active_territories_total": int(((C >= 1).sum(axis=0) > 0).sum()),
    }
    for y in years:
        m = np.array([w.isocalendar()[0] == y for w in weeks])
        struct_week["by_year"].append({"year": y, "mean_active": float(n_active[m].mean())})

    # ---- contagion
    Y_raw = C[:, nidx]
    Y_dm = demean_week(Y_raw)
    Y = standardize(Y_dm)
    Yw = standardize(prewhiten(Y_dm))

    iu = np.triu_indices(len(nidx), 1)
    contagion = {"lags": [], "n_nodes": len(analysis_nodes),
                 "n_pairs_neighbor": int(A_sub[iu].sum()),
                 "n_pairs_non": int(len(iu[0]) - A_sub[iu].sum()),
                 "note_mean_corr_constraint": "после demean по неделе средняя парная корреляция ≈ -1/(N-1) по построению; значим только контраст"}
    for k in range(5):
        Ck = corr_lag(Y, k)
        rn, rnn, d, nn, nnn = pair_diff(Ck, A_sub, iu)
        obs, p, mdist, sdist, _ = perm_diff(Ck, A_sub, iu, n_perm=5000)
        contagion["lags"].append({
            "lag_weeks": k, "r_neighbor": rn, "r_non": rnn, "diff": d,
            "p_perm_one_sided": p, "perm_mean": mdist, "perm_sd": sdist,
            "n_neighbor_pairs": nn, "n_non_pairs": nnn,
            "z_vs_perm": (d - mdist) / sdist if sdist > 0 else None,
        })
        log("contagion lag %d: rN=%.4f rNN=%.4f diff=%+.4f p=%.4f" % (k, rn, rnn, d, p))

    # prewhitened lag-1
    Ck1 = corr_lag(Yw, 1)
    rn, rnn, d, nn, nnn = pair_diff(Ck1, A_sub, iu)
    obs, p, mdist, sdist, _ = perm_diff(Ck1, A_sub, iu, n_perm=5000)
    contagion["prewhitened_lag1"] = {"r_neighbor": rn, "r_non": rnn, "diff": d,
                                     "p_perm_one_sided": p, "perm_mean": mdist, "perm_sd": sdist}

    # --- контроль мультипликативного общего фактора: доли недельного итога.
    # Аддитивный demean не убирает общий фактор, если он мультипликативный
    # (уровень недели × территориальный профиль): средняя парная корреляция
    # остаётся >> 0. Доли недельного итога убирают его точно.
    tot_w = Y_raw.sum(axis=1, keepdims=True)
    Ysh_raw = np.where(tot_w > 0, Y_raw / np.maximum(tot_w, 1.0), 1.0 / Y_raw.shape[1])
    Ysh = standardize(Ysh_raw - Ysh_raw.mean(axis=1, keepdims=True))
    contagion["share_control"] = {
        "note": "доли недельного итога: мультипликативный общий фактор удалён точно. "
                "При однородных дисперсиях средняя парная корреляция была бы ≈ -1/(N-1) = %.4f; "
                "фактически выше из-за неоднородности дисперсий и нулевых недель — "
                "значим только контраст соседи/не-соседи" % (-1.0 / (len(analysis_nodes) - 1)),
        "lags": [],
    }
    for k in range(5):
        Ck = corr_lag(Ysh, k)
        rn, rnn, d, nn, nnn = pair_diff(Ck, A_sub, iu)
        obs, p, mdist, sdist, _ = perm_diff(Ck, A_sub, iu, n_perm=5000)
        contagion["share_control"]["lags"].append({
            "lag_weeks": k, "r_neighbor": rn, "r_non": rnn, "diff": d,
            "p_perm_one_sided": p, "perm_mean": mdist, "perm_sd": sdist,
            "n_neighbor_pairs": nn, "n_non_pairs": nnn,
            "z_vs_perm": (d - mdist) / sdist if sdist > 0 else None,
        })
        log("share lag %d: rN=%.4f rNN=%.4f diff=%+.4f p=%.4f" % (k, rn, rnn, d, p))

    # distance decay, lag 0 и 1
    Ck0 = corr_lag(Y, 0)
    Ck1 = corr_lag(Y, 1)
    decay = {}
    for name, Ck in (("lag0", Ck0), ("lag1", Ck1)):
        buckets = {"d1": [], "d2": [], "d3plus": [], "unreachable": []}
        for a in range(len(nidx)):
            for b2 in range(a + 1, len(nidx)):
                dd = D[a, b2]
                v = Ck[a, b2]
                if not np.isfinite(v):
                    continue
                if dd == 1:
                    buckets["d1"].append(v)
                elif dd == 2:
                    buckets["d2"].append(v)
                elif dd >= 3 and dd < 99:
                    buckets["d3plus"].append(v)
                else:
                    buckets["unreachable"].append(v)
        decay[name] = {k: ({"mean": float(np.mean(v)), "n": len(v)} if v else None)
                       for k, v in buckets.items()}
    contagion["distance_decay"] = decay

    # контраст «соседи vs связные не-соседи (d>=2)»: чище, чем против всех не-соседей,
    # потому что в группу «все не-соседи» попадают несвязные тонкие ряды
    cc = {}
    for name, Ck in (("lag0", Ck0), ("lag1", Ck1)):
        obs, p, mdist, sdist = perm_diff_dist(Ck, D, iu, n_perm=2000)
        cc[name] = {"diff_d1_vs_d2plus": obs, "p_perm_one_sided": p,
                    "perm_mean": mdist, "perm_sd": sdist}
        log("connected control %s: diff=%+.4f p=%.4f" % (name, obs, p))
    contagion["connected_control"] = cc

    # контроль на макрорегион
    reg = [REGION.get(t, "?") for t in analysis_nodes]
    regstats = {}
    for name, Ck in (("lag0", Ck0), ("lag1", Ck1)):
        same, cross = [], []
        for a in range(len(nidx)):
            for b2 in range(a + 1, len(nidx)):
                v = Ck[a, b2]
                if not np.isfinite(v):
                    continue
                (same if reg[a] == reg[b2] else cross).append(v)
        regstats[name] = {"within_region": float(np.mean(same)), "across_region": float(np.mean(cross)),
                          "n_within": len(same), "n_across": len(cross),
                          "diff": float(np.mean(same) - np.mean(cross))}
    contagion["region_control"] = regstats

    # разложение: сосед / не-сосед внутри региона / не-сосед вне региона
    regdec = {}
    for name, Ck in (("lag0", Ck0), ("lag1", Ck1)):
        cat = {"neighbor": [], "neighbor_cross_region": [],
               "non_within_region": [], "non_across_region": []}
        for a in range(len(nidx)):
            for b2 in range(a + 1, len(nidx)):
                v = Ck[a, b2]
                if not np.isfinite(v):
                    continue
                adj_ab = bool(A_sub[a, b2])
                same_reg = reg[a] == reg[b2]
                if adj_ab and same_reg:
                    cat["neighbor"].append(v)
                elif adj_ab:
                    cat["neighbor_cross_region"].append(v)
                elif same_reg:
                    cat["non_within_region"].append(v)
                else:
                    cat["non_across_region"].append(v)
        out = {}
        for k, v in cat.items():
            out[k] = {"mean": float(np.mean(v)) if v else None, "n": len(v)}
        if cat["neighbor"] and cat["non_within_region"]:
            out["contrast_within_region"] = float(np.mean(cat["neighbor"]) - np.mean(cat["non_within_region"]))
        regdec[name] = out
    contagion["region_decomposition"] = regdec

    # робастность: sqrt и alert-only
    robust = {}
    Ysq = standardize(demean_week(np.sqrt(Y_raw)))
    Ck = corr_lag(Ysq, 0)
    rn, rnn, d, _, _ = pair_diff(Ck, A_sub, iu)
    obs, p, mdist, sdist, _ = perm_diff(Ck, A_sub, iu, n_perm=2000)
    robust["sqrt_lag0"] = {"r_neighbor": rn, "r_non": rnn, "diff": d, "p_perm_one_sided": p}
    Ck = corr_lag(Ysq, 1)
    rn, rnn, d, _, _ = pair_diff(Ck, A_sub, iu)
    obs, p, mdist, sdist, _ = perm_diff(Ck, A_sub, iu, n_perm=2000)
    robust["sqrt_lag1"] = {"r_neighbor": rn, "r_non": rnn, "diff": d, "p_perm_one_sided": p}

    Ca, types, keep_types = load_alert_only(terr, weeks)
    Ya = standardize(demean_week(Ca[:, nidx]))
    for k in (0, 1):
        Ck = corr_lag(Ya, k)
        rn, rnn, d, _, _ = pair_diff(Ck, A_sub, iu)
        obs, p, mdist, sdist, _ = perm_diff(Ck, A_sub, iu, n_perm=2000)
        robust["alert_only_lag%d" % k] = {"r_neighbor": rn, "r_non": rnn, "diff": d, "p_perm_one_sided": p,
                                          "types": keep_types}
    contagion["robustness"] = robust

    # ядро (>=50 событий)
    core = [t for t in analysis_nodes if tot[t] >= 50]
    cidx = [terr.index(t) for t in core]
    Ac = A[np.ix_(cidx, cidx)]
    Yc = standardize(demean_week(C[:, cidx]))
    iuc = np.triu_indices(len(cidx), 1)
    core_out = {"nodes": core, "n": len(core)}
    for k in (0, 1):
        Ck = corr_lag(Yc, k)
        rn, rnn, d, nn, nnn = pair_diff(Ck, Ac, iuc)
        obs, p, mdist, sdist, _ = perm_diff(Ck, Ac, iuc, n_perm=5000)
        core_out["lag%d" % k] = {"r_neighbor": rn, "r_non": rnn, "diff": d,
                                 "p_perm_one_sided": p, "n_neighbor_pairs": nn}
    contagion["core_subset"] = core_out

    # ---- активация
    panel, sub = build_panel(C, terr, analysis_nodes, A)
    log("panel rows: %d" % len(panel))
    act = {}
    prim = fit_activation(panel, len(analysis_nodes))
    act["primary_week_fe"] = {k: v for k, v in prim.items() if not k.startswith("_")}
    log("activation nbr: beta=%.4f OR=%.3f" % (prim["coef"]["nbr"]["beta"], prim["coef"]["nbr"]["or"]))
    act["primary_week_fe"]["mean_nbr_share"] = float(np.mean([r[5] for r in panel]))
    act["primary_week_fe"]["raw_rates"] = {
        "P(active|nbr_active_t-1)": float(np.mean([r[2] for r in panel if r[4] > 0])),
        "P(active|nbr_inactive_t-1)": float(np.mean([r[2] for r in panel if r[4] == 0])),
        "P(active|own_active_t-1)": float(np.mean([r[2] for r in panel if r[3] > 0])),
        "P(active|own_inactive_t-1)": float(np.mean([r[2] for r in panel if r[3] == 0])),
    }
    tw = fit_activation(panel, len(analysis_nodes), extra_terr_fe=True)
    act["week_and_territory_fe"] = {k: v for k, v in tw.items() if not k.startswith("_")}
    sh = fit_activation(panel, len(analysis_nodes), use_share=True)
    act["nbr_share"] = {k: v for k, v in sh.items() if not k.startswith("_")}
    th2 = fit_activation(panel, len(analysis_nodes), thr=2.0)
    act["threshold_2"] = {k: v for k, v in th2.items() if not k.startswith("_")}
    # без приграничных как фокальных узлов (проверка: не только пограничный кластер)
    panel_nb = [r for r in panel if analysis_nodes[r[1]] not in BORDER_TIER_A]
    nb = fit_activation(panel_nb, len(analysis_nodes))
    act["no_border_focal"] = {k: v for k, v in nb.items() if not k.startswith("_")}
    act["no_border_focal"]["focal_nodes"] = [t for t in analysis_nodes if t not in BORDER_TIER_A]

    # плацебо: случайный не-сосед вместо соседа (100 перестановок меток)
    log("placebo permutations (100)...")
    m = len(analysis_nodes)
    betas = []
    recs = prim["_rows"]
    sub_act = (sub >= 1).astype(float)
    for b_i in range(100):
        p = RNG.permutation(m)
        Ap = A_sub[np.ix_(p, p)]
        nbr_ov = {}
        for r in recs:
            t, i = r[0], r[1]
            nbr_ov[(t, i)] = 1.0 if float(sub_act[t - 1] @ Ap[i]) > 0 else 0.0
        rr = fit_activation(panel, m, nbr_override=nbr_ov)
        if rr is None:
            continue
        betas.append(rr["coef"]["nbr"]["beta"])
    betas = np.array(betas)
    obs_b = prim["coef"]["nbr"]["beta"]
    act["placebo_label_permutation"] = {
        "n": int(len(betas)), "obs_beta": obs_b,
        "mean": float(betas.mean()), "sd": float(betas.std(ddof=1)),
        "p_one_sided": float((1 + int((betas >= obs_b).sum())) / (1 + len(betas))),
        "q05": float(np.quantile(betas, 0.05)), "q95": float(np.quantile(betas, 0.95)),
    }
    log("placebo: obs=%.4f mean=%.4f sd=%.4f p=%.4f" % (
        obs_b, betas.mean(), betas.std(ddof=1), act["placebo_label_permutation"]["p_one_sided"]))

    # ---- сборка JSON
    res = {
        "task": "T44 — география как контаминация",
        "date": datetime.date.today().isoformat(),
        "seed": SEED,
        "inputs": {
            "base2_day.csv": {"sha256": "107b01b58ff84e093f43822c143872082ec0e14b22bcb0e90d0dfa0ad465eb88",
                              "md5": "2129de4b1c12e0af88c2c40a63924a49"},
            "base2_week.csv": {"sha256": "18a1f4fe356215a12f90c72ca74cf70a6695fa097b665b9112645f507e0da56a"},
            "sync_weekly.csv": {"sha256": "2b197cbaa3844c61b9b29cd528e1b6ce0dba1bec8f59ca1b4f2fc5232620fe9f"},
            "tdlib/territories.py": {"sha256": "888913b50f96e5c073ce5573eaf0d308a2bddfed9817fab0b310492c214af818"},
            "pin_check": pin_check,
        },
        "data": {"n_territories": nT, "n_weeks": nW,
                 "weeks": [iso_week(w) for w in (weeks[0], weeks[-1])],
                 "date_range": [dmin, dmax], "events_total": int(C.sum()),
                 "sync_weekly_sum": 17359,
                 "sync_weekly_gap": int(C.sum()) - 17359,
                 "gap_explanation": "sync_weekly = только БПЛА+ракетная; разница 73 = атака(37)+минирование(27)+перекрытие(9)",
                 "per_territory_events": {t: int(tot[t]) for t in terr},
                 "excluded_from_analysis": EXCLUDE_NODES,
                 "note_nodes": NOTE_NODES},
        "adjacency": {
            "n_edges_land": int(A.sum() / 2),
            "n_documented_links": len(pairs),
            "flagged_links": [p for p in pairs if p["flag"]],
            "isolated_in_panel": [t for t in terr if A[idx[t]].sum() == 0],
            "degree": {t: int(A[idx[t]].sum()) for t in terr},
            "pairs": pairs,
            "external_borders": EXTERNAL,
            "source": "ручной список сухопутных границ субъектов РФ по карте административных границ; "
                      "не сверялся с официальным реестром — «не проверено»",
        },
        "structure": {"by_year": struct_years, "active_territories_by_week": struct_week,
                      "border_tier_A": BORDER_TIER_A, "border_tier_B": BORDER_TIER_B},
        "contagion": contagion,
        "activation": act,
    }
    with open(os.path.join(BASE, "contagion_results.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=float)

    # adjacency.csv
    with open(os.path.join(BASE, "adjacency.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["territory"] + terr)
        for i, t in enumerate(terr):
            w.writerow([t] + [int(v) for v in A[i]])

    # adjacency_pairs.csv
    with open(os.path.join(BASE, "adjacency_pairs.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["a", "b", "relation", "flag", "note", "in_primary_matrix"])
        for p in pairs:
            w.writerow([p["a"], p["b"], p["relation"], p["flag"], p.get("note", ""),
                        1 if p["relation"] == "land_border" else 0])

    # weekly_counts.csv
    with open(os.path.join(BASE, "weekly_counts.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["week"] + terr)
        for wi, wk in enumerate(weeks):
            w.writerow([iso_week(wk)] + [int(v) for v in C[wi]])

    # weekly_activity.csv
    with open(os.path.join(BASE, "weekly_activity.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["week", "total_events", "n_active", "border_share_A", "border_share_AB"])
        for wi, wk in enumerate(weeks):
            tot_w = C[wi].sum()
            ba = sum(C[wi, idx[t]] for t in BORDER_TIER_A)
            bb = ba + sum(C[wi, idx[t]] for t in BORDER_TIER_B)
            w.writerow([iso_week(wk), int(tot_w), int(n_active[wi]),
                        round(float(ba / tot_w), 6) if tot_w else "",
                        round(float(bb / tot_w), 6) if tot_w else ""])

    # structure.csv
    with open(os.path.join(BASE, "structure.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["year", "events", "border_share_A", "border_share_AB", "mean_active_territories"])
        for sy in struct_years:
            m = np.array([wk.isocalendar()[0] == sy["year"] for wk in weeks])
            w.writerow([sy["year"], sy["events"],
                        round(sy["border_share_A"], 6) if sy["border_share_A"] is not None else "",
                        round(sy["border_share_AB"], 6) if sy["border_share_AB"] is not None else "",
                        round(float(n_active[m].mean()), 3)])

    open(os.path.join(BASE, "progress.log"), "w", encoding="utf-8").write("\n".join(LOG) + "\n")
    log("done")


if __name__ == "__main__":
    main()
