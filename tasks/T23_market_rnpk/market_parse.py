import csv, re, collections
from datetime import date
from pathlib import Path
BASE = Path(__file__).resolve().parents[4]
PROJECT = BASE / "projects" / "2026-11_ru-terrorism"
OUTDIR = PROJECT / "work" / "market"
COLS = "news_date;channel;msg_id;org;action_type;risks;instrument;values;referenced_dates;planned_date;attribution;availability_tier;summary;discussion".split(";")
CORE = re.compile(r"рнпк|перестрахов|террор\w*|диверс\w*|бпла|беспилотн|дрон|военн\w* риск|антитеррористическ|а[тт]-?пул", re.I)
EXT = re.compile(r"осаго|износ|\bфас\b|докапитализ|конференц|антихрупк|кибер|цод|дата-центр|маркетплейс|wildberries|ozon|лизинг|аэрофлот|авиа|самол|нефтегаз|\bнпз\b|всс|распт|ратсп|санкц|слиян|поглощ|дивиденд|убыточн|доля рынка|ипотек|паводк|моратор|лицензи|тариф|лимит|покрыти", re.I)
LISTED = re.compile(r"осаго|износ|\bфас\b|цод|дата-центр|датацентр|маркетплейс|wildberries|ozon|морск|нефтегаз|\bнпз\b|кибер|лизинг|аэрофлот|авиа|конференц|антихрупк|докапитализ|всс|распт|ратсп", re.I)
OSAGO = re.compile(r"осаго|износ", re.I)
S1 = re.compile(r"(цб|банк россии|\bфас\b|госдум|сенат|депутат|правительств|совбез|минфин|минтранс|регулятор|\bвсс\b|распт|ратсп|росфинмониторинг|конституционн|верховн\w* суд|кассационн)", re.I)
S1vS = re.compile(r"решени|утверд|введ\w*|запрет|разреш|отозв|аннулиров|проверк|законопроект|поправк|докапитализ|субсид|реформ|моратор|стандарт|признал\w*", re.I)
S1vW = re.compile(r"хочет|намерен|планирует|готовит|собирается|поддерживает", re.I)
S1b = re.compile(r"(депутат|госдум|сенат|парламент)", re.I); S1bv = re.compile(r"предложил|предложили|инициатив|законопроект|поправк|принял\w*|отклонил\w*|отозвал\w*|хотят|намерен|планирует|готовит", re.I)
S2 = re.compile(r"(рнпк|антитеррористическ\w* пул|ратсп|распт)", re.I)
S2v = re.compile(r"измен|огранич|введ|запуск|выход|концепц|правил|тариф|лимит|договор|докапитализ|санкц|утверд|решил|планирует|намерен|хочет|готовит|обсужд|продолжит\w*|(?<!в )начал\w*", re.I)
NUMBIG = re.compile(r"\d+\s*(млрд|трлн)", re.I); SANC = re.compile(r"санкц\w* (против|в отношен|к)|под санкц|санкционн\w* (спис|пакет|огранич)|вёл санкц|ввел\w* санкц|ввели санкц|расшир\w* санкц", re.I)
SANCt = re.compile(r"рнпк|согаз|ингосстрах|вск|росгосстрах|страховая компани|перестрахов|страховщик", re.I); CONF = re.compile(r"конференц|форум|саммит|антихрупк", re.I)
CONFv = re.compile(r"страх|рнпк|доклад|выступлен|программ|спикер|поток|состоится", re.I); S7 = re.compile(r"(авиа|самол|аэрофлот|лизинг|перевозчик)", re.I)
S7v = re.compile(r"тариф|покрыти|страхован|военн|перестрахов|лимит", re.I); S8 = re.compile(r"(wildberries|ozon|маркетплейс|селлер|логистик|склад)", re.I)
S8v = re.compile(r"(дрон|бпла|террор|диверс|атак|застрахов\w*|комисс|тариф|покрыти|отказ)", re.I); S9 = re.compile(r"(цод|дата-центр|датацентр)", re.I)
S9v = re.compile(r"(страх|тариф|бпла|террор|полис|дрон|диверс)", re.I); STRUCT = re.compile(r"слиян|поглощ|отозвал\w* лиценз|аннулиров\w* лиценз|монопол|докапитализ|выход из|создан\w* пул|запуск\w* пул", re.I)
FLUFF = re.compile(r"номинаци|пятнашки|геймификац|смешарик|#вакансии|ваканси|поздравл|день рождения|дорогие читатели|смехопанорама|зайчик|котик|\bопрос\w*|выяснил|исследован|хотите стать миллионер|анекдот|афиш|флешмоб|челлендж|гололед|самокат|электросамокат|телеграм-канал|каналов|продолжаем читать|читаем с утра|с утра свежую|читателям|скоро праздник|поздравляем|новогодн|итоги года|подводим итоги|резюме|тинькофф|сравни.ру|bestdoctor|продукт_будущего|продукты_будущего|хочу стать|миллионер|дичь дня|страховая дичь|комплимент|розыгрыш|страховой риск месяца|главный страховой риск|народн\w* страховщик|черная пятница|чёрная пятница|nps|кешбэк|бонус|подарк\w*|лотере|день откровений|промоакц|маркетингов\w* акц", re.I)
PERSON = re.compile(r"назначил\w* (директор|президент|вице|председат)|покинул\w* (пост|команду|компани)|ушёл?\w* (в отставку|со своего|с поста|с должности)|гендиректор\w* (уход|назнач)|нов\w* (гендиректор|ceo)|совет директоров (избрал|утвердил)|возглавил\w* (практик|отдел|направл)", re.I)
TECH = re.compile(r"нейросет|искусственн\w* интеллект|машинн\w* обучен|по фотограф|биометр|чат-?бот|глонос|утеч\w* баз|цифров\w* (след|подп)", re.I); FOREIGN = re.compile(r"сша|китай|турция|иран|корея|япония|африка|гонконг|калифорн|лос-анджел|нью-йорк|индия|казахстан|венгр|великобритан|англия|немец|франц|трамп|эпштейн|deloitte|swiss re|lloyd|aon|munich|singap|дуба|оаэ|украин|киев|одес|херсон|запорож|британ|европ\w*|ЕС\b|евросоюз|бри[кц]|forbes|форбс|флорид|персид|азербайджан|узбек|армения|беларусь|серб|allianz|thatch", re.I)
RUKEEP = re.compile(r"рнпк|\bцб\b|российск|россии|\bрф\b|в рф|отечественн|москв|петербург|согаз|ингосстрах|вск|росгосстрах|альфастрахование|сберстрахование|сбер\b|ресо|зетта|абсолют|псб|\bмакс\b|втб|ренессанс|совкомбанк|согласие|югория|т-страхование|северный поток|газпром|рсхб|дом.рф|ozon|wildberries|селлер|перевозчик", re.I)
INDIV = re.compile(r"дело №|мотоцикл|арест имуществ|взыск\w* (с |у )|отсудил|отсудила|суд с клиент|конкретн\w* (клиент|объект|случай)|сгоревш\w* (дом|дач)", re.I)
ATTRJ = re.compile(r"\bъ\b|ведомост|reuters|коммерсант|интерфакс|блумберг|bloomberg|риа новости", re.I); ANON = re.compile(r"источник|собеседник|по данным|по информации|редакции", re.I)
VERB = re.compile(r"решил|утвердил|ввел|ввела|запуск\w*|вышла|вышел|отказал|ограничил|введ\w*|измен|отозв|санкц|докапитализ|законопроект|поправк|согласовал|отклонил|признал|предложил\w*|поддержал\w*|готовит\w*|расширил\w*|создал\w*|выпустил\w*|завершил\w*", re.I)
NUMMK = re.compile(r"\d+\s*(млрд|трлн|%|раз)", re.I); MKW = re.compile(r"тариф|лимит|покрыти|убыточн|прибыль|выплат|преми|доля|капитал|ущерб|расход", re.I)
INSIDER = re.compile(r"непродлен|не продан|не продли|не успел\w* продли|не успела продли|утечк|покрыти\w* (уже|к этому моменту|фактически)?\s*(закончил|окончил|истек)|закончил\w* (страхован|покрыти|полис)|окончил\w* (страхован|покрыти)|договор\w* (не продли|не заключ|истек)|по данным (источников|редакции) (в|крупных)", re.I)
MON = {"января":1,"февраля":2,"марта":3,"апреля":4,"мая":5,"июня":6,"июля":7,"августа":8,"сентября":9,"октября":10,"ноября":11,"декабря":12}; MDAYS = "января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря"
WORDNUM = {"один":"1","два":"2","три":"3","четыре":"4","пять":"5","шесть":"6","семь":"7","восемь":"8","девять":"9","десять":"10","одного":"1","двух":"2","трех":"3","трёх":"3","четырех":"4","пяти":"5","шести":"6","семи":"7","восьми":"8","девяти":"9","десяти":"10","одиннадцати":"11","двенадцати":"12","полутора":"1.5"}
ORGLIST = [(r"администрац\w* президента","администрация президента"),(r"\bфас\b|антимонополь","ФАС"),(r"конституционн\w* суд|верховн\w* суд|кассационн\w* суд","суды (КС/ВС)"),(r"\bцб\b|банк россии|центробанк|регулятор","ЦБ"),(r"совбез|совет безопасности","Совбез"),(r"правительство|кабинет министров","правительство"),(r"минфин|министерство финансов","Минфин"),(r"минтранс|министерство транспорта","Минтранс"),(r"депутат|госдум|сенат|совет федерации|парламент","депутаты"),(r"рнпк|российская национальная перестраховочная","РНПК"),(r"распт|ратсп|антитеррористическ\w* пул","РАСПТ/РАСП"),(r"росгосстрах|\brgs\b","Росгосстрах"),(r"альфастрахование|альфа-страхование","АльфаСтрахование"),(r"сберстрахование|сберстрах","СберСтрахование"),(r"\bвсс\b|всероссийский союз страховщиков","ВСС"),(r"согаз","СОГАЗ"),(r"ингосстрах","Ингосстрах"),(r"\bвск\b","ВСК"),(r"зетта","Зетта"),(r"ресо","РЕСО-Гарантия"),(r"абсолют","Абсолют Страхование"),(r"т-страхование","Т-Страхование"),(r"\bпсб\b|промсвязьбанк","ПСБ"),(r"совкомбанк","Совкомбанк"),(r"согласие","Согласие"),(r"югория","Югория"),(r"\bмакс\b","МАКС"),(r"\bвтб\b","ВТБ"),(r"ренессанс","Ренессанс Страхование"),(r"нсис|национальная страховая информация","НСИС"),(r"рспп","РСПП"),(r"опора россии","Опора России"),(r"wildberries|\bwb\b","Wildberries"),(r"\bozon\b","Ozon"),(r"лизингодател","лизингодатели"),(r"перевозчик|авиакомпани","перевозчики"),(r"аэрофлот","Аэрофлот"),(r"минстрой","Минстрой")]
RISKS = [(r"военн\w* риск","военные риски"),(r"террор\w*|теракт","терроризм"),(r"диверс\w*","диверсии"),(r"бпла|беспилотн\w*|дрон","БПЛА"),(r"авиа|самол","авиация"),(r"цод|дата-центр|датацентр","ЦОДы"),(r"нефтегаз|\bнпз\b|нефт\w*","нефтегаз"),(r"маркетплейс|wildberries|\bozon\b|селлер","маркетплейсы"),(r"морск\w*|судовладельц|судоход|бассейн","морские"),(r"осаго|автограждан","ОСАГО"),(r"износ","износ"),(r"кибер|хакер","кибер"),(r"логистик|склад|груз","логистика"),(r"санкц","санкции"),(r"жиль|\bчс\b|паводк|пожар","жильё/ЧС"),(r"\bдмс\b|медицин","ДМС"),(r"каско|авто","авто"),(r"антитеррористическ\w* пул|а[тт]-?пул","антитеррористический пул")]
INSTR = [(r"докапитализ","докапитализация"),(r"перестрахов","перестрахование"),(r"лимит","лимит"),(r"тариф","тариф"),(r"франшиз","франшиза"),(r"срок","срок"),(r"покрыти","покрытие"),(r"\bпул\b","пул"),(r"проверк","проверка тарифов"),(r"страхов\w* (риск|полис|ование)|полис","страхование")]
ACTION = [("проверка",r"провер\w* (тариф|обоснован|услов|рынок)|начал\w* (проверк|расследован)|фас (начал|проводит|проверит)|проверит\w* (тариф|обоснован)"),("жалоба",r"жалоб|жалует|пожалов\w*|обратил\w* (с|за) (жалоб|обращен)"),("концепция",r"концепц|единая система|нов\w* (механизм|система) перестрахов|стандарт оценки"),("намерение",r"намерен|уведомил\w* о намерении|хочет|готовит|планирует|собирается|намерена|предложил\w*|стремит|может (отказаться|поднять|снизить|ограничить|ввести|повысить|выйти)"),("обсуждение",r"обсужд\w*|дискусс|спор|вопрос о|призыв|призывают|предупрежда"),("решение",r"решил\w*|решение (о|об)|утвердил\w*|одобрил\w*|ввел\w*|ввела|внедрил\w*|вышла|вышел|покинул|отказал\w*|отозван|отменил\w*|запретил\w*|разрешил\w*|согласовал|ограничил\w*|продлил\w*|отклонил\w*|признал\w*|аннулиров\w*|издал|назначил|докапитализиров\w*|занёс|занес"),("факт",r"(?<!в )начал\w*|заключил\w*|заплатил|выплатил\w*|застрахов\w*|окупил|ушл\w* в минус|сменил|купил\w*|выпустил\w*|стал|стало|занял|увеличил\w*|сократил\w*|повысил\w*|понизил\w*|снизил\w*|вырос|выросли|упал|упала|достиг|составил|получил\w*|расширил\w*|передал|приостановил|прекратил|завершил\w*|вошёл|вошел|включил\w*|подтвердил\w*|заявил\w*|выступил\w*|сообщил\w*|раскрыл|работает|эксплуатирует"),("прогноз",r"прогноз|ожидает\w*|грозит|приведет|приведёт|впереди|предполагает|возможн\w* сценар"),("отчёт_рынка",r"итоги|отчёт|отчет|доля рынка|рейтинг|по итогам|статистик|сборы|преми|убыточность|рентабельность|чистая прибыль|выплаты персоналу|резерв|доход\w* рынка|заработал\w*|прибыль")]
EXPERTS = "Кабачник Тверской Артамонов Худяков Люлин Якунина Полторак Суховерша Коломиец Овсяницкий Ступин Леонидов".split(); OFFICIALS = "Смирнов Чистюхин Карпова Шепелев Набиуллина Уфимцев Юргенс Галушин Чебесков Ядров Платонова Калинин Медведев".split()
VREX = [(r"(\d+(?:[.,]\d+)?)\s*[–-]\s*(\d+(?:[.,]\d+)?)\s*(трлн|млрд|млн|тыс)\b", lambda g: "%s–%s %s" % (g[0], g[1], g[2])), (r"(\d+(?:[.,]\d+)?)\s*(трлн|млрд|млн|тыс)\b", lambda g: "%s %s" % (g[0], g[1])), (r"(\d+(?:[.,]\d+)?)\s*%", lambda g: g[0] + "%"), (r"в\s*(\d+(?:[.,]\d+)?)\s*раз", lambda g: "в %s раз" % g[0]), (r"с\s*(\d+)\s*до\s*([\w.]+)\s*(мес|месяц\w*)", lambda g: "%s→%s мес" % (g[0], WORDNUM.get(g[1].lower(), g[1]))), (r"(\d+)\s*(мес|месяц\w*|лет|год\w*)\b", lambda g: "%s мес" % g[0] if g[1].lower().startswith("мес") else "%s лет" % g[0])]


