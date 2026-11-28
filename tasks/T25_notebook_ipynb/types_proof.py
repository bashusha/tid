import io
import sys
from collections import Counter
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(STEND))

import tdlib.channels as tc
import tdlib.events as te

PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
root = str(PROJECT / "data" / "tg")

reg = tc.load()
msgs = te.load_messages(root)
events = te.cluster(msgs)
official = {"official_gov", "official_mchs"}
base = [e for e in events
        if (not e["spec"]) and e["ty"] != "прочее"
        and any(reg[c]["status"] in official for c in e["ch"].split(","))
        and e["terr"] != "РФ (федеральный)"
        and "страховой" not in e["terr"]]
ty = Counter(e["ty"] for e in base)
out = ["base events %d terr %d" % (len(base), len({e["terr"] for e in base}))]
out.append("types: " + repr(dict(ty.most_common())))
for name in ("эвакуация", "минирование"):
    ex = [e for e in base if e["ty"] == name][:3]
    out.append("")
    out.append("=== %s: всего %d ===" % (name, ty.get(name, 0)))
    for e in ex:
        out.append("[%s | %s | %s] %s" % (e["t"].strftime("%Y-%m-%d %H:%M"),
                                          e["terr"], e["ch"][:40],
                                          e["text"][:140].replace("\n", " ")))
txt = "\n".join(out)
io.open(Path(__file__).resolve().parent / "types_proof.txt", "w",
        encoding="utf-8-sig").write(txt)
print(txt[:200])
print("written types_proof.txt")
