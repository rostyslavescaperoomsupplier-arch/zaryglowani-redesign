"""Generator statycznej wersji strony Zaryglowani.

  python3 build.py fetch   pobiera treść i zdjęcia z zaryglowani.erstech.eu do content/ i assets/img/
  python3 build.py         składa stronę do dist/ z content/ i src/

Treść (teksty, ceny, FAQ, wpisy) pochodzi wyłącznie z działającej strony.
"""
import html
import json
import os
import re
import shutil
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = "https://zaryglowani.erstech.eu"
CONTENT = os.path.join(ROOT, "content")
IMG = os.path.join(ROOT, "assets", "img")
DIST = os.path.join(ROOT, "dist")
UA = {"User-Agent": "zaryglowani-static-site/1.0"}

GENERIC = ["cennik", "vouchery", "dla-firm", "urodziny", "faq", "kontakt"]
ROOM_SLUGS = {"1": "ucieczka-z-konwoju", "2": "zasypany-tunel"}

ROOMS = [
    {
        "id": "1", "slug": "ucieczka-z-konwoju", "name": "Ucieczka z konwoju", "genre": "Thriller akcji",
        "players": "2-5 osób", "time": "75 min", "diff": 4, "diff_label": "doświadczeni",
        "fear": 2, "fear_label": "napięcie", "price": 240,
        "desc": "Jako więźniowie w rozbitej furgonetce konwojowej macie 75 minut, żeby zdjąć kajdanki, dostać się do kabiny i zniknąć, zanim przyjedzie wsparcie.",
        "img": "zaryglowani-konwoj-hero-1536x900.webp",
        "alt": "Wnętrze rozbitej furgonetki konwojowej z kajdankami na podłodze",
    },
    {
        "id": "2", "slug": "zasypany-tunel", "name": "Zasypany tunel", "genre": "Przygodowy",
        "players": "2-6 osób", "time": "90 min", "diff": 3, "diff_label": "średnio zaawansowani",
        "fear": 1, "fear_label": "klimat, bez straszenia", "price": 260,
        "desc": "Stary tunel pod miastem zawala się za waszymi plecami. Macie 90 minut, lampy i cudze notatki, żeby znaleźć drugie wyjście.",
        "img": "zaryglowani-tunel-hero-1536x900.webp",
        "alt": "Zawalony tunel kolejki z drewnianymi belkami i kamieniami",
    },
]

NAV = [
    ("pokoje/", "Pokoje"),
    ("cennik/", "Cennik"),
    ("vouchery/", "Vouchery"),
    ("dla-firm/", "Dla firm"),
    ("blog/", "Blog"),
    ("kontakt/", "Kontakt"),
]

# ---------------------------------------------------------------- tekst

EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⏰-⏿️]")


def clean_text(s):
    """Usuwa półpauzy, pauzy i emoji z tekstu widocznego na stronie."""
    s = EMOJI.sub("", s)
    s = re.sub(r"(\d)\s*[–—]\s*(\d)", r"\1-\2", s)
    s = re.sub(r"\s+[–—]\s+", ", ", s)
    s = s.replace("—", ", ").replace("–", "-")
    return s


def title_text(s):
    s = EMOJI.sub("", s)
    s = re.sub(r"(\d)\s*[–—]\s*(\d)", r"\1-\2", s)
    return re.sub(r"\s+[–—|]\s+", " | ", s).replace("–", "-").replace("—", "-")


def esc(s):
    return html.escape(s, quote=True)