def tags(text, table):
    return list(dict.fromkeys(name for pattern, name in table if re.search(pattern, text, re.I)))


def ext_org(t):
    if not S1.search(t) and re.search(r"страховщики (начали|стали|готовы|вышли|сами)|без поддержки рнпк|без участия рнпк|без рнпк|участники (рынка|рынок)", t, re.I):
        return "рынок/страховщики"
    best, bestpos = None, len(t)
    for pattern, name in ORGLIST:
        match = re.search(pattern, t, re.I)
        if match and match.start() < bestpos:
            best, bestpos = name, match.start()
    return best or "рынок/страховщики"


def ext_action(t):
    if re.search(r"концепц", t, re.I) and not re.search(r"уже\w* (внедрил|запустил|представил|ввел)\w* (нов\w* )?концепц", t, re.I):
        return "концепция"
    for action, pattern in ACTION:
        if re.search(pattern, t, re.I):
            return action
    return "факт"


def ext_values(t):
    out = []
    for pattern, fmt in VREX:
        out += [fmt(m.groups()) for m in re.finditer(pattern, t, re.I)]
    for word, unit in [(r"([а-я]+)\s*месяц\w*", "мес"), (r"([а-я]+)\s*лет\b", "лет"), (r"([а-я]+)\s*год\w*", "год")]:
        out += ["%s %s" % (WORDNUM[m.group(1).lower()], unit) for m in re.finditer(word, t, re.I) if m.group(1).lower() in WORDNUM]
    top, now = re.search(r"до\s*(\d+(?:[.,]\d+)?)%", t, re.I), re.search(r"сейчас\s*(\d+(?:[.,]\d+)?)%", t, re.I)
    if top and now:
        out.append("%s%%→%s%%" % (now.group(1), top.group(1)))
    return "; ".join(list(dict.fromkeys(out))[:6])


