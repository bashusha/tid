# dmo.plot18 v1
# Fig16. Скачок и рампа: как выглядят на данных.
import numpy as np

fig16 = make_subplots(rows=1, cols=2, subplot_titles=(
    "Схема: ступень (скачок) и рампа (постепенный рост)",
    "ACLED: рост постепенный — рампа, не ступень"))
xs = np.arange(0, 53)
step = np.where(xs < 26, 1.0, 3.0)
ramp = np.where(xs < 26, 1.0, 1.0 + 2.0 * (xs - 26) / 26)
fig16.add_trace(go.Scatter(x=xs, y=step, name="скачок", line=dict(color="#c01c28", width=2)), row=1, col=1)
fig16.add_trace(go.Scatter(x=xs, y=ramp, name="рампа", line=dict(color="#e5a50a", width=2, dash="dash")), row=1, col=1)
x = np.arange(len(acl))
coef = np.polyfit(x, acl["events"].values, 1)
fig16.add_trace(go.Scatter(x=acl["date"], y=acl["events"], mode="lines",
                           name="ACLED/нед", line=dict(color="#1a5fb4", width=1.2)), row=1, col=2)
fig16.add_trace(go.Scatter(x=acl["date"], y=np.polyval(coef, x), mode="lines",
                           name="линейный тренд", line=dict(color="#c01c28", width=2)), row=1, col=2)
fig16.update_layout(height=400, template="plotly_white",
                    title="Почему «точка изменения» на ACLED — рампа: тренд описывает рост лучше ступени")
fig16.update_yaxes(title_text="уровень (условно)", row=1, col=1)
fig16.update_yaxes(title_text="событий/нед", row=1, col=2)
fig16.show()