# ---------------------------------------------------------------- pobieranie

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def fetch():
    from bs4 import BeautifulSoup, NavigableString, Comment

    os.makedirs(CONTENT, exist_ok=True)
    os.makedirs(IMG, exist_ok=True)

    def soup_of(path):
        return BeautifulSoup(get(SITE + "/" + path).decode("utf-8"), "html.parser")

    blog = soup_of("blog/")
    posts = []
    for card in blog.select("article.wpis-karta"):
        a = card.select_one(".wpis-karta-tytul a")
        meta = [s.get_text(strip=True) for s in card.select(".wpis-karta-meta span")]
        posts.append({
            "slug": urllib.parse.urlparse(a["href"]).path.strip("/"),
            "title": clean_text(a.get_text(strip=True)),
            "desc": clean_text(card.select_one(".wpis-karta-opis").get_text(strip=True)),
            "cat": meta[0] if meta else "",
            "read": meta[1] if len(meta) > 1 else "",
            "img": card.select_one("img")["src"],
        })

    local = {"", "pokoje", "rezerwacja", "blog"} | set(GENERIC) | {"pokoje/" + s for s in ROOM_SLUGS.values()} | {p["slug"] for p in posts}

    def img_local(src):
        name = os.path.basename(urllib.parse.urlparse(src).path)
        dest = os.path.join(IMG, name)
        if not os.path.exists(dest):
            with open(dest, "wb") as f:
                f.write(get(src))
            print("  img", name)
        return "{{root}}assets/img/" + name

    def href_local(href):
        if not href or href.startswith("#") or href.startswith("mailto:") or href.startswith("tel:"):
            return href
        u = urllib.parse.urlparse(urllib.parse.urljoin(SITE + "/", href))
        if u.netloc != urllib.parse.urlparse(SITE).netloc:
            return href
        path = u.path.strip("/")
        if path in local and not u.query:
            return "{{root}}" + (path + "/" if path else "") + (("#" + u.fragment) if u.fragment else "")
        return urllib.parse.urlunparse(u)

    KEEP = {"href", "src", "alt", "scope", "open", "datetime", "colspan", "rowspan", "aria-label", "aria-current", "rel", "target", "title"}

    def clean_fragment(node):
        """Czyści fragment HTML: lokalne linki i zdjęcia, bez klas WordPressa, bez półpauz."""
        for c in node.find_all(string=lambda t: isinstance(t, Comment)):
            c.extract()
        for t in node.select("script, style, svg, noscript"):
            t.decompose()
        for a in node.select("a.rygiel"):
            label = a.select_one(".rygiel-napis")
            new = BeautifulSoup('<a class="btn btn--sod"></a>', "html.parser").a
            new["href"] = a["href"]
            new.string = label.get_text(strip=True) if label else a.get_text(strip=True)
            a.replace_with(new)
        for d in node.select("[data-src*='openstreetmap']"):
            d.replace_with(BeautifulSoup('<div class="map js-map"><button class="btn btn--sod" type="button">Pokaż mapę</button><small>Mapa OpenStreetMap ładuje się dopiero po kliknięciu.</small></div>', "html.parser"))
        for tag in node.find_all(True):
            if tag.name == "img":
                tag["src"] = img_local(tag["src"])
            if tag.name == "a" and tag.get("href"):
                tag["href"] = href_local(tag["href"])
            keep_class = tag.get("class") if tag.name == "a" and "btn" in (tag.get("class") or []) else None
            keep_class = keep_class or (["map", "js-map"] if "js-map" in (tag.get("class") or []) else None)
            tag.attrs = {k: v for k, v in tag.attrs.items() if k in KEEP or k.startswith("aria-")}
            if keep_class:
                tag["class"] = keep_class
            if tag.name == "img":
                tag["loading"] = "lazy"
        # wrapper divs without meaning
        for d in node.find_all("div"):
            if not d.attrs:
                d.unwrap()
        for s in node.find_all("span"):
            if not s.attrs:
                s.unwrap()
        for t in node.find_all(string=True):
            if isinstance(t, NavigableString) and t.strip():
                t.replace_with(clean_text(str(t)))
        out = node.decode_contents()
        out = re.sub(r"\n\s*\n+", "\n", out).strip()
        return out

    def head_meta(soup):
        title = soup.title.get_text(strip=True) if soup.title else ""
        d = soup.select_one('meta[name="description"]')
        ld = [s.string for s in soup.select('script[type="application/ld+json"]') if s.string]
        return {"title": title_text(title), "desc": clean_text(d["content"]) if d else "", "ld": ld}

    def crumbs_and_head(soup):
        h = soup.select_one("header.strona-glowa") or soup.select_one(".pokoj-hero")
        h1 = h.select_one("h1")
        lead = None
        for p in h.select("p"):
            if not p.find_parent("nav") and "artykul-meta" not in (p.get("class") or []):
                lead = clean_text(p.get_text(" ", strip=True))
                break
        return h1, lead

    pages = {}

    # strona główna (tylko meta)
    s = soup_of("")
    pages["home"] = {"meta": head_meta(s)}

    for slug in GENERIC:
        print("strona", slug)
        s = soup_of(slug + "/")
        h1, lead = crumbs_and_head(s)
        body = s.select_one("main .tresc")
        pages[slug] = {
            "meta": head_meta(s), "h1": clean_text(h1.get_text(" ", strip=True)), "lead": lead,
            "body": clean_fragment(body),
        }

    print("strona pokoje")
    s = soup_of("pokoje/")
    h1, lead = crumbs_and_head(s)
    sections = s.select("main > section")
    pages["pokoje"] = {"meta": head_meta(s), "h1": clean_text(h1.get_text(" ", strip=True)), "lead": lead,
                       "body": clean_fragment(sections[-1].select_one(".sekcja-w") or sections[-1])}

    print("strona rezerwacja")
    s = soup_of("rezerwacja/")
    h1, lead = crumbs_and_head(s)
    body = s.select_one("main .tresc")
    for w in body.select(".kalendarz, .ers-booking-widget"):
        w.decompose()
    pages["rezerwacja"] = {"meta": head_meta(s), "h1": clean_text(h1.get_text(" ", strip=True)), "lead": lead,
                           "body": clean_fragment(body)}

    for rid, slug in ROOM_SLUGS.items():
        print("pokój", slug)
        s = soup_of("pokoje/" + slug + "/")
        h1 = s.select_one(".pokoj-tytul")
        sub = h1.select_one("span")
        sub_text = clean_text(sub.get_text(" ", strip=True)) if sub else ""
        if sub:
            sub.extract()
        params = []
        for p in s.select(".parametry--pelne .parametr"):
            dd = p.select_one("dd")
            small = dd.select_one("small")
            small_t = clean_text(small.get_text(" ", strip=True)) if small else ""
            n = len(dd.select(".skala-nit.jest")) if dd.select_one(".skala") else None
            if small:
                small.extract()
            sk = dd.select_one(".skala")
            if sk:
                sk.extract()
            params.append({"dt": p.select_one("dt").get_text(strip=True), "dd": clean_text(dd.get_text(" ", strip=True)),
                           "small": small_t, "n": n})
        gallery = [{"src": img_local(f.select_one("img")["src"]), "alt": clean_text(f.select_one("img").get("alt", ""))}
                   for f in s.select(".pokoj-galeria figure")]
        note = s.select_one(".pokoj-galeria-nota")
        pages["room-" + rid] = {
            "meta": head_meta(s),
            "h1": clean_text(h1.get_text(" ", strip=True)), "sub": sub_text,
            "lead": clean_text(s.select_one(".pokoj-haslo").get_text(" ", strip=True)),
            "hero": img_local(s.select_one(".pokoj-hero-foto")["src"]),
            "params": params, "gallery": gallery,
            "note": clean_text(note.get_text(" ", strip=True)) if note else "",
            "body": clean_fragment(s.select_one(".pokoj-tresc")),
        }

    for p in posts:
        print("wpis", p["slug"])
        s = soup_of(p["slug"] + "/")
        art = s.select_one("article.artykul")
        meta = art.select_one(".artykul-meta")
        t = meta.select_one("time")
        hero = art.select_one(".artykul-foto img")
        body = art.select_one(".tresc")
        p["img"] = img_local(p["img"])
        pages["post-" + p["slug"]] = {
            "meta": head_meta(s),
            "h1": clean_text(art.select_one("h1").get_text(" ", strip=True)),
            "date": t.get_text(strip=True) if t else "", "datetime": t["datetime"] if t else "",
            "cat": p["cat"], "read": p["read"],
            "author": next((clean_text(x.get_text(strip=True)) for x in meta.select("span") if "Autor" in x.get_text()), ""),
            "hero": img_local(hero["src"]) if hero else "",
            "body": clean_fragment(body),
        }

    pages["blog"] = {"meta": head_meta(blog), "posts": posts,
                     "h1": clean_text(blog.select_one("h1").get_text(" ", strip=True)),
                     "lead": crumbs_and_head(blog)[1]}

    with open(os.path.join(CONTENT, "pages.json"), "w", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False, indent=1)
    print("zapisano content/pages.json:", len(pages), "stron")


