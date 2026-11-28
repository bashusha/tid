import csv
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
OUT.mkdir(parents=True, exist_ok=True)
NB = PROJECT / "work" / "notebook_s1"


def read_csv(path):
    with io.open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


daily = [{"date": r["date"], "events": int(r["events"])}
         for r in read_csv(NB / "daily_total.csv")]
top = [{"territory": r["territory"], "events": int(r["events"])}
       for r in read_csv(NB / "top_territories.csv")]
layers = defaultdict(list)
for r in read_csv(NB / "monthly_by_layer.csv"):
    layers[r["layer"]].append({"month": r["month"], "events": int(r["events"])})
agg = json.loads(io.open(NB / "aggregates.json", encoding="utf-8").read())
regime = agg["regime_day"]
ratio26 = agg["regime"]["ratio26"]

HEAD = """<script src="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"></script>
<style>
.viz-s1 text{fill:var(--foreground);font:12px system-ui,sans-serif}
.viz-s1 .axis text{fill:var(--muted-foreground);font-size:11px}
.viz-s1 .axis path,.viz-s1 .axis line{stroke:var(--border)}
.viz-s1 .grid line{stroke:var(--border);stroke-opacity:.5}
.viz-s1 h3{font-size:14px;font-weight:500;margin:0 0 6px}
.viz-s1 .ann{font-size:11px;fill:var(--muted-foreground)}
.viz-s1 .regime{stroke:var(--destructive);stroke-dasharray:4 3}
.viz-s1 .regime-text{font-size:11px;fill:var(--destructive)}
.viz-s1 button{background:none;border:none;font:12px system-ui,sans-serif;
  color:var(--muted-foreground);cursor:pointer;padding:0 8px 0 0}
.viz-s1 button .sw{display:inline-block;width:14px;height:3px;margin-right:4px;
  vertical-align:middle}
</style>
"""

DAILY = """<div id="viz-s1-daily" class="viz-s1"></div>
<script>
(function(){
  const data = __DATA__, regime = "__REGIME__", ratio = "__RATIO__";
  const root = document.getElementById("viz-s1-daily");
  const parse = d3.timeParse("%Y-%m-%d");
  function render(){
    const W = Math.max(320, root.clientWidth), H = 250;
    const M = {t:22,r:14,b:26,l:40}, iw = W-M.l-M.r, ih = H-M.t-M.b;
    root.innerHTML = "<h3>Официальная частота опасных событий, событий/день "
      + "(28 территорий)</h3>";
    const svg = d3.select(root).append("svg").attr("width","100%")
      .attr("viewBox","0 0 "+W+" "+H).attr("role","img")
      .attr("aria-label","Дневной ряд официальной частоты с линией режима 30.05.2026");
    const g = svg.append("g").attr("transform","translate("+M.l+","+M.t+")");
    const x = d3.scaleTime().domain([parse(data[0].date),
      parse(data[data.length-1].date)]).range([0,iw]);
    const y = d3.scaleLinear().domain([0, d3.max(data,d=>d.events)*1.08])
      .range([ih,0]);
    g.append("g").attr("class","axis").attr("transform","translate(0,"+ih+")")
      .call(d3.axisBottom(x).ticks(7));
    g.append("g").attr("class","axis").call(d3.axisLeft(y).ticks(5));
    g.append("text").attr("class","ann").attr("x",0).attr("y",-8)
      .text("тонкая линия — день, толстая — скользящее среднее 7 дней");
    const roll = data.map((d,i)=>{
      const lo=Math.max(0,i-6);
      const w=data.slice(lo,i+1);
      return {date:d.date, events:d3.sum(w,s=>s.events)/w.length};
    });
    g.append("path").datum(data).attr("fill","none")
      .attr("stroke","var(--viz-series-1)").attr("stroke-width",1)
      .attr("opacity",.4)
      .attr("d",d3.line().x(d=>x(parse(d.date))).y(d=>y(d.events)));
    g.append("path").datum(roll).attr("fill","none")
      .attr("stroke","var(--viz-series-1)").attr("stroke-width",2)
      .attr("d",d3.line().x(d=>x(parse(d.date))).y(d=>y(d.events)));
    const rx = x(parse(regime));
    g.append("line").attr("class","regime").attr("x1",rx).attr("x2",rx)
      .attr("y1",0).attr("y2",ih);
    g.append("text").attr("class","regime-text").attr("x",rx+5).attr("y",12)
      .text("режим x"+ratio+" с 2026-05-30");
  }
  render();
  new ResizeObserver(render).observe(root);
})();
</script>
"""

