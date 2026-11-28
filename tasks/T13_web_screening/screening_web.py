import csv, json, re, ssl, time, urllib.error, urllib.request
from html import unescape
from pathlib import Path
STEND = Path(__file__).resolve().parents[4]
UKR = STEND / "projects" / "2026-11_ru-terrorism" / "work" / "ukrosint"; PAGES = UKR / "pages"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
MONTHS = {"Jan":"01","Feb":"02","Mar":"03","Apr":"04","May":"05","Jun":"06","Jul":"07","Aug":"08","Sep":"09","Oct":"10","Nov":"11","Dec":"12"}
STRIKE = r"удар|уражен|ураж|атак|взрыв|вибух|пожар|пожеж|разруш|уничтож|знищ|поражен|пораз|пошкодж|повред|пала|палає|горит|горять|блекаут|знеструм|вогонь|огонь|розгром|разгром"
RFOBJ = r"НПЗ|ЛВДС|нафтоперекачувальн|аэродром|аеродром|ГРЭС|ГРЕС|ТЭЦ|ТЕЦ|ТЭС|ТЕС|завод|арсенал|склад|баз[аи]|мост|электростанц|електростанц|хранилищ|сховище|нефтебаз|нафтобаз|порт|резервуар|цех|комплекс|объект|об'єкт|нафтоперероб|нефтеперероб|рафинар|паливосховище|топливосхран|командн\w* пункт|пункт управл\w*"
RFGEO = r"РФ|росс|росі|russia|Росія|Белгород|Бєлгород|Курск|Курськ|Краснодар|Кубан|Ростов|Волгоград|Саратов|Самар|Татарстан|Башкортостан|Ставрополь|Крым|Крим|Севастополь|Смоленск|Москв|Рязан|Брянск|Воронеж|Липецк|Туль|Иванов|Мурман|Пермь|Оренбург|Орёл|Орел|Орл|Астрахань|Тамбов|Новосибирск|Екатеринбург|Нижнекамск|Туймаз|Невинномысск|Стерлитамак|Салават|Анапа|Тюмень|Сызрань|Новошахтинск|Куйбышев|Кириш|Ильск|Афипск|Мариновк|Субханкул|Саваслейк|Орешник|Рубикон|Омск|Омськ|Воткинск"
UAEX = r"по Украине|по Укра|в Украине|в Україн|областей Украины|областей України|Украины|України|Украину|Україну|Одес|Харьков|Харків|Запорож|Запоріж|Киев|Київ|Днепр|Дніпр|Полтав|Херсон|Херсонськ|Никола|Микола|Крив|Гуляйпол|Житомир|Чернигов|Черніг|Сумск|Сумська|Волновах|Хмельниц|Луганск|Луганськ|Донецк|Донецьк|ДТЭК|Укрэнерго|Укренерго|Одеськ|Полтавськ|Полтавск|Запорізьк|Запорожск|Харьковск|Харківськ|Дніпропетров|Днепропетров|Киевск|Київськ|Николаев|Миколаїв"
OBJRE = re.compile(r"(?<![а-яёa-z])нпз(?![а-яёa-z])|лвдс|нафтоперекачувальн\w*|аэродром|аеродром|грэс|грес|тэц|тец|\bт[эе]с[аи]?\b|завод|арсенал|склад|баз[аиі](?!р|й)|мост|электростанц\w*|електростанц\w*|хранилищ\w*|сховищ\w*|нефтебаз\w*|нафтобаз\w*|(?<![а-яёa-z])порт(а|у|е|ом|я|ю)?(?![а-яёa-z])|резервуар\w*|цех|комплекс|объект|об'єкт|нафтоперероб\w*|нефтеперероб\w*|рафинар\w*|паливосховище|топливосхран|командн\w* пункт|пункт управл\w*", re.I)
REGRE = re.compile(r"белгород\w*|бєлгород\w*|курск\w*|курськ\w*|краснодар\w*|ростов\w*|волгоград\w*|саратов\w*|самар\w*|татарстан|башкортостан|ставрополь\w*|крым|крим|севастополь|смолен\w*|москв\w*|рязан\w*|брян\w*|воронеж\w*|липецк\w*|липецьк\w*|туль\w*|иванов\w*|мурман\w*|перм\w*|оренбург\w*|орл\w*|астрахан\w*|тамбов\w*|новосибир\w*|свердлов\w*|нижегород\w*|кубан|сызрань|новошахтинск|куйбышев|кириш|ильск|ільськ|афипск|афіпськ|мариновк|субханкул|саваслейк|невинномысск|стерлитамак|салават|туймаз|нижнекамск|анапа|тюмен\w*|омск\w*|омськ\w*|воткин\w*|удмурт\w*|туль\w*", re.I)
WEAPRE = re.compile(r"шахед|geran|герань|fpv|дрон\w*|бпла|ракет\w*|нептун|neptun|крилат\w*|баллистич\w*|балістичн\w*|іскандер|iskander|кинжал|кінджал|х-101|х-555|ту-95|су-34|фламинго|flamingo|молн\w*|himars|storm shadow|scalp|с-300|с-400|пво|зенитн\w*|зенітн\w*", re.I)
DMGRE = re.compile(r"пожар\w*|пожеж\w*|пала\w*|палає|горит\w*|горять|вибух\w*|взрыв\w*|пошкодж\w*|поражен\w*|пораз\w*|уничтож\w*|знищ\w*|руйн\w*|разруш\w*|загинул\w*|постражд\w*|травм\w*|резервуар\w*|розлив\w*|отключ\w*|відключ\w*|знеструм\w*|блекаут|зупин\w*|разлив\w*", re.I)
VERRE = re.compile(r"генштаб|генеральний штаб|гш зсу|гур|сбу|ок «південь|osint|монитор\w*|спутников\w*|супутников\w*|супутникові знімки|супутникові|відео|фото|fire point|deepstate|reuters|isw|розвідк\w*|підтвердження", re.I)
NORMREG = {"курск":"Курская обл.","курськ":"Курська обл.","крым":"Крым","крим":"Крим","кубан":"Краснодарский край","краснодар":"Краснодарский край","ростов":"Ростовская обл.","волгоград":"Волгоградская обл.","самар":"Самарская обл.","куйбышев":"Самарская обл.","саратов":"Саратовская обл.","ставрополь":"Ставропольский край","невинномысск":"Ставропольский край","башкортостан":"Башкортостан","стерлитамак":"Башкортостан","туймаз":"Башкортостан","салават":"Башкортостан","смолен":"Смоленская обл.","белгород":"Белгородская обл.","бєлгород":"Белгородская обл.","брян":"Брянская обл.","орл":"Орловская обл.","сызрань":"Самарская обл.","новошахтинск":"Ростовская обл.","мариновк":"Волгоградская обл.","саваслейк":"Нижегородская обл.","нижегород":"Нижегородская обл.","нижнекамск":"Татарстан","ильск":"Краснодарский край","ільськ":"Краснодарский край","афипск":"Краснодарский край","афіпськ":"Краснодарский край","субханкул":"Башкортостан","тамбов":"Тамбовская обл.","липецк":"Липецкая обл.","липецьк":"Липецкая обл.","воронеж":"Воронежская обл.","рязан":"Рязанская обл.","тюмен":"Тюменская обл.","астрахан":"Астраханская обл.","перм":"Пермский край","мурман":"Мурманская обл.","иванов":"Ивановская обл.","новосибир":"Новосибирская обл.","свердлов":"Свердловская обл.","оренбург":"Оренбургская обл.","севастополь":"Севастополь","татарстан":"Татарстан","анапа":"Краснодарский край","москв":"Москва","омск":"Омская обл.","омськ":"Омская обл.","воткин":"Удмуртия (Воткинск)","удмурт":"Удмуртия","туль":"Тульская обл."}
SOURCES = [
 dict(slug="militarnyi", name="Милитарный", domain="militarnyi.com", root="https://militarnyi.com/uk/", probes=["/uk/feed/","/uk/news/feed/","/uk/articles/feed/","/wp-json/wp/v2/search?search=%D0%9D%D0%9F%D0%97"], feed="https://militarnyi.com/uk/news/feed/", rss=True, cap=9, note="302 root->/uk/; Cloudflare; WordPress+Jetpack; server-rendered; JS-only: нет; язык uk; RSS /uk/feed/ всего 3 записи (stale 13-23.11), category feeds /uk/{news,articles,blogs}/feed/ по 50 item; WP REST /wp-json/wp/v2/search работает; поиск /uk/?s= server-rendered; sitemap.xml индекс; архив /uk/news/page/N/"),
 dict(slug="defense-express", name="Defense Express", domain="defense-express.com", root="https://defense-express.com/", probes=[], note="DNS не резолвится с хоста (curl exit 6, getaddrinfo failed), 2 попытки 26.11.2026; не открылся; контент не проверен"),
 dict(slug="zn", name="Зеркало недели", domain="zn.ua", root="https://zn.ua/", probes=["/ukr/rss/full.rss","/ukr/war/","/ukr/search/?query=aerodrom"], feed="https://zn.ua/ukr/rss/full.rss", lists=["https://zn.ua/ukr/war/"], lp=r'<a[^>]+href="(/ukr/[^"]+\.html)"[^>]*>(.*?)</a>', loose=True, note="Cloudflare; server-rendered; язык uk; RSS /ukr/rss/full.rss (25 item, полный текст, за 1 день); листинг /ukr/war/ server-rendered, пагинация ?page=2 возвращает тот же HTML, /page/2/ не работает; поиск /ukr/search JS-only (1 ссылка); статьи: JSON-LD datePublished; глубина архива через RSS ограничена"),
 dict(slug="nv", name="NV", domain="nv.ua", root="https://nv.ua/", probes=["/rss/","/feed"], note="403 Cloudflare JS-challenge ('Just a moment...') на корне, /feed, /api; /rss/ отдаёт SPA-оболочку (200 text/html, 0 item); контент недоступен без JS; антибот не обходим; язык ru; не пригоден без JS-рендеринга"),
 dict(slug="up", name="Украинская правда", domain="up.ua", root="https://up.ua/", probes=[], note="DNS не резолвится с хоста (curl exit 6, getaddrinfo failed), 2 попытки 26.11.2026; фактический домен при редиректе не уточнён - корень не открывается; контент не проверен"),
 dict(slug="rbc", name="РБК-Украина", domain="rbc.ua", root="https://rbc.ua/", probes=[], feed="https://www.rbc.ua/static/rss/all.rus.rss.xml", rss=True, cap=8, note="302 rbc.ua->www.rbc.ua; Cloudflare; server-rendered; язык ru; RSS /static/rss/all.rus.rss.xml 8.4 МБ, 594 item, полный текст, ~2.5 суток; статьи: JSON-LD datePublished; JS-only: нет"),
 dict(slug="deepstatemap", name="DeepState", domain="deepstatemap.live", root="https://deepstatemap.live/", probes=["/api/history/public","/api/history/last","/api/firms","/news"], note="Cloudflare; корень - SPA-оболочка Leaflet (JS-only, ссылка enablejavascript.io); API без ключа на том же домене: /api/history/public (1819 событий 2022-2026, uk+en, якоря на карту, цитирует ГШ ЗСУ), /api/history/last (линия фронта GeoJSON), /api/firms (тепловые точки), /api/seb (станции), /api/feature-flags; search.deepstatemap.live - геокодер; /news и /api/ 404; язык uk"),
 dict(slug="glavred", name="Главред", domain="glavred.info", root="https://glavred.info/", probes=["/rss/","/war","/front","/archive/20251115"], feed="https://glavred.info/rss/", lists=["https://glavred.info/war","https://glavred.info/front"], lp=r'href="(https://glavred\.info/[a-z]+/[^"]+\.html)"[^>]*>\s*([^<]{15,})', cap=8, note="Cloudflare; server-rendered; язык ru (есть uk-версия статей); RSS /rss/ (30 item); листинги /war /front /energy /analytics server-rendered; архив /archive/YYYYMMDD отдаёт листинги (проверены 2023-06-15...2026-11-26); статьи: JSON-LD datePublished, автор, рубрика; JS-only: нет"),
]
def get(url):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30, context=CTX) as resp:
            return resp.status, resp.geturl(), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, url, err.read()
    except Exception as err:
        return 0, url, ("ERR " + str(err)).encode()
