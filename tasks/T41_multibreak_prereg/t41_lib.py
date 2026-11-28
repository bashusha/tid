# -*- coding: utf-8 -*-
"""T41 lib: входы (read-only), сегментация 0-3 изломов, NB2-скоринг.

Все пути и пороги передаются аргументами; констант-калибровок здесь нет.
Импортируется скриптами задания через sys.path (python -I убирает каталог скрипта).
"""
import csv
import hashlib
import math
from pathlib import Path

import numpy as np

TASKDIR = Path(__file__).resolve().parent
STEND = TASKDIR.parents[3]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
IDX = PROJECT / "work" / "index2"
SRC = PROJECT / "work" / "sources"
T37 = PROJECT / "tasks" / "T37_airports_real"

SYNC = IDX / "sync_weekly.csv"
BASE_DAY = IDX / "base2_day.csv"
ACLED = SRC / "acled_relevant_weekly.csv"
ENERGY = SRC / "energy_monthly.csv"
AIRPORTS = T37 / "airports_episode_rate_real.csv"
UKR = SRC / "ukr_objects_weekly.csv"


# ---------------------------------------------------------------- утилиты
def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_semi(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def week_monday(label):
    import datetime as dt
    return dt.date.fromisocalendar(int(label[:4]), int(label[5:]), 1)


def date_label(d):
    y, w, _ = d.isocalendar()
    return "%04dW%03d" % (y, w)


def label_index(label):
    """Порядковый номер ISO-недели (недели непрерывны, разрывов нет)."""
    import datetime as dt
    return week_monday(label).toordinal() // 7


def week_shift(label, k):
    import datetime as dt
    d = week_monday(label) + dt.timedelta(weeks=k)
    return date_label(d)


def max_daily_date(base_day_path=BASE_DAY):
    """Последняя дата дневного ряда (cp1251, берём только первое поле)."""
    last = None
    with open(base_day_path, "r", encoding="cp1251", errors="replace") as f:
        next(f)
        for line in f:
            s = line.split(";", 1)[0].strip()
            if len(s) == 10 and (last is None or s > last):
                last = s
    return last


def load_sync(drop_partial_last=True):
    """Недельный суммарный ряд. Возвращает labels, y, meta.

    Правило (зафиксировано до анализа): последняя неделя отбрасывается, если её
    воскресенье позже последней даты дневного ряда (неполная неделя).
    """
    rows = read_semi(SYNC)
    labels = [r["week"] for r in rows]
    y = np.array([int(r["events"]) for r in rows], dtype=float)
    meta = {"n_raw": len(labels), "first": labels[0], "last": labels[-1],
            "sum_raw": float(y.sum())}
    last_day = max_daily_date()
    meta["max_daily_date"] = last_day
    import datetime as dt
    last_sunday = week_monday(labels[-1]) + dt.timedelta(days=6)
    meta["last_week_sunday"] = last_sunday.isoformat()
    dropped = []
    if drop_partial_last and last_sunday.isoformat() > last_day:
        dropped.append(labels[-1])
        labels = labels[:-1]
        y = y[:-1]
    meta["dropped_partial"] = dropped
    meta["n"] = len(labels)
    meta["sum"] = float(y.sum())
    meta["window"] = [labels[0], labels[-1]]
    # непрерывность
    for i in range(1, len(labels)):
        assert week_monday(labels[i]) - week_monday(labels[i - 1]) == dt.timedelta(days=7), labels[i]
    return labels, y, meta


def indicator_map(path, date_field, value_field):
    """date -> события; ISO-метка недели, в которую попадает дата."""
    import datetime as dt
    out = {}
    for r in read_semi(path):
        d = dt.date.fromisoformat(r[date_field][:10])
        out[date_label(d)] = out.get(date_label(d), 0.0) + float(r[value_field])
    return out


def indicator_series(labels, mapping):
    x = np.full(len(labels), np.nan)
    for i, lab in enumerate(labels):
        if lab in mapping:
            x[i] = mapping[lab]
    return x


def energy_weekly(labels, avail_days=14):
    """Месячный ряд -> недельный, только опубликованные месяцы.

    Месяц m считается доступным с (последний день m + avail_days); для недели w
    берётся последний доступный месяц. На начало недели (понедельник).
    """
    import datetime as dt
    rows = read_semi(ENERGY)
    by_month = {}
    for r in rows:
        y_, m_ = r["month"].split("-")
        by_month[(int(y_), int(m_))] = float(r["events"])
    avail = []
    for (yy, mm), v in sorted(by_month.items()):
        if mm == 12:
            end = dt.date(yy + 1, 1, 1) - dt.timedelta(days=1)
        else:
            end = dt.date(yy, mm + 1, 1) - dt.timedelta(days=1)
        avail.append((end + dt.timedelta(days=avail_days), v, "%04d-%02d" % (yy, mm)))
    avail.sort()
    x = np.full(len(labels), np.nan)
    for i, lab in enumerate(labels):
        d = week_monday(lab)
        val = np.nan
        for a, v, _ in avail:
            if a <= d:
                val = v
            else:
                break
        x[i] = val
    return x


# ------------------------------------------------- сегментация: стоимости
def poisson_cost_matrix(y, min_seg):
    """C[i,j] = профильный logL Пуассона для сегмента y[i:j] (без lgamma(y+1))."""
    n = len(y)
    y = np.asarray(y, dtype=float)
    cs = np.concatenate(([0.0], np.cumsum(y)))
    I = np.arange(n)[:, None]
    J = np.arange(n + 1)[None, :]
    L = (J - I).astype(float)
    S = cs[None, :] - cs[:n, None]         # (n, n+1)
    valid = L >= min_seg
    with np.errstate(divide="ignore", invalid="ignore"):
        lam = np.where(S > 0, S / np.maximum(L, 1.0), 1.0)
        v = np.where(S > 0, S * np.log(lam) - S, 0.0)
    C = np.full((n, n + 1), -np.inf)
    C[valid] = v[valid]
    return C


def gauss_cost_matrix(z, min_seg):
    """C[i,j] = профильный logL гауссовой прямой (intercept+slope) на z[i:j]."""
    z = np.asarray(z, dtype=float)
    n = len(z)
    x = np.arange(n, dtype=float)
    A1 = np.concatenate(([0.0], np.cumsum(z)))
    A2 = np.concatenate(([0.0], np.cumsum(z * z)))
    AX = np.concatenate(([0.0], np.cumsum(x * z)))
    I = np.arange(n)[:, None]
    J = np.arange(n + 1)[None, :]
    L = (J - I).astype(float)
    valid = L >= min_seg
    F = lambda m: np.where(m >= 0, m * (m + 1.0) * (2.0 * m + 1.0) / 6.0, 0.0)
    sx = (I + J - 1.0) * L / 2.0
    sxx = F(J - 1.0) - F(I - 1.0)
    sy = A1[None, :] - A1[:n, None]
    syy = A2[None, :] - A2[:n, None]
    sxy = AX[None, :] - AX[:n, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        den = sxx - sx * sx / np.maximum(L, 1.0)
        sse = syy - sy * sy / np.maximum(L, 1.0)
        sse = np.where(den > 1e-9, sse - (sxy - sx * sy / np.maximum(L, 1.0)) ** 2 / np.maximum(den, 1e-12), sse)
        sse = np.maximum(sse, 1e-12)
        v = -0.5 * L * np.log(sse / np.maximum(L, 1.0))
    C = np.full((n, n + 1), -np.inf)
    C[valid] = v[valid]
    return C


def dp_best(C, n, kmax, min_seg):
    """best[k,j] = max logL префикса [0,j) с k изломами; arg — начало последнего сегмента."""
    NEG = -1e300
    best = np.full((kmax + 1, n + 1), NEG)
    arg = np.full((kmax + 1, n + 1), -1, dtype=int)
    best[0, 0] = 0.0
    for j in range(min_seg, n + 1):
        best[0, j] = C[0, j]
        arg[0, j] = 0
    for k in range(1, kmax + 1):
        for j in range(min_seg * (k + 1), n + 1):
            i0 = min_seg * k
            iv = np.arange(i0, j - min_seg + 1)
            vals = best[k - 1, iv] + C[iv, j]
            m = int(np.argmax(vals))
            if vals[m] > NEG / 2:
                best[k, j] = vals[m]
                arg[k, j] = iv[m]
    return best, arg


def backtrack(arg, k, n):
    breaks = []
    j = n
    for kk in range(k, 0, -1):
        i = int(arg[kk, j])
        breaks.append(i)
        j = i
    return sorted(breaks)


def lse(v):
    v = np.asarray(v, dtype=float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return -np.inf
    m = v.max()
    return float(m + np.log(np.exp(v - m).sum()))


def break_marginals(C, n, K, min_seg):
    """P(излом в позиции b | ровно K изломов, равномерный приор по наборам)."""
    NEG = -np.inf
    F = np.full((K + 1, n + 1), NEG)
    G = np.full((K + 1, n + 1), NEG)
    F[0, 0] = 0.0
    for k in range(0, K + 1):
        for j in range(min_seg * (k + 1), n + 1):
            if k == 0:
                F[k, j] = C[0, j]
            else:
                iv = np.arange(min_seg * k, j - min_seg + 1)
                F[k, j] = lse(F[k - 1, iv] + C[iv, j])
    for k in range(0, K + 1):
        for j in range(0, n - min_seg * (k + 1) + 1):
            if k == 0:
                G[k, j] = C[j, n]
            else:
                ev = np.arange(j + min_seg, n - min_seg * k + 1)
                G[k, j] = lse(C[j, ev] + G[k - 1, ev])
    Z = F[K, n]
    P = np.zeros(n + 1)
    for b in range(min_seg, n - min_seg + 1):
        terms = []
        for k1 in range(0, K):
            k2 = K - 1 - k1
            if np.isfinite(F[k1, b]) and np.isfinite(G[k2, b]):
                terms.append(F[k1, b] + G[k2, b])
        if terms:
            P[b] = math.exp(lse(terms) - Z)
    return P, F, G, Z


def poisson_segments(y, breaks):
    edges = [0] + list(breaks) + [len(y)]
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        out.append({"start": a, "end": b, "n": b - a,
                    "mean": float(np.mean(y[a:b])), "sum": float(np.sum(y[a:b]))})
    return out


def gauss_segments(z, breaks):
    edges = [0] + list(breaks) + [len(z)]
    x = np.arange(len(z), dtype=float)
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        xx = x[a:b]
        zz = z[a:b]
        A = np.c_[np.ones(len(xx)), xx - xx.mean()]
        beta = np.linalg.lstsq(A, zz, rcond=None)[0]
        resid = zz - A @ beta
        s2 = float(resid @ resid / len(xx))
        out.append({"start": a, "end": b, "n": b - a,
                    "level_at_start": float(beta[0] + beta[1] * (a - xx.mean())),
                    "slope": float(beta[1]), "sigma": math.sqrt(s2)})
    return out


def gauss_fitted(z, breaks):
    edges = [0] + list(breaks) + [len(z)]
    x = np.arange(len(z), dtype=float)
    fit = np.empty(len(z))
    for a, b in zip(edges[:-1], edges[1:]):
        A = np.c_[np.ones(b - a), x[a:b] - np.mean(x[a:b])]
        beta = np.linalg.lstsq(A, z[a:b], rcond=None)[0]
        fit[a:b] = A @ beta
    return fit


# ---------------------------------------------------- NB2: подгонка/скоринг
def _glm_fit(X, y, alpha=None, ridge=1e-3, iters=25, ridge_lags=None):
    """IRLS: Пуассон (alpha=None) или NB2 с фиксированной alpha. X уже стандартизован.

    ridge_lags: если задан, штраф на столбцы 2.. (блок лагов), иначе ridge на все
    не-свободные столбцы. Столбец 0 — intercept, столбец 1 — log1p(y).
    """
    n, p = X.shape
    beta = np.zeros(p)
    beta[0] = math.log(max(float(np.mean(y)), 0.1))
    if ridge_lags is None:
        pen = ridge * np.eye(p)
        pen[0, 0] = 0.0
    else:
        pen = np.zeros((p, p))
        pen[1, 1] = ridge
        for j in range(2, p):
            pen[j, j] = ridge_lags
    for _ in range(iters):
        eta = np.clip(X @ beta, -20.0, 20.0)
        mu = np.exp(eta)
        w = mu if alpha is None else mu / (1.0 + alpha * mu)
        z = eta + (y - mu) / np.maximum(mu, 1e-9)
        XtW = X.T * w
        A = XtW @ X
        bnew = np.linalg.solve(A + pen, XtW @ z)
        if np.max(np.abs(bnew - beta)) < 1e-9:
            beta = bnew
            break
        beta = bnew
    eta = np.clip(X @ beta, -20.0, 20.0)
    mu = np.exp(eta)
    return beta, mu


def fit_nb(X, y, ridge=1e-3, ridge_lags=None):
    """Пуассон-старт + моментная alpha + 3 NB2-итерации. Возвращает beta, alpha."""
    beta, mu = _glm_fit(X, y, None, ridge, ridge_lags=ridge_lags)
    alpha = 1e-4
    for _ in range(3):
        num = float(np.sum((y - mu) ** 2 - mu))
        den = float(np.sum(mu * mu))
        alpha = max(num / max(den, 1e-9), 1e-4)
        beta, mu = _glm_fit(X, y, alpha, ridge, ridge_lags=ridge_lags)
    return beta, alpha


def standardize(train, test=None):
    mu = train.mean(axis=0)
    sd = train.std(axis=0)
    sd[sd < 1e-12] = 1.0
    Z = (train - mu) / sd
    if test is None:
        return Z, mu, sd
    return Z, (test - mu) / sd, mu, sd


class NBPred:
    """Предиктив NB2(mu, alpha): log-score и CRPS за O(1) по предвычисленным суммам."""

    def __init__(self, mu, alpha):
        self.mu = float(mu)
        self.alpha = float(max(alpha, 1e-6))
        self._build(int(self.mu + 12.0 * math.sqrt(self.mu + self.alpha * self.mu ** 2) + 60))

    def _build(self, kmax):
        kmax = max(kmax, 50)
        r = 1.0 / self.alpha
        p = r / (r + self.mu)
        logp = np.empty(kmax + 1)
        logp[0] = r * (math.log(r) - math.log(r + self.mu))
        k = np.arange(1, kmax + 1)
        logp[1:] = logp[0] + np.cumsum(np.log((k - 1 + r) / k) + math.log(1.0 - p))
        pmf = np.exp(logp)
        tail = 1.0 - pmf.sum()
        if tail > 1e-9 and kmax < 200000:
            self._build(kmax * 2)
            return
        pmf = pmf / pmf.sum()
        self.pmf = pmf
        self.logpmf = np.log(np.maximum(pmf, 1e-300))
        self.cdf = np.cumsum(pmf)
        self.cdfsq = float(np.sum(self.cdf * (1.0 - self.cdf)))
        self.ex = float(np.sum(np.arange(kmax + 1) * pmf))
        self.s1 = np.concatenate(([0.0], np.cumsum(np.arange(1, kmax + 1) * pmf[1:])))
        # s1[y-1] = sum_{k<y} k p(k); s1 имеет длину kmax+1, индекс y-1<=kmax
        self.kmax = kmax

    def logscore(self, y):
        y = int(y)
        if y > self.kmax:
            self._build(y + 100)
        return float(self.logpmf[y])

    def crps(self, y):
        y = int(y)
        if y > self.kmax:
            self._build(y + 100)
        y = min(y, self.kmax)
        Fy = self.cdf[y - 1] if y > 0 else 0.0
        Sy = self.s1[y - 1] if y > 0 else 0.0
        eabs = y * Fy - Sy + (self.ex - Sy) - y * (1.0 - Fy)
        return float(eabs - self.cdfsq)


def xform(x, transform="level"):
    """level: log1p(x); diff: недельный прирост log1p (первая разность)."""
    x = np.asarray(x, dtype=float)
    if transform == "level":
        return np.log1p(x)
    d = np.full(len(x), np.nan)
    d[1:] = np.log1p(x[1:]) - np.log1p(x[:-1])
    return d


def design_target(y, x, h, lags, transform="level", groups=None):
    """Строки для target y[s+h] ~ log1p(y[s]) + предикторы индикатора.

    groups: список групп лагов; по умолчанию [[L] for L in lags]. Каждая группа
    даёт один столбец — среднее xform(x)[s-L] по L в группе (равные веса).
    Возвращает idx (позиции s), Y, cols (список массивов-предикторов).
    """
    n = len(y)
    if groups is None:
        groups = [[L_] for L_ in lags]
    used = sorted({L_ for g in groups for L_ in g})
    Lmax = max(used) if used else 0
    xv = xform(x, transform)
    idx = []
    for s in range(Lmax, n - h):
        ok = np.isfinite(y[s]) and np.isfinite(y[s + h])
        for L in used:
            if not np.isfinite(xv[s - L]):
                ok = False
        if ok:
            idx.append(s)
    idx = np.array(idx, dtype=int)
    Y = y[idx + h]
    cols = [np.log1p(y[idx])]
    for g in groups:
        cols.append(np.mean([xv[idx - L_] for L_ in g], axis=0))
    return idx, Y, cols


def fit_model(y, x, h, lags, upto, ridge=1e-3, ridge_lags=None,
              transform="level", groups=None):
    """Обучить baseline (lags=()) или indicator-модель на строках с s+h <= upto."""
    n = len(y)
    idx_all, Y_all, cols_all = design_target(y, x, h, lags, transform, groups)
    keep = idx_all + h <= upto
    idx_all = idx_all[keep]
    Y = Y_all[keep]
    cols = [c[keep] for c in cols_all]
    Xraw = np.column_stack(cols)
    if Xraw.shape[0] < 20:
        return None
    mu = Xraw.mean(axis=0)
    sd = Xraw.std(axis=0)
    sd[sd < 1e-12] = 1.0
    Xs = (Xraw - mu) / sd
    X = np.column_stack([np.ones(Xs.shape[0]), Xs])
    beta, alpha = fit_nb(X, Y, ridge=ridge, ridge_lags=ridge_lags)
    return {"beta": beta, "alpha": alpha, "mu": mu, "sd": sd,
            "n_train": int(X.shape[0]), "p": int(X.shape[1]),
            "last_s": int(idx_all[-1]) if len(idx_all) else None,
            "y_mean_log": float(np.mean(np.log1p(Y))),
            "transform": transform, "groups": groups, "lags": tuple(lags)}


def predict(model, y, x, origin, h, lags=None):
    transform = model.get("transform", "level")
    groups = model.get("groups") or [[L_] for L_ in model.get("lags", ())]
    xv = xform(x, transform)
    row = [math.log1p(y[origin])]
    for g in groups:
        vals = [xv[origin - L_] for L_ in g]
        if not all(np.isfinite(v) for v in vals):
            return None
        row.append(float(np.mean(vals)))
    v = np.array(row)
    z = (v - model["mu"]) / model["sd"]
    eta = float(model["beta"][0] + z @ model["beta"][1:])
    mu = math.exp(min(max(eta, -20.0), 20.0))
    return NBPred(mu, model["alpha"])


def signflip_or_null_p(deltas, reps_null, observed):
    """Доля нулевых симуляций с delta >= observed (параметрический p)."""
    reps_null = np.asarray(reps_null, dtype=float)
    return float((1.0 + np.sum(reps_null >= observed)) / (1.0 + len(reps_null)))


def _nb_pmf_matrix(mu, alpha, kmax):
    mu = np.asarray(mu, dtype=float)
    r = 1.0 / alpha
    p = r / (r + mu)
    logp = np.empty((len(mu), kmax + 1))
    logp[:, 0] = r * (math.log(r) - np.log(r + mu))
    ks = np.arange(1, kmax + 1)
    inc = np.log((ks - 1.0 + r) / ks)[None, :] + np.log1p(-p)[:, None]
    logp[:, 1:] = logp[:, :1] + np.cumsum(inc, axis=1)
    pmf = np.exp(logp)
    return pmf / pmf.sum(axis=1, keepdims=True)


def nb_scores_vec(mu, alpha, y, metric):
    """log-score или CRPS для вектора предиктивов NB2(mu_i, alpha) при наблюдениях y_i."""
    mu = np.asarray(mu, dtype=float)
    y = np.asarray(y, dtype=int)
    alpha = float(max(alpha, 1e-6))
    sd = np.sqrt(mu + alpha * mu * mu)
    kmax = int(max(np.max(mu + 12.0 * sd + 60.0), np.max(y) + 40))
    while True:
        pmf = _nb_pmf_matrix(mu, alpha, kmax)
        if float((1.0 - pmf.sum(axis=1)).min()) < 1e-10 or kmax > 200000:
            break
        kmax *= 2
    if metric == "logscore":
        idx = np.minimum(y, kmax)
        return np.log(np.maximum(pmf[np.arange(len(y)), idx], 1e-300))
    cdf = np.cumsum(pmf, axis=1)
    cdfsq = np.sum(cdf * (1.0 - cdf), axis=1)
    k = np.arange(kmax + 1, dtype=float)
    ex = pmf @ k
    s1 = np.concatenate([np.zeros((len(mu), 1)), np.cumsum(pmf[:, 1:] * k[1:], axis=1)], axis=1)
    yy = np.minimum(y, kmax)
    pos = np.maximum(yy - 1, 0)
    Fy = np.where(yy > 0, cdf[np.arange(len(y)), pos], 0.0)
    Sy = np.where(yy > 0, s1[np.arange(len(y)), pos], 0.0)
    eabs = yy * Fy - Sy + (ex - Sy) - yy * (1.0 - Fy)
    return eabs - cdfsq
