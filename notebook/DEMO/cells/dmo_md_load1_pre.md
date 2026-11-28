### # dmo.load1 v1. Загрузка трёх рядов (work/series2, read-only)

(источник: `s1.load1 v1`, verbatim)

**Что делаем.** Читаем pandas-ом (`;`, utf-8-sig) замороженные ряды T01:
`base_day.csv` (`date;territory;events`), `base_week_v2.csv`
(`territory;week;type;events`), `layer_day.csv` (`date;territory;layer;events`).
Печатаем размерности, домен (период наблюдений), список слоёв.

**Актуарный смысл.** Перед использованием ряда — контроль полноты: события,
территории, недели, слои должны совпасть со снимком T01 (пин — в check1).

**Как смотреть результат.** stdout — таблица размерностей; сверить с пинами
T01/T24.