def clean(t):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()
def titleOf(h):
    m = re.search(r"<title[^>]*>(.*?)</title>", h, re.S)
    return clean(m.group(1))[:160] if m else ""
def textOf(h):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", h, flags=re.S | re.I)
    return clean(t)
def metaDate(h):
    m = re.search(r'property="article:published_time" content="([^"]+)"|"datePublished"\s*:\s*"([^"]+)"', h)
    return (m.group(1) or m.group(2))[:16].replace("T", " ") if m else ""
def normDate(raw):
    m = re.match(r"\w{3}, (\d{2}) (\w{3}) (\d{4})|(\d{4}-\d{2}-\d{2})", raw or "")
    if not m:
        return (raw or "")[:16]
    return m.group(4) if m.group(4) else "%s-%s-%s" % (m.group(3), MONTHS.get(m.group(2), "??"), m.group(1))
def feedItems(body):
    out = []
    for block in re.findall(r"<item>(.*?)</item>", body.decode("utf-8", "replace"), re.S):
        g = lambda tag: (lambda m: clean(m.group(1)) if m else "")(re.search(r"<%s>(.*?)</%s>" % (tag, tag), block, re.S))
        out.append(dict(title=g("title"), link=g("link"), date=g("pubDate")))
    return out
def extract(t, full):
    tl = t.lower()
    def hits(pat, norm=None):
        vals = []
        for m in re.finditer(pat, tl):
            v = m.group(0).lower()
            if norm:
                v2 = norm.get(v)
                if v2 is None:
                    for k in norm:
                        if v.startswith(k):
                            v2 = norm[k]
                            break
                v = v2 or v
            if v not in vals:
                vals.append(v)
        return ";".join(vals[:6])
    ver = ";".join(sorted(set(m.group(0).lower() for m in re.finditer(VERRE, full.lower())))[:6])
    return hits(OBJRE), hits(REGRE, NORMREG), hits(WEAPRE), hits(DMGRE), ver