def ext_dates(t, news):
    years = list(dict.fromkeys(m.group(1) for m in re.finditer(r"\b(20\d{2})\b", t)))
    phrases = [m.group(0) for m in re.finditer(r"\d{1,2}\s+(?:%s)\s*(?:20\d{2})?|с начала \w+|последн\w* (?:\d+|двенадцать|десять) лет|\b\d+\s*лет\b|[IXV]+\s*квартал|за \w+ месяцев" % MDAYS, t)]
    referenced = list(dict.fromkeys(years + phrases))[:8]
    candidates = []
    for match in re.finditer(r"(\d{1,2})\s+(%s)\s*(20\d{2})?" % MDAYS, t):
        day, month, year = match.groups()
        if not (1 <= int(day) <= 31 and month in MON):
            continue
        if year:
            candidates.append(date(int(year), MON[month], int(day)))
            continue
        base = date(news.year, MON[month], int(day))
        if base < news and (news - base).days > 45:
            base = date(news.year + 1, MON[month], int(day))
        if base >= news and re.search(r"состоится|планиру|намерен|хочет|готовит|будет|с \d", t, re.I):
            candidates.append(base)
    for match in re.finditer(r"(?<!\d)(\d{1,2})[.\-](\d{1,2})[.\-](20\d{2})(?!\d)", t):
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            candidates.append(date(year, month, day))
    future = [c for c in candidates if c >= news]
    return "; ".join(referenced), (min(future).isoformat() if future else "")


