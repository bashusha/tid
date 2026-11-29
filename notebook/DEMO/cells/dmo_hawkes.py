# dmo.hawkes v1
# Hawkes с кусочным фоном (K=3) — тот же код, что принятый T38.
import importlib.util
import sys
from datetime import datetime, timedelta

spec = importlib.util.spec_from_file_location(
    "t38mod", PROJECT / "tasks" / "T38_hawkes_baseline" / "fit_piecewise.py")
t38 = importlib.util.module_from_spec(spec)
sys.modules["t38mod"] = t38
spec.loader.exec_module(t38)

import tdlib.events2 as e2
msgs = e2.load_messages2(str(PROJECT / "data" / "tg"))
ev = e2.cluster2(msgs)
base2 = e2.base_events2(ev)
ORIGIN = getattr(t38, "ORIGIN", datetime(2023, 1, 1))
tt = np.sort(np.array([(e["t"] - ORIGIN).total_seconds() / 86400.0 for e in base2]))
T = float(tt[-1] + 1)
bounds = t38.make_bounds(T, [datetime(2024, 8, 1), datetime(2026, 5, 30)])
seg = t38.segment_of(tt, bounds)
import json
_hb = json.load(open(PROJECT / "work" / "models" / "hawkes" / "fit.json",
                     encoding="utf-8"))["params"]["hawkes"]
fitb = {"mu": _hb["mu"], "alpha": _hb["alpha"], "beta": _hb["beta"]}
lens = np.diff(bounds)
seg_rate = [float((seg == k).sum()) / float(lens[k]) for k in range(3)]
starts = [
    [fitb["mu"]] * 3 + [fitb["alpha"], fitb["beta"]],
    seg_rate + [0.5 * 0.7454, 0.7454],
    seg_rate + [0.1 * 0.7454, 0.7454],
    seg_rate + [0.8 * 0.7454, 0.7454],
]
pw = t38.fit_piecewise(tt, bounds, seg, starts)
hw = pw
print("кусочный фон: mu=%s alpha=%.3f beta=%.3f alpha/beta=%.3f ll=%.1f ks=%.4f"
      % ([round(v, 2) for v in pw["mu"]], pw["alpha"], pw["beta"],
         pw["branch_ratio"], pw["loglik"], pw["ks_rescaling"]))
