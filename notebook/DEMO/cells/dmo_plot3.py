# dmo.plot3 v1
# Адаптация s2.plot3 v1: детектор break'ов, сопоставление и дата-ориентир —
# verbatim; источники рядов — CSV из dmo.load2 (в S2 это были in-memory
# объекты пересборки events2; значения те же, пины сверены в dmo.load2).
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