def ext_attribution(t):
    out = ["Ъ"] if re.search(r"Ъ", t) else []
    out += [name for pattern, name in [(r"ведомост", "Ведомости"), (r"reuters", "Reuters"), (r"коммерсант", "Коммерсант"), (r"блумберг|bloomberg", "Bloomberg"), (r"интерфакс", "Интерфакс"), (r"риа новости", "РИА Новости")] if re.search(pattern, t, re.I)]
    names = [n for n in EXPERTS + OFFICIALS if re.search(n, t, re.I)][:2]
    if names:
        out.append("рынок: " + ", ".join(names))
    return "; ".join(out) or "собственный разбор канала"


def ext_tier(t):
    if INSIDER.search(t):
        return "инсайдер_в_публ"
    if re.search(r"пресс-релиз|официальн\w* заявл", t, re.I):
        return "публичный факт"
    if ATTRJ.search(t) or ANON.search(t) or [n for n in EXPERTS if re.search(n, t, re.I)]:
        return "журн_разбор"
    return "публичный факт"


def ext_discussion(t):
    for sentence in re.split(r"(?<=[.!?])\s+", t.replace("\n", " ")):
        if "?" in sentence or re.search(r"вопрос|непонятно|неясно|спор|нерешен", sentence, re.I):
            return sentence.strip()[:220]
    return ""


