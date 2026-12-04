import os
import re
import json
import html
import datetime
import feedparser

FEED_URL = "https://www.brunorachiele.it/feeds/posts/default?alt=rss"
SITE_DOMAIN = "https://stories.brunorachiele.it"
RETENTION_DAYS = 45

BG_MAP = {
    "sondaggi": "https://static.brunorachiele.it/st-sondaggi.png",
    "rassegna": "https://static.brunorachiele.it/st-rassegna.png",
    "primepagine": "https://static.brunorachiele.it/st-primepagine.png",
    "generico": "https://static.brunorachiele.it/st-generico.jpg"
}

MESI_IT = {
    1: "Gennaio", 2: "Febbraio", 3: "Marzo", 4: "Aprile",
    5: "Maggio", 6: "Giugno", 7: "Luglio", 8: "Agosto",
    9: "Settembre", 10: "Ottobre", 11: "Novembre", 12: "Dicembre"
}

def clean_slug(title):
    slug = re.sub(r'[^\w\s-]', '', title.lower())
    return re.sub(r'[-\s]+', '-', slug).strip('-')[:80]

def clean_summary(raw_html):
    text = re.sub(r'<[^>]+>', ' ', raw_html)
    text = html.unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    return (text[:175] + "...") if len(text) > 178 else text

def get_bg_and_tag(title):
    t = title.lower()
    if "sondagg" in t:
        return BG_MAP["sondaggi"], "Sondaggi"
    elif "rassegna" in t:
        return BG_MAP["rassegna"], "Rassegna Stampa"
    elif "prima pagina" in t or "prime pagine" in t:
        return BG_MAP["primepagine"], "Prime Pagine"
    return BG_MAP["generico"], "Notizie"

def main():
    with open("story_template.html", "r", encoding="utf-8") as f:
        template = f.read()

    os.makedirs("stories", exist_ok=True)
    now = datetime.datetime.now(datetime.timezone.utc)
    date_it = f"{now.day} {MESI_IT[now.month]} {now.year}"

    # 1. GENERAZIONE AUTOMATICA PAGINA STATICA PRIME PAGINE
    pp_slug = "prime-pagine-dei-giornali"
    pp_url = f"{SITE_DOMAIN}/stories/{pp_slug}.html"
    pp_html = (
        template
        .replace("{{TITOLO_POST}}", "Prime Pagine dei Giornali di Oggi")
        .replace("{{LINK_POST}}", "https://www.brunorachiele.it/p/prime-pagine-dei-giornali.html")
        .replace("{{URL_STORIA}}", pp_url)
        .replace("{{DESCRIZIONE_POST}}", "Sfoglia tutte le prime pagine dei principali quotidiani nazionali e sportivi in edicola oggi.")
        .replace("{{DATA_POST}}", date_it)
        .replace("{{CATEGORIA_TAG}}", "Prime Pagine")
        .replace("{{IMMAGINE_BG}}", BG_MAP["primepagine"])
    )
    with open(f"stories/{pp_slug}.html", "w", encoding="utf-8") as f:
        f.write(pp_html)

    # 2. GENERAZIONE DA FEED RSS PER GLI ULTIMI 10 ARTICOLI
    feed = feedparser.parse(FEED_URL)
    if feed.entries:
        for entry in feed.entries[:10]:
            title = html.escape(entry.title.strip())
            link = entry.link.strip()
            summary = html.escape(clean_summary(entry.get("summary", entry.title)))
            slug = clean_slug(entry.title)
            story_url = f"{SITE_DOMAIN}/stories/{slug}.html"
            bg_url, tag_label = get_bg_and_tag(entry.title)

            story_html = (
                template
                .replace("{{TITOLO_POST}}", title)
                .replace("{{LINK_POST}}", link)
                .replace("{{URL_STORIA}}", story_url)
                .replace("{{DESCRIZIONE_POST}}", summary)
                .replace("{{DATA_POST}}", date_it)
                .replace("{{CATEGORIA_TAG}}", tag_label)
                .replace("{{IMMAGINE_BG}}", bg_url)
            )

            with open(f"stories/{slug}.html", "w", encoding="utf-8") as f:
                f.write(story_html)

    # 3. PULIZIA FILE PIU VECCHI DI 45 GIORNI (preservando sempre le Prime Pagine)
    cutoff = now.timestamp() - (RETENTION_DAYS * 86400)
    active_files = []
    for fname in sorted(os.listdir("stories"), key=lambda x: os.path.getmtime(f"stories/{x}"), reverse=True):
        if not fname.endswith(".html"):
            continue
        fpath = f"stories/{fname}"
        if fname != "prime-pagine-dei-giornali.html" and os.path.getmtime(fpath) < cutoff:
            os.remove(fpath)
        else:
            active_files.append(fname)

    # 4. GENERAZIONE SITEMAP.XML PER GOOGLE SEARCH CONSOLE
    urls_xml = []
    for fname in active_files:
        lastmod = datetime.datetime.fromtimestamp(os.path.getmtime(f"stories/{fname}"), tz=datetime.timezone.utc).strftime("%Y-%m-%d")
        urls_xml.append(f"  <url><loc>{SITE_DOMAIN}/stories/{fname}</loc><lastmod>{lastmod}</lastmod></url>")

    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls_xml) + "\n</urlset>"
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap)

    # 5. GENERAZIONE STORIES.JSON PER IL CAROSELLO SU BLOGGER
    latest_items = [
        {
            "title": "Prime Pagine dei Giornali di Oggi",
            "tag": "Prime Pagine",
            "story_url": pp_url,
            "article_url": "https://www.brunorachiele.it/p/prime-pagine-dei-giornali.html",
            "cover": BG_MAP["primepagine"]
        }
    ]
    if feed.entries:
        for entry in feed.entries[:8]:
            slug = clean_slug(entry.title)
            if os.path.exists(f"stories/{slug}.html"):
                bg_url, tag_label = get_bg_and_tag(entry.title)
                latest_items.append({
                    "title": entry.title.strip(),
                    "tag": tag_label,
                    "story_url": f"{SITE_DOMAIN}/stories/{slug}.html",
                    "article_url": entry.link.strip(),
                    "cover": bg_url
                })

    with open("stories.json", "w", encoding="utf-8") as f:
        json.dump(latest_items, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
