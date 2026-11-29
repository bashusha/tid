# dmo.lib v1 — функции (вынесены из длинных ячеек)

def _rss(v):
    m = sum(v) / len(v)
    return sum((x - m) ** 2 for x in v)

def _best_split(v):
    best = None
    for i in range(1, len(v)):
        r = _rss(v[:i]) + _rss(v[i:])
        if best is None or r < best[0]:
            best = (r, i)
    return best

def detect_breaks(weeks, vals, max_breaks=8, min_seg=8):
    """Бинарная сегментация (mean-shift, гаусс) с BIC-порогом — один и тот же
    алгоритм для всех трёх рядов (решение 72а)."""
    n = len(vals)
    if n < 2 * min_seg:
        return []
    segs, out = [(0, n)], []
    thr = 2.0 * math.log(n)
    for _ in range(max_breaks):
        best = None
        for a, b in segs:
            if b - a < 2 * min_seg:
                continue
            r_full = _rss(vals[a:b])
            if r_full <= 0:
                continue
            r, i = _best_split(vals[a:b])
            if r <= 0:
                continue
            bic = (b - a) * math.log(r_full / r)
            if best is None or bic > best[0]:
                best = (bic, a, a + i, b)
        if best is None or best[0] <= thr:
            break
        bic, a, i, b = best
        out.append({"week": weeks[i], "i": i, "bic": round(bic, 2),
                    "mean_before": round(sum(vals[a:i]) / (i - a), 2),
                    "mean_after": round(sum(vals[i:b]) / (b - i), 2)})
        segs.remove((a, b))
        segs.extend([(a, i), (i, b)])
    return sorted(out, key=lambda x: x["i"])

def match(br, other):
    """Ближайший break другого ряда в пределах ±1 неделя (общая ось недель)."""
    best = None
    for ob in other:
        d = abs(wpos[br["week"]] - wpos[ob["week"]])
        if d <= SYNC_TOL_DAYS // 7 and (best is None or d < best[0]):
            best = (d, ob)
    return best

def check(cond, msg):
    n_checks[0] += 1
    if not cond:
        problems.append(msg)
