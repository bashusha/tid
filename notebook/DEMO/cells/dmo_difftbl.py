# dmo.difftbl v1
# Различимость структур в преобразованных единицах (raw/log1p/sqrt).
dt = pd.read_csv(PROJECT / "work" / "sources" / "model_diff_transformed.csv",
                 sep=";", encoding="utf-8-sig")
print(dt.to_string(index=False))
