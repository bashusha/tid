# dmo.plot22 v1
# Fig12. Как модели описывают один и тот же ряд: данные + подгонка Пуассона.
from datetime import date as _date


def _wk(d):
    y, w, _ = d.isocalendar()
    return f"{y}W{w:03d}"


REGW = [_wk(_date(2024, 8, 1)), _wk(_date(2026, 5, 30))]


def _fit_line(wk, y):
    n = len(y)
    cols = [np.ones(n), np.arange(n, dtype=float)]
    for rw in REGW:
        cols.append(np.array([1.0 if w >= rw else 0.0 for w in wk]))
    X = np.column_stack(cols)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return X @ beta


specs = [
    ("Индекс (неделя)", PROJECT / "work/index2/sync_weekly.csv", "week", "events"),
    ("Аэропорты (неделя)", PROJECT / "tasks/T37_airports_real/airports_episode_rate_real.csv", "week", "starts"),
    ("Объекты (неделя)", PROJECT / "work/sources/ukr_objects_weekly.csv", "week", "messages"),
]
figs = make_subplots(rows=3, cols=1, subplot_titles=[s[0] for s in specs])
for i, (title, path, wk, col) in enumerate(specs, start=1):
    df = pd.read_csv(path, sep=";", encoding="utf-8-sig")
    d = pd.to_datetime([monday(w) for w in df[wk]])
    yy = df[col].to_numpy(float)
    mu = _fit_line(list(df[wk]), yy)
    figs.add_trace(go.Bar(x=d, y=yy, name="данные", marker_color="#94a1b2"), row=i, col=1)
    figs.add_trace(go.Scatter(x=d, y=mu, mode="lines", name="подгонка Пуассона",
                              line=dict(color="#c01c28", width=2)), row=i, col=1)
figs.update_layout(height=720, template="plotly_white", showlegend=True,
                   title="Один ряд — разные модели: данные (столбцы) и подгонка (линия)")
figs.show()
