import csv
import io
import os
import re
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
DATAU = BASE / "data" / "ukr"
WORKU = BASE / "work" / "ukrosint"
COORD = re.compile(r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}|\d{1,2}\.\d{1,2}\s*[NNS]\b|\d{1,3}\.\d{1,3}\s*[EW]\b")
UKR = "іїєґІЇЄҐ"
RUS = "ыэёЫЭЁ"


def load(channel):
    rows = []
    with io.open(DATAU / channel / "messages.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            rows.append((r["date"], int(r["msg_id"]), r["text"]))
    rows.sort(key=lambda t: (t[0], t[1]))
    return rows


def sample(rows):
    first = rows[:15]
    last = rows[-15:]
    seen = set()
    out = []
    for t in first + last:
        if t[1] in seen:
            continue
        seen.add(t[1])
        out.append(t)
    return out


def stats(channel, rows):
    n = len(rows)
    d0 = rows[0][0] if rows else "-"
    d1 = rows[-1][0] if rows else "-"
    span = 1.0
    if rows:
        try:
            a = date.fromisoformat(d0)
            b = date.fromisoformat(d1)
            span = max(1.0, (b - a).days / 7.0)
        except ValueError:
            span = 1.0
    freq = n / span
    text = "\n".join(t[2] for t in rows)
    links = sum(1 for t in rows if "http" in t[2] or "t.me" in t[2])
    coords = sum(1 for t in rows if COORD.search(t[2]))
    uk = sum(text.count(c) for c in UKR)
    ru = sum(text.count(c) for c in RUS)
    if uk > ru:
        lang = "украинский"
    elif ru > uk:
        lang = "русский"
    else:
        lang = "смешанный"
    return n, d0, d1, freq, links, coords, lang


def main():
    channels = sorted(d for d in os.listdir(DATAU) if os.path.isdir(DATAU / d))
    WORKU.mkdir(parents=True, exist_ok=True)
    with io.open(WORKU / "channels_sample.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["channel", "datetime", "msg_id", "text"])
        for channel in channels:
            rows = load(channel)
            for d, mid, text in sample(rows):
                w.writerow([channel, d, mid, text[:500]])
            n, d0, d1, freq, links, coords, lang = stats(channel, rows)
            print("%s: сообщений=%d период=%s..%s частота=%.1f/нед ссылок=%d коорд=%d язык=%s"
                  % (channel, n, d0, d1, freq, links, coords, lang))


if __name__ == "__main__":
    main()
