# dmo.hawkes_pred v1
# Предиктив Hawkes: симулятор T38 (проверенный) + неопределённость параметров.
import numpy as np
from datetime import timedelta
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("bh", PROJECT / "tasks" / "T31c_model_hawkes" / "build_hawkes.py")
bh = _ilu.module_from_spec(_spec)
sys.modules["bh"] = bh
_spec.loader.exec_module(bh)

th_hat = np.array([np.log(v) for v in pw["mu"]] +
                  [np.log(pw["alpha"]), np.log(pw["beta"])])
nll = lambda th: t38.pw_nll(th, tt, bounds, seg)
h = 1e-3
H = np.zeros((5, 5))
for i in range(5):
    for j in range(5):
        ei, ej = np.zeros(5), np.zeros(5)
        ei[i], ej[j] = h, h
        H[i, j] = (nll(th_hat + ei + ej) - nll(th_hat + ei - ej)
                   - nll(th_hat - ei + ej) + nll(th_hat - ei - ej)) / (4 * h * h)
cov = np.linalg.pinv(H)
L = np.linalg.cholesky(cov + 1e-8 * np.eye(5))
rngp = np.random.default_rng(77)
S = datetime(2026, 11, 28)
E13 = S + timedelta(weeks=13)
E52 = S + timedelta(weeks=52)
tot13, tot52 = [], []
for b in range(30):
    th = th_hat + L @ rngp.standard_normal(5)
    mu = float(np.exp(th[:3])[-1])
    al, be = math.exp(th[3]), math.exp(th[4])
    fit = {"mu": mu, "alpha": al, "beta": be}
    tot13.append(bh.simulate_counts(fit, tt, S, E13, 100, 1000 + b))
    tot52.append(bh.simulate_counts(fit, tt, S, E52, 100, 2000 + b))
haw_q13 = np.concatenate(tot13)
haw_q52 = np.concatenate(tot52)
q13 = np.quantile(haw_q13, [0.05, 0.5, 0.95])
q52 = np.quantile(haw_q52, [0.05, 0.5, 0.95])
print("квартал: q05 %.0f, медиана %.0f, q95 %.0f" % tuple(q13))
print("год: q05 %.0f, медиана %.0f, q95 %.0f, P(>20 тыс.)=%.2f"
      % (q52[0], q52[1], q52[2], float((haw_q52 > 20000).mean())))