def sigkind(t):
    checks = [("rnpk", S2.search(t) and S2v.search(t)), ("reg", S1.search(t) and (S1vS.search(t) or (S1vW.search(t) and (CORE.search(t) or OSAGO.search(t))))),
              ("dep", S1b.search(t) and S1bv.search(t)), ("san", SANC.search(t) and SANCt.search(t)), ("struct", STRUCT.search(t)),
              ("conf", CONF.search(t) and CONFv.search(t)), ("avia", S7.search(t) and S7v.search(t)), ("mkt", S8.search(t) and S8v.search(t)),
              ("cod", S9.search(t) and S9v.search(t)), ("numb", (CORE.search(t) or EXT.search(t)) and NUMBIG.search(t) and (S1.search(t) or S2.search(t)))]
    for name, cond in checks:
        if cond:
            return name
    return None


def candidate(t):
    if FLUFF.search(t) or PERSON.search(t) or INDIV.search(t):
        return False
    if (TECH.search(t) and not CORE.search(t)) or (FOREIGN.search(t) and not RUKEEP.search(t)) or not (CORE.search(t) or EXT.search(t)):
        return False
    kind = sigkind(t)
    return kind is not None and not (kind == "reg" and not (CORE.search(t) or LISTED.search(t) or NUMBIG.search(t)))