def passTitle(title, loose):
    tl = (title or "").lower()
    if not re.search(STRIKE, tl, re.I) or not re.search(RFGEO, tl, re.I) or re.search(UAEX, tl, re.I):
        return False
    return loose or bool(re.search(RFOBJ, tl, re.I))
def harvest(src):
    out, seen = [], set()
    def add(title, url, date):
        u = url.split("?")[0]
        if u in seen or not passTitle(title or "", src.get("loose", False)):
            return
        seen.add(u)
        out.append(dict(title=clean(title), url=u, date=date))
    if src.get("rss"):
        st, fin, body = get(src["feed"])
        for it in feedItems(body):
            add(it["title"], it["link"], it["date"])
    for lst in src.get("lists", []):
        for u, t in re.findall(src["lp"], get(lst)[2].decode("utf-8", "replace"), re.S):
            add(t, u if u.startswith("http") else "https://zn.ua" + u, "")
    if src["slug"] == "militarnyi":
        for u, t in re.findall(r'href="(https://militarnyi\.com/uk/news/[a-z0-9\-]+/)"[^>]*>\s*(?:<[^>]+>\s*)*([^<]{15,200})<', get("https://militarnyi.com/uk/?s=%D0%9D%D0%9F%D0%97")[2].decode("utf-8", "replace")):
            add(t, u, "")
    return out
