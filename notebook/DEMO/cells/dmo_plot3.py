# dmo.plot3 v1
# Адаптация s2.plot3 v1: детектор break'ов, сопоставление и дата-ориентир —
# verbatim; источники рядов — CSV из dmo.load2 (в S2 это были in-memory
# объекты пересборки events2; значения те же, пины сверены в dmo.load2).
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


aw = list(sync_weekly["week"])
av = list(sync_weekly["events"])
rw = [w for w, _ in radar_weekly]
rv = [v for _, v in radar_weekly]
pw = [w for w, _ in airports_weekly]
pv = [v for _, v in airports_weekly]
ba = detect_breaks(aw, av)
brd = detect_breaks(rw, rv)
bap = detect_breaks(pw, pv)


week_axis = sorted(set(aw) | set(rw) | set(pw))
wpos = {w: i for i, w in enumerate(week_axis)}


def match(br, other):
    """Ближайший break другого ряда в пределах ±1 неделя (общая ось недель)."""
    best = None
    for ob in other:
        d = abs(wpos[br["week"]] - wpos[ob["week"]])
        if d <= SYNC_TOL_DAYS // 7 and (best is None or d < best[0]):
            best = (d, ob)
    return best


rows = []
for b in ba:
    mr = match(b, brd)
    mp = match(b, bap)
    rows.append(["алерты", b["week"], b["mean_before"], b["mean_after"],
                 mr[1]["week"] if mr else "", mp[1]["week"] if mp else "",
                 "внешнее" if (mr or mp) else "внутреннее"])
for b in brd:
    ma = match(b, ba)
    mp = match(b, bap)
    if not ma:
        rows.append(["radar", b["week"], b["mean_before"], b["mean_after"],
                     "", mp[1]["week"] if mp else "",
                     "внешнее" if mp else "их артефакт"])
for b in bap:
    ma = match(b, ba)
    mr = match(b, brd)
    if not ma and not mr:
        rows.append(["аэропорты", b["week"], b["mean_before"], b["mean_after"],
                     "", "", "их артефакт"])
rows.sort(key=lambda r: (r[1], r[0]))

eye = []
for d in EYE_PRIOR:
    near = []
    for name, brs in (("алерты", ba), ("radar", brd), ("аэропорты", bap)):
        best = None
        for b in brs:
            dist = abs((date.fromisocalendar(int(b["week"][:4]),
                                             int(b["week"][5:]), 1) - d).days)
            if dist <= EYE_TOL_DAYS and (best is None or dist < best[0]):
                best = (dist, b)
        if best:
            near.append("%s %s (±%d дн)" % (name, best[1]["week"], best[0]))
    eye.append((d, near))

fig3 = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                     subplot_titles=("Суммарный недельный ряд: алерты (base2, "
                                     "индекс) и radar-слой",
                                     "Аэропорты: эпизоды ограничений по неделям"))
fig3.add_trace(go.Bar(x=aw, y=av, name="алерты (индекс)",
                      marker_color="#1a5fb4"), row=1, col=1)
fig3.add_trace(go.Scatter(x=rw, y=rv, name="radar (layer_day)",
                          mode="lines", line=dict(color="#e66100", width=1.6),
                          yaxis="y2"), row=1, col=1)
fig3.add_trace(go.Scatter(x=pw, y=pv, name="аэропорты (эпизоды)",
                          mode="lines", line=dict(color="#26a269", width=1.6)),
               row=2, col=1)
for brs, color in ((ba, "#1a5fb4"), (brd, "#e66100"), (bap, "#26a269")):
    for b in brs:
        fig3.add_vline(x=pd.Timestamp(date.fromisocalendar(int(b["week"][:4]), int(b["week"][5:]), 1)), line=dict(color=color, dash="dot", width=1))
for d in EYE_PRIOR:
    for r in (1, 2):
        fig3.add_vline(x=pd.Timestamp(d), line=dict(color="#b00", dash="dash", width=1))
fig3.update_layout(height=640, template="plotly_white",
                   yaxis2=dict(overlaying="y", side="right", showgrid=False),
                   title="S2. Тест синхронизации: формальные break'ы трёх рядов")
fig3.update_xaxes(title_text="ISO-неделя (MSK, понедельник)", row=2, col=1)
fig3.show()

print("break'ы: алерты %d, radar %d, аэропорты %d" % (len(ba), len(brd), len(bap)))
for b in ba:
    print("  алерты", b["week"], b["mean_before"], "->", b["mean_after"],
          "BIC", b["bic"])
for r in rows:
    print("  ", r)
for d, near in eye:
    print("  глаз", d, "->", near or "нет break'а в ±1 мес")
print("исход по совпадению break'ов:",
      "внешнее" if any(r[-1] == "внешнее" for r in rows) else "внутреннее")
