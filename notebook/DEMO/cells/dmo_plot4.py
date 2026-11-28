# dmo.plot4 v1 (источник: s3.plot1 v1, verbatim; fig1 S3 = Fig4 DEMO)
# Fig1. Факт против точечного прогноза: кто систематически недобирает.
fig1 = go.Figure()
xmax = max(float(bt["actual"].max()), float(bt["predicted"].max())) * 1.08
fig1.add_trace(go.Scatter(x=[0, xmax], y=[0, xmax], mode="lines",
                          name="идеал (y = x)", line=dict(color="#888", dash="dot", width=1)))
for m in ORDER:
    g = bt[bt["model"] == m]
    fig1.add_trace(go.Scatter(
        x=g["actual"], y=g["predicted"], mode="markers+text",
        name=LABEL[m], text=[str(int(y)) for y in g["year"]],
        textposition="top center", textfont=dict(size=9),
        marker=dict(size=11),
        error_y=dict(type="data", symmetric=False, array=g["q95"] - g["predicted"],
                     arrayminus=g["predicted"] - g["q05"], visible=True,
                     color="rgba(120,120,120,0.35)")))
fig1.update_layout(
    height=560, template="plotly_white",
    title="Факт (год) против точечного прогноза; усы — 90% предиктив",
    xaxis_title="факт, событий за год", yaxis_title="прогноз, событий за год")
fig1.show()
