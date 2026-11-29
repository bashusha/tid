# dmo.lab3 v1
def design_nt(weeks):
    n = len(weeks)
    cols = [np.ones(n)]
    for _, d in REGIMES:
        cols.append(np.array([1.0 if monday(w) >= d else 0.0 for w in weeks]))
    return np.column_stack(cols)


weeks, y = load_weekly()
n = len(y)
origins = list(range(60, n - 13, 8))
rows = []
for i in origins:
    ytr, wtr = y[:i], weeks[:i]
    Xtr = design_nt(wtr)
    bp, _, phi = fit_poisson(Xtr, ytr)
    bn, _, an = fit_nb(Xtr, ytr)
    for h in (1, 4, 13, 52):
        if i + h > n:
            continue
        wte = weeks[i:i + h]
        Xte = design_nt(wte)
        act = float(y[i:i + h].sum())
        rng = np.random.default_rng(1000 + i)
        mu_p = np.exp(np.clip(Xte @ bp, -30, 30))
        mu_n = np.exp(np.clip(Xte @ bn, -30, 30))
        s1 = sim_poisson(mu_p, 2000, rng, phi)
        s2 = sim_nb(mu_n, an, 2000, rng)
        rows.append({"origin": i, "h": h, "model": "poisson", "actual": act,
                     "crps": crps(s1, act), "pit": pit_mid(s1, act),
                     "cov": float(np.mean((np.quantile(s1, 0.05) <= act) & (act <= np.quantile(s1, 0.95)))),
                     "bias": float((s1.mean() - act) / act)})
        rows.append({"origin": i, "h": h, "model": "nb", "actual": act,
                     "crps": crps(s2, act), "pit": pit_mid(s2, act),
                     "cov": float(np.mean((np.quantile(s2, 0.05) <= act) & (act <= np.quantile(s2, 0.95)))),
                     "bias": float((s2.mean() - act) / act)})
        # тренд: линейный + режимы, гауссов предиктив
        Xt = Xtr
        beta, *_ = np.linalg.lstsq(Xt, ytr, rcond=None)
        resid = ytr - Xt @ beta
        s2t = float(resid @ resid / (len(ytr) - Xt.shape[1]))
        mu_t = Xte @ beta
        s3 = rng.normal(mu_t.sum(), math.sqrt(s2t * h), 2000)
        rows.append({"origin": i, "h": h, "model": "trend", "actual": act,
                     "crps": crps(s3, act), "pit": pit_mid(s3, act),
                     "cov": float(np.mean((np.quantile(s3, 0.05) <= act) & (act <= np.quantile(s3, 0.95)))),
                     "bias": float((s3.mean() - act) / act)})

val = pd.DataFrame(rows)
summ = (val.groupby(["h", "model"])
        .agg(crps=("crps", "mean"), pit=("pit", "mean"), cov=("cov", "mean"), bias=("bias", "mean"), n=("crps", "size"))
        .reset_index())
print(summ.round(3).to_string(index=False))

# совместимость со старой фигурой валидации: год (h=52) и квартал (h=13)
prop = summ[summ["h"] == 52][["model", "cov", "bias"]].rename(columns={"cov": "cov90"}).reset_index(drop=True)
prop["label"] = prop["model"]
propq = summ[summ["h"] == 13][["model", "cov", "bias"]].rename(columns={"cov": "cov90"}).reset_index(drop=True)
propq["label"] = propq["model"]