TOP = """<div id="viz-s1-top" class="viz-s1"></div>
<script>
(function(){
  const data = __DATA__;
  const root = document.getElementById("viz-s1-top");
  function render(){
    const W = Math.max(320, root.clientWidth), H = 400;
    const M = {t:22,r:60,b:10,l:170}, iw = W-M.l-M.r, ih = H-M.t-M.b;
    root.innerHTML = "<h3>Топ-15 территорий по официальной частоте "
      + "(события, всё время)</h3>";
    const svg = d3.select(root).append("svg").attr("width","100%")
      .attr("viewBox","0 0 "+W+" "+H).attr("role","img")
      .attr("aria-label","Топ-15 территорий по числу событий base");
    const g = svg.append("g").attr("transform","translate("+M.l+","+M.t+")");
    const y = d3.scaleBand().domain(data.map(d=>d.territory)).range([0,ih])
      .padding(.28);
    const x = d3.scaleLinear().domain([0, d3.max(data,d=>d.events)*1.06])
      .range([0,iw]);
    g.append("g").attr("class","axis").call(d3.axisLeft(y).tickSize(0))
      .selectAll("text").attr("font-size","11px");
    g.selectAll("rect").data(data).join("rect")
      .attr("y",d=>y(d.territory)).attr("height",y.bandwidth())
      .attr("width",d=>x(d.events))
      .attr("fill","var(--viz-series-1)").attr("opacity",.85);
    g.selectAll("text.v").data(data).join("text").attr("class","ann")
      .attr("x",d=>x(d.events)+5).attr("y",d=>y(d.territory)+y.bandwidth()/2+4)
      .attr("fill","var(--foreground)").text(d=>d.events);
  }
  render();
  new ResizeObserver(render).observe(root);
})();
</script>
"""

LAYERS = """<div id="viz-s1-layers" class="viz-s1"></div>
<script>
(function(){
  const layers = __DATA__;
  const root = document.getElementById("viz-s1-layers");
  const names = {official_base:"official_base (база)", radar:"radar",
                 independent:"independent"};
  const colors = {official_base:"var(--viz-series-1)",
                  radar:"var(--viz-series-2)",
                  independent:"var(--viz-series-3)"};
  const months = [...new Set(layers.official_base.map(d=>d.month))].sort();
  function render(){
    const W = Math.max(320, root.clientWidth), H = 250;
    const M = {t:22,r:14,b:26,l:44}, iw = W-M.l-M.r, ih = H-M.t-M.b;
    root.innerHTML = "<h3>Месяцы по слоям (события): база vs подтверждающие</h3>"
      + "<div id='viz-s1-leg'></div>";
    const leg = d3.select(root).select("#viz-s1-leg");
    const svg = d3.select(root).append("svg").attr("width","100%")
      .attr("viewBox","0 0 "+W+" "+H).attr("role","img")
      .attr("aria-label","Месячные ряды official_base, radar, independent");
    const g = svg.append("g").attr("transform","translate("+M.l+","+M.t+")");
    const x = d3.scalePoint().domain(months).range([0,iw]).padding(.4);
    const y = d3.scaleLinear()
      .domain([0, d3.max(layers.radar,d=>d.events)*1.12]).range([ih,0]);
    g.append("g").attr("class","axis").attr("transform","translate(0,"+ih+")")
      .call(d3.axisBottom(x).tickValues(months.filter((m,i)=>i%3==0)));
    g.append("g").attr("class","axis").call(d3.axisLeft(y).ticks(5));
    const line = d3.line().x(d=>x(d.month)).y(d=>y(d.events));
    const paths = {};
    for (const L of ["official_base","radar","independent"]){
      paths[L] = g.append("path").datum(layers[L]).attr("fill","none")
        .attr("stroke",colors[L]).attr("stroke-width",
          L=="official_base"?2.2:1.4).attr("d",line);
      const btn = leg.append("button").attr("type","button")
        .attr("aria-pressed","true");
      btn.append("span").attr("class","sw")
        .attr("style","background:"+colors[L]);
      btn.append("span").text(names[L]);
      btn.on("click", function(){
        const on = paths[L].attr("opacity") != "0.12";
        paths[L].attr("opacity", on ? "0.12" : "1");
        d3.select(this).attr("aria-pressed", String(!on))
          .style("opacity", on ? ".45" : "1");
      });
    }
  }
  render();
  new ResizeObserver(render).observe(root);
})();
</script>
"""

(OUT / "s1-daily.html").write_text(
    HEAD + DAILY.replace("__DATA__", json.dumps(daily, ensure_ascii=False))
    .replace("__REGIME__", regime).replace("__RATIO__", str(ratio26)),
    encoding="utf-8")
(OUT / "s1-top.html").write_text(
    HEAD + TOP.replace("__DATA__", json.dumps(top, ensure_ascii=False)),
    encoding="utf-8")
(OUT / "s1-layers.html").write_text(
    HEAD + LAYERS.replace("__DATA__", json.dumps(dict(layers),
                                                ensure_ascii=False)),
    encoding="utf-8")
print("written:", [p.name for p in sorted(OUT.glob("s1-*.html"))])
