# dmo.lab1 v1
bp, mu_p, phi = fit_poisson(X, y)
bn, mu_n, an = fit_nb(X, y)
pw = fit_piecewise_trend(weeks[:-1], y[:-1], list(range(8, len(y) - 9, 4)))
print("Пуассон: phi=%.2f | NB2: alpha=%.3f" % (phi, an))
print("Тренд: tau=%s, b1=%.2f, b2=%.2f" % (weeks[pw["tau"]], pw["b1"], pw["b2"]))