# ---------------------------------------------------------------- szablony

LOGO = ('<svg class="logo__mark" viewBox="0 0 52 28" width="44" height="24" aria-hidden="true">'
        '<path class="logo__bar" fill="currentColor" d="M0 10h34v8H0z"/>'
        '<path fill="none" stroke="currentColor" stroke-width="3" d="M7.5 3.5h8v21h-8zM22.5 3.5h8v21h-8zM40.5 3.5h10v21h-10z"/></svg>')


def header(root, current):
    cur = ' aria-current="page"'
    links = "".join(
        f'<a href="{root}{href}"{cur if current == href else ""}>{label}</a>' for href, label in NAV)
    return f'''<header class="top" id="top">
  <div class="wrap top__in">
    <a class="logo" href="{root}" aria-label="Zaryglowani, strona główna">{LOGO}<span>Zaryglowani</span></a>
    <nav class="nav" id="nav" aria-label="Menu główne">{links}</nav>
    <a class="btn btn--sod top__cta" href="{root}rezerwacja/">Zarezerwuj</a>
    <button class="burger" aria-expanded="false" aria-controls="nav"><span></span><span></span><span class="sr">Menu</span></button>
  </div>
</header>'''


def footer(root):
    return f'''<footer class="foot">
  <div class="wrap foot__grid">
    <div>
      <p class="foot__brand">Zaryglowani</p>
      <p>Escape room w Szczecinie. Dwa pokoje na wyłączność, gry po polsku i po angielsku.</p>
    </div>
    <nav aria-label="Pokoje">
      <h2>Pokoje</h2>
      <a href="{root}pokoje/ucieczka-z-konwoju/">Ucieczka z konwoju</a>
      <a href="{root}pokoje/zasypany-tunel/">Zasypany tunel</a>
      <a href="{root}pokoje/">Porównanie pokoi</a>
      <a href="{root}cennik/">Cennik</a>
      <a href="{root}rezerwacja/">Wolne terminy</a>
    </nav>
    <nav aria-label="Informacje">
      <h2>Informacje</h2>
      <a href="{root}urodziny/">Urodziny i imprezy</a>
      <a href="{root}dla-firm/">Dla firm</a>
      <a href="{root}vouchery/">Vouchery</a>
      <a href="{root}faq/">Pytania i odpowiedzi</a>
      <a href="{root}blog/">Blog</a>
      <a href="{root}kontakt/">Kontakt i dojazd</a>
    </nav>
    <div>
      <h2>Gdzie jesteśmy</h2>
      <p>ul. Heyki<br>70-631 Szczecin<br>Kępa Parnicka</p>
      <p class="foot__hours">Codziennie 10:00-23:00, wejścia według rezerwacji</p>
    </div>
  </div>
  <div class="wrap foot__bar"><span>&copy; 2026 Zaryglowani</span><a href="#top">Do góry</a></div>
</footer>
<a class="mbar" href="{root}rezerwacja/">Zarezerwuj</a>'''


