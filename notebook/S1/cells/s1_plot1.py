# s1.plot1 v1
import json
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import NB, REGIME_DAY
from s1_prep1 import daily, monthly, month_layer, terr_total

if __name__ == "__main__":
    d0 = date.fromisoformat(min(daily))
    d1 = date.fromisoformat(max(daily))
    alldays = []
    cur = d0
    while cur <= d1:
        alldays.append(cur.isoformat())
        cur = date.fromordinal(cur.toordinal() + 1)
    series = [{"date": d, "events": daily.get(d, 0)} for d in alldays]
    roll = []
    for i in range(len(series)):
        lo = max(0, i - 6)
        window = [s["events"] for s in series[lo:i + 1]]
        roll.append(round(sum(window) / len(window), 2))
    json_data = {
        "daily": series, "rolling7": roll,
        "monthly": [{"month": m, "events": monthly[m]} for m in sorted(monthly)],
        "top": [{"territory": t, "events": n} for t, n in terr_total.most_common(15)],
        "layers": [{"month": m, "layer": L, "events": n}
                   for (m, L), n in sorted(month_layer.items())],
        "regime_day": REGIME_DAY.isoformat(),
    }

    HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<title>S1 - официальная частота опасных событий (base_day)</title>
<script src="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"></script>
<style>
body{font:14px system-ui,sans-serif;margin:24px;color:#111;background:#fff}
h1{font-size:20px;font-weight:500}h2{font-size:15px;font-weight:500;margin:24px 0 8px}
svg{display:block}
.axis text{font-size:11px;fill:#555}.axis path,.axis line{stroke:#ccc}
.regime{stroke:#b00;stroke-dasharray:4 3}
.line-base{fill:none;stroke:#1a5fb4;stroke-width:1.2;opacity:.45}
.line-roll{fill:none;stroke:#1a5fb4;stroke-width:2}
.line-radar{fill:none;stroke:#e66100;stroke-width:1.4;opacity:.8}
.line-indep{fill:none;stroke:#26a269;stroke-width:1.6}
.bar{fill:#1a5fb4}
text.val{font-size:11px;fill:#333}
text.ann{font-size:12px;fill:#b00}
</style></head><body>
<h1>Блок S1. Официальная частота опасных событий (base_day, 28 территорий)</h1>
<p>Источник: work/series2 (реестр v2, 55 каналов; best-layer; territories v2).
Домон 2023-02-21...2026-11-27. Режим x2 с 2026-05-30.</p>
<div id="daily"></div>
<h2>Топ-15 территорий (всё время)</h2>
<div id="top"></div>
<h2>Месяцы по слоям (official_base / radar / independent)</h2>
<div id="layers"></div>
<script>
const data = __DATA__;
const W = 900, H = 260, M = {t:10,r:20,b:28,l:44};
function frame(sel, h){
  const svg = d3.select(sel).append("svg").attr("width", W).attr("height", h);
  return svg.append("g").attr("transform", "translate(" + M.l + "," + M.t + ")");
}
const iw = W - M.l - M.r, ih = H - M.t - M.b;
const parse = d3.timeParse("%Y-%m-%d");
const x = d3.scaleTime().domain([parse(data.daily[0].date),
  parse(data.daily[data.daily.length-1].date)]).range([0, iw]);
const y = d3.scaleLinear().domain([0, d3.max(data.daily, d => d.events) * 1.1])
  .range([ih, 0]);
const g1 = frame("#daily", H);
g1.append("g").attr("class","axis").attr("transform","translate(0,"+ih+")")
  .call(d3.axisBottom(x).ticks(8));
g1.append("g").attr("class","axis").call(d3.axisLeft(y).ticks(5));
g1.append("path").datum(data.daily).attr("class","line-base")
  .attr("d", d3.line().x(d => x(parse(d.date))).y(d => y(d.events)));
g1.append("path").datum(data.rolling7).attr("class","line-roll")
  .attr("d", d3.line().x((d,i) => x(parse(data.daily[i].date))).y(d => y(d)));
const rg = x(parse(data.regime_day));
g1.append("line").attr("class","regime").attr("x1",rg).attr("x2",rg)
  .attr("y1",0).attr("y2",ih);
g1.append("text").attr("class","ann").attr("x",rg+6).attr("y",12)
  .text("режим x2 с 2026-05-30");
g1.append("text").attr("class","val").attr("x",iw).attr("y",-2).attr("text-anchor","end")
  .text("событий/день; тонкая линия - день, толстая - скользящее среднее 7д");
const g2 = frame("#top", 420);
const y2 = d3.scaleBand().domain(data.top.map(d=>d.territory)).range([0,380])
  .padding(0.25);
const x2 = d3.scaleLinear().domain([0, d3.max(data.top, d=>d.events)*1.08])
  .range([0, iw-160]);
g2.selectAll("rect").data(data.top).join("rect").attr("class","bar")
  .attr("y", d=>y2(d.territory)).attr("height", y2.bandwidth())
  .attr("width", d=>x2(d.events));
g2.selectAll("text.n").data(data.top).join("text").attr("class","val")
  .attr("x", d=>x2(d.events)+4).attr("y", d=>y2(d.territory)+y2.bandwidth()/2+4)
  .text(d=>d.events);
g2.append("g").attr("class","axis").call(d3.axisLeft(y2).tickSize(0))
  .selectAll("text").attr("font-size","11px");
const months = [...new Set(data.layers.map(d=>d.month))].sort();
const x3 = d3.scalePoint().domain(months).range([0, iw]).padding(0.5);
const y3 = d3.scaleLinear().domain([0, d3.max(data.layers, d=>d.events)*1.15])
  .range([ih, 0]);
const g3 = frame("#layers", H);
g3.append("g").attr("class","axis").attr("transform","translate(0,"+ih+")")
  .call(d3.axisBottom(x3).tickValues(months.filter((m,i)=>i%3==0)));
g3.append("g").attr("class","axis").call(d3.axisLeft(y3).ticks(5));
const cls = {official_base:"line-roll", radar:"line-radar", independent:"line-indep"};
for (const L of ["official_base","radar","independent"]){
  const rows = data.layers.filter(d=>d.layer===L);
  g3.append("path").datum(rows).attr("class", cls[L])
    .attr("d", d3.line().x(d=>x3(d.month)).y(d=>y3(d.events)));
}
const leg = g3.append("g").attr("transform","translate("+(iw-330)+",-2)");
["official_base","radar","independent"].forEach((L,i)=>{
  leg.append("rect").attr("x",i*115).attr("y",-8).attr("width",10)
    .attr("height",3).attr("fill", L=="official_base"?"#1a5fb4":L=="radar"?"#e66100":"#26a269");
  leg.append("text").attr("class","val").attr("x",i*115+14).attr("y",-4).text(L);
});
</script></body></html>
"""
    (NB / "view_s1.html").write_text(
        HTML.replace("__DATA__", json.dumps(json_data, ensure_ascii=False)),
        encoding="utf-8")
    print("записан", NB / "view_s1.html")
    print("точек дня:", len(series), "месяцев:", len(monthly),
          "топ территорий:", len(json_data["top"]))
