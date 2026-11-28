import csv
import io
import sys
from collections import Counter, defaultdict
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(STEND))

import tdlib.detector as det
import tdlib.territories as tmod

PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
DATA = PROJECT / "data" / "tg"
OUT = Path(__file__).resolve().parent

lines = []
for ch in ("mos_sobyanin", "mchs_mo"):
    rows = []
    with io.open(DATA / ch / "messages.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            rows.append(r)
    stats = Counter()
    samples = defaultdict(list)
    for r in rows:
        text = (r.get("text") or "").strip()
        dt = (r.get("datetime") or "").strip()
        if not text or not dt:
            stats["пустые text/datetime"] += 1
            continue
        k = det.kind(text)
        t = det.when(dt, text)
        tr, how = tmod.territory(ch, text)
        ty = det.ttype(text)
        spec = det.speculative(text)
        if tr not in ("Москва", "Московская область"):
            stats["территория не Москва/МО (%s)" % tr] += 1
            continue
        if k != "danger":
            stats["не danger (kind=%s)" % k] += 1
            if len(samples["не danger"]) < 6:
                samples["не danger"].append(
                    "[%s] %s" % (t.strftime("%Y-%m-%d"), text[:130]))
            continue
        if spec:
            stats["danger + spec (исключено)"] += 1
            if len(samples["spec"]) < 6:
                samples["spec"].append(
                    "[%s] %s" % (t.strftime("%Y-%m-%d"), text[:130]))
            continue
        if ty == "прочее":
            stats["danger + прочее (исключено)"] += 1
            if len(samples["прочее"]) < 6:
                samples["прочее"].append(
                    "[%s] %s" % (t.strftime("%Y-%m-%d"), text[:130]))
            continue
        stats["base-кандидат (danger, ¬spec, тип %s)" % ty] += 1
        if len(samples["base"]) < 6:
            samples["base"].append(
                "[%s | %s] %s" % (t.strftime("%Y-%m-%d"), ty, text[:130]))
    lines.append("=== %s: всего постов %d ===" % (ch, len(rows)))
    for k2, v in stats.most_common():
        lines.append("  %s: %d" % (k2, v))
    for cls in ("base", "spec", "прочее", "не danger"):
        if samples[cls]:
            lines.append("  --- примеры [%s] ---" % cls)
            for s in samples[cls]:
                lines.append("    " + s)
    lines.append("")

with io.open(OUT / "audit_moscow.txt", "w", encoding="utf-8-sig") as f:
    f.write("\n".join(lines) + "\n")
print("written", OUT / "audit_moscow.txt", len(lines), "lines")