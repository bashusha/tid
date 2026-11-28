import io
import json
import re
import sys
from pathlib import Path

base = Path(r"D:\misc\bench9_zcode\projects\2026-11_ru-terrorism\work\ukrosint\pages_trackers\bpla.live")
out = io.StringIO()

t = (base / "index.html").read_text(encoding="utf-8", errors="replace")

pattern = re.compile(
    r'>([A-Z][^<]*?(?:Oblast|Krai|Republic|Okrug|Territory|Region))</span>'
    r'<span[^>]*>(RU-[A-Z]{3})</span>(.*?)</button>',
    re.S,
)
rows = []
for m in pattern.finditer(t):
    name, code, rest = m.group(1), m.group(2), m.group(3)
    def lab(label):
        mm = re.search(label + r'</span><span class="font-mono">([^<]*)</span>', rest)
        return mm.group(1) if mm else ""
    rows.append((code, name.strip(), lab("Pop"), lab("To UA"), lab("Events"), lab("7d")))

out.write("REGIONS: %d\n" % len(rows))
tot = 0
for r in rows:
    out.write("%s | %-28s | pop %12s | toUA %8s | events %6s | 7d %s\n" % r)
    try:
        tot += int(r[4].replace(",", ""))
    except Exception:
        pass
out.write("SUM events: %d\n" % tot)

d = json.loads((base / "api_region_RU-BEL.json").read_text(encoding="utf-8"))
out.write("\nAPI event keys: %s\n" % list(d["events"][0].keys()))
out.write("series keys: %s\n" % list(d["series"][0].keys()))
out.write("event ids sample: %s\n" % [e["id"] for e in d["events"][:3]])


def recover(s):
    outb = []
    run = []

    def flush():
        if run:
            outb.append(bytes(run).decode("utf-8", errors="replace"))
            run.clear()

    for ch in s:
        try:
            run.append(ord(ch.encode("cp866")))
        except UnicodeEncodeError:
            flush()
            outb.append(ch)
    flush()
    return "".join(outb)


out.write("\n=== raw_text recovery test ===\n")
for ev in d["events"][:4]:
    out.write("[%s] type=%s src=%s url=%s\n" % (ev["ts"], ev["type"], ev["source"], ev["url"]))
    out.write("RAW : %s\n" % ev["raw_text"][:220].replace("\n", " "))
    out.write("REC : %s\n\n" % recover(ev["raw_text"])[:220].replace("\n", " "))

sub = "┴хыуюЁюфёър юсырёЄ№"
out.write("subtitle recovered: %s\n" % recover(sub))

(base / "analysis.txt").write_text(out.getvalue(), encoding="utf-8")
print("written", len(out.getvalue()))
