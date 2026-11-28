# dmo.plot2 v1 (источник: s1.plot1 v3, verbatim; fig1 S1 = Fig2 DEMO)
import pandas as pd
import plotly.graph_objects as go

dt = pd.read_csv(NB_DIR / "daily_total.csv", sep=";", encoding="utf-8-sig")
dt["date"] = pd.to_datetime(dt["date"])
cal = pd.date_range(dt["date"].min(), dt["date"].max(), freq="D")
y = dt.set_index("date")["events"].reindex(cal, fill_value=0)
roll7 = y.rolling(7, min_periods=1).mean()

fig1 = go.Figure()
fig1.add_trace(go.Scatter(
    x=y.index, y=y.values, mode="lines", name="события в день",
    line=dict(width=0.7, color="#1a5fb4"), opacity=0.45,
    hovertemplate="%{x|%Y-%m-%d}<br>событий: %{y}<extra></extra>"))
fig1.add_trace(go.Scatter(
    x=roll7.index, y=roll7.values, mode="lines",
    name="скользящее среднее, 7 дней",
    line=dict(width=2.2, color="#b00020"),
    hovertemplate="%{x|%Y-%m-%d}<br>скользящее среднее 7д: %{y:.2f}"
                  "<extra></extra>"))
fig1.add_vline(x=pd.Timestamp("2024-08-01"),
               line=dict(dash="dash", color="#7a5195"),
               annotation_text="смена режима 2024-08-01 "
               "(0.50 → 7.01 событий/день)",
               annotation_position="top left",
               annotation_font_color="#7a5195")
fig1.add_vline(x=pd.Timestamp("2026-05-30"),
               line=dict(dash="dash", color="red"),
               annotation_text="смена режима 2026-05-30 "
               "(×2.94 внутри 2026: 7.886 → 23.165)",
               annotation_position="top left",
               annotation_font_color="red")
fig1.update_layout(
    title="Дневной ряд base (официальная частота) + скользящее среднее 7д; "
          "две смены режима: 2024-08-01 и 2026-05-30",
    xaxis_title="дата", yaxis_title="событий в день",
    hovermode="x unified", template="plotly_white",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right",
                x=1))
print("fig1: календарных дней %d, ненулевых %d, максимум %d событий/день; "
      "линии обеих смен режима: 2024-08-01 и 2026-05-30"
      % (len(y), int((y > 0).sum()), int(y.max())))
fig1