def layout(path, meta, main, current="", body_class="", og_img="zaryglowani-hero-home.webp"):
    depth = path.count("/")
    root = "../" * depth
    live = SITE + "/" + path
    ld = "".join(f'\n<script type="application/ld+json">{x}</script>' for x in meta.get("ld", []))
    base_url = "https://rostyslavescaperoomsupplier-arch.github.io/zaryglowani-redesign/"
    doc = f'''<!doctype html>
<html lang="pl" data-root="{root}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(meta["title"])}</title>
<meta name="description" content="{esc(meta["desc"])}">
<meta name="theme-color" content="#0b1c1c">
<meta name="robots" content="noindex">
<link rel="canonical" href="{live}">
<meta property="og:type" content="website">
<meta property="og:locale" content="pl_PL">
<meta property="og:site_name" content="Zaryglowani">
<meta property="og:title" content="{esc(meta["title"])}">
<meta property="og:description" content="{esc(meta["desc"])}">
<meta property="og:image" content="{base_url}assets/img/{og_img}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{root}assets/img/zaryglowani-ikona-300x300.png">
<link rel="preload" href="{root}assets/fonts/archivo-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}assets/site.css">{ld}
</head>
<body class="{body_class}">
<a class="skip" href="#tresc">Przejdź do treści</a>
{header(root, current)}
<main id="tresc">
{main}
</main>
{footer(root)}
<script src="{root}assets/site.js" defer></script>
</body>
</html>
'''
    doc = doc.replace("{{root}}", root)
    out = os.path.join(DIST, path, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)
    return out


def crumbs(items):
    lis = "".join(f'<li><a href="{h}">{esc(t)}</a></li>' if h else f'<li aria-current="page">{esc(t)}</li>' for h, t in items)
    return f'<nav class="crumbs" aria-label="Ścieżka"><ol>{lis}</ol></nav>'


