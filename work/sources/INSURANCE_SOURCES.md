# Страховая постановка: откуда берём (план, 28.11.2026)

## Публичные схемы терроризм-страхования (описания покрытия/исключений/цен)

- Pool Re (UK) — публичные годовые отчёты и описание схемы (перестрахование
  государства, определение «terrorism», исключения war/hostile act).
- TRIA (US, 2002/2015/2019) — текст закона и отчёты Treasury: определение
  «act of terrorism», сертификация, разделение с частным рынком.
- GAREAT (FR), Extremus (DE), Consorcio (ES) — публичные обзоры схем.
- OECD (2005) «Terrorism Risk Insurance in OECD Countries» — сравнительный
  обзор: покрытие, пулы, ценообразование.

## Методология цены/PML/аккумуляции

- Grossi & Kunreuther (eds.) «Catastrophe Modeling: A New Approach to
  Managing Risk» — цепочка hazard→exposure→vulnerability→loss, OEP/AEP,
  return periods; стандарт индустрии.
- CAS (Casualty Actuarial Society) study notes — PML, OEP/AEP, accumulation.
- RAND: Woo «Estimating Terrorism Risk» (2005) и серия отчётов RAND по
  terrorism insurance — публичные, с обсуждением неопределённости.

## Параметрика — ИСКЛЮЧЕНА (не работает по закону в нашей юрисдикции; остаётся как справка)

- World Bank/IFC notes по parametric insurance; CCRIF — публичные описания
  триггеров и базисного риска.
- **Наш wxlib** (`evaluation.py`: `payout_sum_distribution`, `area_el`,
  `tail_metrics`) — уже готовая машинерия index-insurance (погодной):
  переиспользуем для параметрического триггера по длительности ограничений.

## Хвост тяжести

- Clauset, Young & Gleditsch (2007); Clauset & Woodard (2013) — степенной
  хвост террористических убытков, оценка PML-порядка.

## Что берём сами / что нет

Берём: crude EL (λ × вероятность попадания × тяжесть-прокси), PML через
симулированные годы (Markov/Hawkes counts × severity draws), аккумуляция
через общие шоки/региональную совместность, параметрический триггер из
длительностей (favt minutes, energy repair days), хвост по Clauset.
Не берём (в ограничения): стоимости объектов и vulnerability curves,
юридический маппинг «война/терроризм/диверсия», перестраховочные структуры,
капитальные модели, юрисдикция/санкции.
