# dmo.lab2 v1
lam, P, stat = fit_markov(y)
hh = fit_hier(dates, terr, yp)
print("Markov: lambda %.1f / %.1f | P(stay) %.3f / %.3f" % (lam[0], lam[1], P[0,0], P[1,1]))
print("Иерархия: lambda=%.2f d1=%.2f d2=%.2f a=%.2f" % (hh["lam"], hh["d1"], hh["d2"], hh["a"]))

nc, tot, ac = fit_campaigns()
print("Кампании: %d нед, %d кампаний, NB alpha=%.2f" % (nc, tot, ac))