def pins(n, label):
    return f'<span class="pins" style="--n:{n}" role="img" aria-label="{label}: {n} na 5"></span>'


def room_card(r, heading="h3", vt=True):
    vt_attr = f' style="view-transition-name: room-{r["id"]}"' if vt else ""
    return f'''<article class="room">
  <a class="room__media" href="{{{{root}}}}pokoje/{r["slug"]}/" tabindex="-1" aria-hidden="true">
    <img src="{{{{root}}}}assets/img/{r["img"]}" alt="{esc(r["alt"])}" loading="lazy"{vt_attr}>
  </a>
  <div class="room__body">
    <p class="genre">{r["genre"]}</p>
    <{heading}><a href="{{{{root}}}}pokoje/{r["slug"]}/">{r["name"]}</a></{heading}>
    <p>{r["desc"]}</p>
    <dl class="spec">
      <div><dt>Gracze</dt><dd>{r["players"]}</dd></div>
      <div><dt>Czas</dt><dd>{r["time"]}</dd></div>
      <div><dt>Trudność</dt><dd>{pins(r["diff"], "Trudność")}{r["diff_label"]}</dd></div>
      <div><dt>Strach</dt><dd>{pins(r["fear"], "Strach")}{r["fear_label"]}</dd></div>
    </dl>
    <div class="room__foot">
      <p class="price"><small>od</small> {r["price"]} zł <small>za grupę</small></p>
      <a class="btn btn--sod" href="{{{{root}}}}pokoje/{r["slug"]}/#rezerwacja">Zarezerwuj</a>
    </div>
  </div>
</article>'''


def booking(rooms, title="Wolne terminy", hid="h-terminy", sid="terminy", days=14):
    return f'''<section class="book" id="{sid}" aria-labelledby="{hid}">
  <div class="wrap">
    <div class="book__card" data-booking data-rooms="{rooms}" data-days="{days}">
      <div class="book__head">
        <h2 id="{hid}">{title}</h2>
        <p>Liczbę graczy i język gry wybierzecie w następnym kroku.</p>
      </div>
      <div class="days" role="tablist" aria-label="Wybierz dzień"></div>
      <div class="slots" aria-live="polite"></div>
      <p class="book__note">Kalendarz z wolnymi godzinami znajdziecie też na <a class="link" href="{SITE}/rezerwacja/">stronie rezerwacji</a>.</p>
    </div>
  </div>
</section>'''


def cta_band(text="Wybierzcie pokój, dzień i godzinę. Potwierdzenie przychodzi mailem od razu.", title="Zarezerwujcie termin"):
    return f'''<section class="band">
  <div class="wrap band__in">
    <div><h2>{title}</h2><p>{text}</p></div>
    <a class="btn btn--sod btn--lg" href="{{{{root}}}}rezerwacja/">Zarezerwuj</a>
  </div>
</section>'''


def post_row(p):
    return f'''<a class="post" href="{{{{root}}}}{p["slug"]}/">
  <img src="{p["img"]}" alt="" loading="lazy">
  <p class="post__meta">{esc(p["cat"])} &middot; {esc(p["read"])}</p>
  <h3>{esc(p["title"])}</h3>
</a>'''


def page_head(title, lead, items, extra=""):
    lead_html = f'<p class="phead__lead">{esc(lead)}</p>' if lead else ""
    return f'''<header class="phead">
  <div class="wrap">
    {crumbs(items)}
    <h1>{esc(title)}</h1>
    {lead_html}{extra}
  </div>
</header>'''


