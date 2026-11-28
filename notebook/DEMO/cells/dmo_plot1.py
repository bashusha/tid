# dmo.plot1 v1 (источник: s1.plot0 v1, verbatim; fig0 S1 = Fig1 DEMO)
import pandas as pd
import plotly.graph_objects as go

chain = pd.read_csv(PROJECT / "work" / "coverage_v2" / "chain_layers.csv",
                    sep=";", encoding="utf-8-sig")
chain["events"] = pd.to_numeric(chain["events"], errors="coerce").fillna(0)
chain["messages"] = pd.to_numeric(chain["messages"], errors="coerce").fillna(0)
STAGES = ["S1", "S2", "S3", "S4", "S5v2"]
FIG_LAYERS = ["official_base", "radar", "independent", "insurance"]
cf = chain[chain["stage"].isin(STAGES) & chain["layer"].isin(FIG_LAYERS)]

fig0 = go.Figure()
for L in FIG_LAYERS:
    sub = (cf[cf["layer"] == L].set_index("stage")
           .reindex(STAGES).fillna(0))
    fig0.add_trace(go.Bar(
        x=sub.index, y=sub["events"], name=L,
        customdata=sub["messages"],
        hovertemplate="%{x} / %{fullData.name}: событий %{y}, "
                      "детект. сообщений %{customdata}<extra></extra>"))
fig0.update_layout(
    barmode="group",
    title="Цепочка S1→S5v2 по слоям (events, chain_layers.csv): 55 каналов "
          "→ детектированные сообщения → события → слои → база 9 159",
    xaxis_title="стадия", yaxis_title="событий",
    template="plotly_white", height=520,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right",
                x=1))
s1_all = chain[(chain["stage"] == "S1") & (chain["layer"] == "all")]
s2_all = chain[(chain["stage"] == "S2") & (chain["layer"] == "all")]
s5_off = chain[(chain["stage"] == "S5v2")
               & (chain["layer"] == "official_base")]
print("fig0: chain_layers.csv; S1 all сообщений %d, S2 all событий %d, "
      "S5v2 official_base %d (%d терр.); stages %s x layers %s"
      % (int(s1_all["messages"].iloc[0]), int(s2_all["events"].iloc[0]),
         int(s5_off["events"].iloc[0]), int(s5_off["territories"].iloc[0]),
         STAGES, FIG_LAYERS))
fig0
