# -*- coding: utf-8 -*-
"""Отладка prewhitened-ветки: почему sd перестановок ~0."""
import sys, os, importlib.util
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
spec = importlib.util.spec_from_file_location("t44", os.path.join(BASE, "t44_contagion.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

rows, terr, weeks, C, tot, dmin, dmax = mod.load_day()
A, pairs, idx = mod.build_adjacency(terr)
nodes = [t for t in terr if t not in mod.EXCLUDE_NODES]
nidx = [terr.index(t) for t in nodes]
A_sub = A[np.ix_(nidx, nidx)]
Y_dm = mod.demean_week(C[:, nidx])
Yw = mod.standardize(mod.prewhiten(Y_dm))
print("Yw shape", Yw.shape, "nan", int(np.isnan(Yw).sum()))
print("col std", np.round(Yw.std(axis=0)[:6], 4))
Ck = mod.corr_lag(Yw, 1)
iu = np.triu_indices(len(nidx), 1)
c = Ck[iu]
print("Ck offdiag: min %.4f max %.4f mean %.4f sd %.4f nan %d" % (
    np.nanmin(c), np.nanmax(c), np.nanmean(c), np.nanstd(c), int(np.isnan(c).sum())))
print("adj upper sum", A_sub[iu].sum(), "pairs", len(c))
# что даёт перестановка
for b in range(3):
    p = mod.RNG.permutation(len(nidx))
    ap = A_sub[np.ix_(p, p)][iu]
    print("perm", b, "nbr", int(ap.sum()), "mean_nbr %.4f" % c[ap.astype(bool)].mean(),
          "mean_non %.4f" % c[~ap.astype(bool)].mean())