def score(t):
    checks = [(S2.search(t) and S2v.search(t), 6.5), (S1.search(t) and S1vS.search(t), 2.5), (S1.search(t) and S1vW.search(t) and (CORE.search(t) or OSAGO.search(t)), 2),
              (S1b.search(t) and S1bv.search(t), 3.5), (SANC.search(t) and SANCt.search(t), 2.5), (STRUCT.search(t), 2), (CONF.search(t) and CONFv.search(t), 3),
              (S7.search(t) and S7v.search(t), 1.5), (S8.search(t) and S8v.search(t), 1.5), (S9.search(t) and S9v.search(t), 2), (NUMBIG.search(t) and MKW.search(t), 1.5),
              (CORE.search(t), 1.5), (LISTED.search(t), 1), (OSAGO.search(t), 2.5), (re.search(r"концепц", t, re.I), 3), (ATTRJ.search(t), 1), (ANON.search(t), 1),
              (VERB.search(t), 1), (NUMMK.search(t), 0.5), (re.search(r"пресс-релиз", t, re.I), 1)]
    return sum(points for cond, points in checks if cond)


def select(t, strict):
    if not candidate(t):
        return False
    value, kind = score(t), sigkind(t)
    if kind == "dep":
        return value >= (7.5 if strict else 6.5)
    if CORE.search(t):
        return value >= (13.0 if strict else 12.0)
    if LISTED.search(t):
        if kind in ("avia", "mkt"):
            return value >= (9.0 if strict else 8.0)
        return value >= (8.5 if strict else 7.5) and kind in ("rnpk", "reg", "dep", "san", "struct", "numb", "conf", "cod")
    return value >= (14.0 if strict else 11.0)