def build():
    with open(os.path.join(CONTENT, "pages.json"), encoding="utf-8") as f:
        P = json.load(f)
    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(DIST, "assets"))
    open(os.path.join(DIST, ".nojekyll"), "w").close()

    home_crumb = ("{{root}}", "Escape room Szczecin")
    posts = P["blog"]["posts"]
    room_cards = "\n".join(room_card(r) for r in ROOMS)

    # ---- strona główna
    with open(os.path.join(ROOT, "src", "home.html"), encoding="utf-8") as f:
        home = f.read()
    home = (home.replace("{{room_cards}}", room_cards)
                .replace("{{booking}}", booking("1,2"))
                .replace("{{calc}}", open(os.path.join(ROOT, "src", "calc.html"), encoding="utf-8").read())
                .replace("{{home_posts}}", "\n".join(post_row(p) for p in posts[:3])))
    layout("", P["home"]["meta"], home, body_class="is-home")

    # ---- pokoje
    p = P["pokoje"]
    main = page_head(p["h1"], p["lead"], [home_crumb, (None, "Pokoje")])
    main += f'<section class="sec sec--tight"><div class="wrap"><div class="rooms">{"".join(room_card(r, "h2") for r in ROOMS)}</div></div></section>'
    main += f'<section class="sec sec--panel"><div class="wrap prose prose--narrow">{p["body"]}</div></section>'
    main += cta_band()
    layout("pokoje/", p["meta"], main, current="pokoje/")

    # ---- pokoje: szczegóły
    cennik_body = P["cennik"]["body"]
    for r in ROOMS:
        p = P["room-" + r["id"]]
        other = next(x for x in ROOMS if x["id"] != r["id"])
        params = "".join(
            f'<div><dt>{esc(x["dt"])}</dt><dd>{pins(x["n"], x["dt"]) if x["n"] is not None else ""}{esc(x["dd"])}'
            f'{"<small>" + esc(x["small"]) + "</small>" if x["small"] else ""}</dd></div>' for x in p["params"])
        gallery = "".join(f'<figure><img src="{g["src"]}" alt="{esc(g["alt"])}" loading="lazy"></figure>' for g in p["gallery"])
        note = f'<p class="gallery__note">{esc(p["note"])}</p>' if p["note"] else ""
        m = re.search(r"<h2><a href=\"\{\{root\}\}pokoje/" + r["slug"] + r"/\">.*?</h2>.*?(<table>.*?</table>)", cennik_body, re.S)
        table = m.group(1) if m else ""
        main = f'''<header class="rhero">
  <img class="rhero__img" src="{p["hero"]}" alt="" fetchpriority="high" style="view-transition-name: room-{r["id"]}">
  <div class="rhero__shade"></div>
  <div class="wrap rhero__in">
    {crumbs([home_crumb, ("{{root}}pokoje/", "Pokoje"), (None, r["name"])])}
    <p class="genre">{esc(p["sub"])}</p>
    <h1>{esc(p["h1"])}</h1>
    <p class="rhero__lead">{esc(p["lead"])}</p>
  </div>
</header>
<div class="params"><div class="wrap"><dl>{params}</dl></div></div>
{booking(r["id"], title="Zarezerwuj termin", hid="h-rez", sid="rezerwacja")}
<section class="sec">
  <div class="wrap story">
    <div class="prose">{p["body"]}</div>
    <aside class="gallery" aria-label="Galeria pokoju">{gallery}{note}</aside>
  </div>
</section>
<section class="sec sec--panel">
  <div class="wrap price-grid price-grid--room">
    <header class="sec__head">
      <h2>Cena za grupę</h2>
      <p class="sec__lead">Cena dotyczy całej grupy i zależy od liczby graczy oraz dnia tygodnia. Pokój macie na wyłączność.</p>
      <a class="link" href="{{{{root}}}}cennik/">Cennik obu pokoi</a>
    </header>
    <div class="prose prose--table">{table}</div>
  </div>
</section>
<section class="sec">
  <div class="wrap">
    <header class="sec__head"><h2>Drugi pokój</h2></header>
    <div class="rooms rooms--single">{room_card(other, "h3")}</div>
  </div>
</section>'''
        layout(f"pokoje/{r['slug']}/", p["meta"], main, current="pokoje/", body_class="is-room",
               og_img=r["img"])

    # ---- strony ogólne
    calc = open(os.path.join(ROOT, "src", "calc.html"), encoding="utf-8").read()
    for slug in GENERIC:
        p = P[slug]
        body = p["body"].replace('<button type="button">', '<button class="btn btn--sod" type="button">')
        extra_top = ""
        if slug == "cennik":
            extra_top = f'<section class="sec sec--tight"><div class="wrap price-grid"><header class="sec__head"><h2>Policzcie sami</h2><p class="sec__lead">Wybierzcie pokój, dzień i liczbę graczy. Kwota jest za całą grupę.</p></header>{calc}</div></section>'
        main = page_head(p["h1"], p["lead"], [home_crumb, (None, p["h1"])])
        main += extra_top
        main += f'<section class="sec{" sec--panel" if extra_top else " sec--tight"}"><div class="wrap prose prose--narrow">{body}</div></section>'
        main += cta_band()
        layout(slug + "/", p["meta"], main, current=slug + "/")

    # ---- rezerwacja
    p = P["rezerwacja"]
    main = page_head(p["h1"], p["lead"], [home_crumb, (None, "Rezerwacja")])
    main += booking("1,2", days=28).replace('class="book"', 'class="book book--page"')
    main += f'<section class="sec"><div class="wrap prose prose--narrow">{p["body"]}</div></section>'
    layout("rezerwacja/", p["meta"], main, body_class="is-booking")

    # ---- blog
    p = P["blog"]
    first, rest = posts[0], posts[1:]
    feature = f'''<a class="feature" href="{{{{root}}}}{first["slug"]}/">
  <img src="{first["img"]}" alt="" loading="lazy">
  <div><p class="post__meta">{esc(first["cat"])} &middot; {esc(first["read"])}</p><h2>{esc(first["title"])}</h2><p>{esc(first["desc"])}</p></div>
</a>'''
    grid = "".join(f'''<a class="card" href="{{{{root}}}}{x["slug"]}/">
  <img src="{x["img"]}" alt="" loading="lazy">
  <p class="post__meta">{esc(x["cat"])} &middot; {esc(x["read"])}</p>
  <h3>{esc(x["title"])}</h3>
  <p>{esc(x["desc"])}</p>
</a>''' for x in rest)
    main = page_head(p["h1"], p["lead"], [home_crumb, (None, "Blog")])
    main += f'<section class="sec sec--tight"><div class="wrap">{feature}<div class="cards">{grid}</div></div></section>'
    layout("blog/", p["meta"], main, current="blog/")

    for i, x in enumerate(posts):
        p = P["post-" + x["slug"]]
        more = [y for y in posts if y["slug"] != x["slug"]][:3]
        hero = f'<div class="wrap post-hero"><img src="{p["hero"]}" alt="" fetchpriority="high"></div>' if p["hero"] else ""
        meta_line = " &middot; ".join(esc(v) for v in [p["cat"], p["date"], p["read"]] if v)
        main = page_head(p["h1"], "", [home_crumb, ("{{root}}blog/", "Blog"), (None, p["h1"])],
                         extra=f'<p class="phead__meta">{meta_line}</p>')
        main += hero
        main += f'<article class="sec sec--tight"><div class="wrap prose prose--narrow">{p["body"]}</div></article>'
        main += cta_band()
        main += f'<section class="sec"><div class="wrap"><header class="sec__head"><h2>Czytaj dalej</h2></header><div class="posts">{"".join(post_row(y) for y in more)}</div></div></section>'
        layout(x["slug"] + "/", p["meta"], main, current="blog/", body_class="is-post")

    # 404
    layout("404/", {"title": "Nie ma takiej strony | Zaryglowani", "desc": ""},
           '<header class="phead"><div class="wrap"><h1>Te drzwi są zamknięte</h1><p class="phead__lead">Strony nie ma pod tym adresem.</p><p><a class="btn btn--sod" href="{{root}}">Strona główna</a></p></div></header>')
    shutil.move(os.path.join(DIST, "404", "index.html"), os.path.join(DIST, "404.html"))
    os.rmdir(os.path.join(DIST, "404"))
    # 404 lives at root, so links must not be relative
    p404 = os.path.join(DIST, "404.html")
    s = open(p404, encoding="utf-8").read().replace('data-root="../"', 'data-root="/zaryglowani-redesign/"').replace('"../', '"/zaryglowani-redesign/')
    open(p404, "w", encoding="utf-8").write(s)

    # kontrola: zero półpauz i pauz w widocznym tekście
    bad = []
    for dp, _, fs in os.walk(DIST):
        for fn in fs:
            if fn.endswith(".html"):
                t = open(os.path.join(dp, fn), encoding="utf-8").read()
                vis = re.sub(r"<script.*?</script>", "", t, flags=re.S)
                vis = re.sub(r"<[^>]+>", " ", vis)
                if "—" in vis or "–" in vis:
                    bad.append(os.path.relpath(os.path.join(dp, fn), DIST))
    print("dist gotowy", "| półpauzy w:" if bad else "", " ".join(bad))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "fetch":
        fetch()
    else:
        build()