def deepstateCandidates(sp):
    st, fin, body = get("https://deepstatemap.live/api/history/public")
    (sp / "api_history_public.json").write_bytes(body)
    (sp / "api_firms.json").write_bytes(get("https://deepstatemap.live/api/firms")[2])
    out = []
    for e in json.loads(body.decode("utf-8", "replace")):
        desc = e.get("description") or ""
        anchor = re.search(r'href="(https://deepstatemap\.live/#[^"]+)"', desc)
        if re.search(r"курськ", desc, re.I):
            out.append(dict(title=clean(desc)[:80], url=anchor.group(1) if anchor else "https://deepstatemap.live/api/history/public", date=(e.get("createdAt") or "")[:10], text=clean(desc)))
    return out[:3]
def main():
    PAGES.mkdir(parents=True, exist_ok=True)
    accessRows, sampleRows = [], []
    for src in SOURCES:
        sp = PAGES / src["slug"]
        sp.mkdir(parents=True, exist_ok=True)
        st, fin, body = get(src["root"])
        h = body.decode("utf-8", "replace")
        (sp / "root.html").write_bytes(body) if st and body else (sp / "error.txt").write_text("GET %s -> %s %s" % (src["root"], st, h[:500]), encoding="utf-8")
        if src.get("feed"):
            stf, finf, bodyf = get(src["feed"]); (sp / "feed.xml").write_bytes(bodyf) if stf == 200 and bodyf else None
        probeStr = " ".join("%s=%s" % (pr.split("?")[0].rstrip("/").split("/")[-1] or pr, get(pr if pr.startswith("http") else src["root"].rstrip("/") + pr)[0]) for pr in src["probes"])
        accessRows.append([src["domain"], st if st else "000", re.sub(r"^https?://", "", fin).split("/")[0] if st else "-", titleOf(h) if st else "-", src["note"] + (" | probes: " + probeStr if probeStr else "")])
        cands = deepstateCandidates(sp) if src["slug"] == "deepstatemap" else harvest(src)
        excerpts, saved = [], 0
        for cand in cands[: src.get("cap", 7)]:
            st2, fin2, body2 = (200, None, b"") if cand.get("text") else get(cand["url"])
            if st2 != 200:
                continue
            ah = body2.decode("utf-8", "replace") if not cand.get("text") else ""
            text = cand.get("text") or textOf(ah)
            date = cand.get("date") or metaDate(ah)
            obj, reg, weap, dmg, ver = extract((cand.get("title") or "") + " " + text[:1500], (cand.get("title") or "") + " " + text)
            sampleRows.append([src["name"], cand["url"], normDate(date), obj, reg, weap, dmg, "uk" if len(re.findall(r"[іїєґІЇЄҐ]", text)) > len(re.findall(r"[ыэёЪЫЭЁ]", text)) else "ru", ver])
            excerpts.append("## %s\n%s\nexcerpt: %s\nobjects=%s | region=%s | weapon=%s | damage=%s | verified=%s\n" % (cand["url"], (cand.get("title") or "")[:150], text[:400], obj, reg, weap, dmg, ver))
            if not cand.get("text") and saved < 2:
                (sp / ("art_%02d.html" % (saved + 1))).write_bytes(body2)
                saved += 1
            time.sleep(0.3)
        (sp / "excerpts.md").write_text("# %s (%s)\n\n" % (src["name"], src["domain"]) + "\n".join(excerpts), encoding="utf-8") if excerpts else None
        time.sleep(0.3)
    with open(UKR / "access_check_web.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t"); w.writerow(["domain", "http_status", "final_domain", "title", "note"]); w.writerows(accessRows)
    with open(UKR / "web_sample.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(["source", "url", "date", "objects_mentioned", "region_mentioned", "weapon", "damage", "language", "verified_by"]); w.writerows(sampleRows)
    print("access rows: %d, sample rows: %d" % (len(accessRows), len(sampleRows)))
main()