def build(path, channel, strict, prefilter=None):
    events = []
    with open(path, encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle, delimiter=";"):
            text = row["text"]
            if prefilter and prefilter not in text.lower():
                continue
            if not select(text, strict):
                continue
            news = row["datetime"][:10]
            referenced, planned = ext_dates(text, date.fromisoformat(news))
            events.append({"news_date": news, "channel": channel, "msg_id": row["msg_id"], "org": ext_org(text), "action_type": ext_action(text),
                           "risks": ", ".join(tags(text, RISKS)[:5]), "instrument": ", ".join(tags(text, INSTR)[:4]), "values": ext_values(text),
                           "referenced_dates": referenced, "planned_date": planned, "attribution": ext_attribution(text), "availability_tier": ext_tier(text),
                           "summary": "%s: %s (%s %s) по рискам: %s. Контекст: %s. План: %s." % (
                               ext_org(text), ext_action(text), ", ".join(tags(text, INSTR)[:4]) or "рыночные условия",
                               ext_values(text) or "без чисел в публикации", ", ".join(tags(text, RISKS)[:5]) or "страховой рынок",
                               referenced or "нет дат в тексте", planned or "дата не объявлена"),
                           "discussion": ext_discussion(text), "d": date.fromisoformat(news), "sources": [channel]})
    return events


def main():
    scanned, events, stats = 0, [], []
    for rel, channel, strict, prefilter in [("data/tg/ssluchay/messages.csv", "ssluchay", False, None), ("data/tg/insurancenew/messages.csv", "insurancenew", True, None), ("data/tg/astrapress/messages.csv", "astrapress", True, "рнпк"), ("data/ukr/exilenova_plus/messages.csv", "exilenova_plus", True, "рнпк")]:
        with open(PROJECT / rel, encoding="utf-8-sig") as handle:
            data = list(csv.DictReader(handle, delimiter=";"))
        total, hits = len(data), sum("рнпк" in row["text"].lower() for row in data)
        scanned += total
        batch = build(PROJECT / rel, channel, strict, prefilter)
        events.extend(batch)
        stats.append("%s: сообщений %d, hits РНПК %d, отобрано %d" % (channel, total, hits, len(batch)))
    rows, merged = [], 0
    for event in events:
        match = next((row for row in rows if row["org"] == event["org"] and row["action_type"] == event["action_type"] and row["risks"] == event["risks"] and row["planned_date"] == event["planned_date"] and abs((row["d"] - event["d"]).days) <= 3), None)
        if match:
            merged += 1
            match["sources"] += [s for s in event["sources"] if s not in match["sources"]]
        else:
            rows.append(event)
    for row in rows:
        row["summary"] += " Источники: " + ", ".join(row["sources"]) + "."
        row.pop("d")
        row.pop("sources")
    OUTDIR.mkdir(parents=True, exist_ok=True)
    with open(OUTDIR / "rnpk_series.csv", "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(COLS)
        for row in rows:
            writer.writerow([row[c] for c in COLS])
    print("сканировано сообщений:", scanned)
    print("\n".join(stats))
    print("событий до дедупа:", len(events), "слито:", merged, "строк ряда:", len(rows))
    print("по org:", dict(collections.Counter(r["org"] for r in rows).most_common(15)))
    print("по action_type:", dict(collections.Counter(r["action_type"] for r in rows)))
    print("по tier:", dict(collections.Counter(r["availability_tier"] for r in rows)))
    print("со строкой planned_date:", sum(1 for r in rows if r["planned_date"]))


if __name__ == "__main__":
    main()
