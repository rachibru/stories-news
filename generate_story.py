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
    return (text[:210] + "...") if len(text) > 213 else text

def get_style_by_title(title):
    t = title.lower()
    if "sondagg" in t:
        return BG_MAP["sondaggi"], "Sondaggi", "#dc2626"
    elif "rassegna" in t:
        return BG_MAP["rassegna"], "Rassegna Stampa", "#0b4a9f"
    elif "prima pagina" in t or "prime pagine" in t:
        return BG_MAP["primepagine"], "Prime Pagine", "#047857"
    return BG_MAP["generico"], "Notizie", "#0b4a9f"

def extract_post_image(entry, fallback_bg):
    raw_content = entry.get("summary", "")
    if "content" in entry and entry.content:
        raw_content += " " + entry.content[0].get("value", "")
    matches = re.findall(r'<img[^>]+src=["\']([^"\']+\.(?:jpg|jpeg|png|webp))["\']', raw_content, re.I)
    for img_url in matches:
        if any(skip in img_url.lower() for skip in ["logo", "icon", "favicon", "badge", "s72-c"]):
            continue
        img_url = re.sub(r'/s\d+(-c)?/', '/s1600/', img_url)
        img_url = re.sub(r'/w\d+-h\d+(-c)?/', '/s1600/', img_url)
        return img_url
    return fallback_bg

def main():
    with open("story_template.html", "r", encoding="utf-8") as f:
        template = f.read()

    os.makedirs("stories", exist_ok=True)
    now = datetime.datetime.now(datetime.timezone.utc)
    date_it = f"{now.day} {MESI_IT[now.month]} {now.year}"
    date_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1. GENERAZIONE AUTOMATICA PAGINA STATICA PRIME PAGINE
    pp_slug = "prime-pagine-dei-giornali"
    pp_url = f"{SITE_DOMAIN}/stories/{pp_slug}.html"
    pp_html = (
        template
        .replace("{{TITOLO_POST}}", "Prime Pagine dei Giornali di Oggi")
        .replace("{{LINK_POST}}", "https://www.brunorachiele.it/p/prime-pagine-dei-giornali.html")
        .replace("{{URL_STORIA}}", pp_url)
        .replace("{{DESCRIZIONE_POST}}", "Sfoglia tutte le prime pagine dei principali quotidiani nazionali, economici e sportivi in edicola oggi.")
        .replace("{{DATA_POST}}", date_it)
        .replace("{{DATA_ISO}}", date_iso)
        .replace("{{CATEGORIA_TAG}}", "Prime Pagine")
        .replace("{{ACCENT_COLOR}}", "#047857")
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
            default_bg, tag_label, accent_color = get_style_by_title(entry.title)
            final_bg = extract_post_image(entry, default_bg)

            entry_iso = date_iso
            if getattr(entry, "published_parsed", None):
                entry_dt = datetime.datetime(*entry.published_parsed[:6], tzinfo=datetime.timezone.utc)
                entry_iso = entry_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

            story_html = (
                template
                .replace("{{TITOLO_POST}}", title)
                .replace("{{LINK_POST}}", link)
                .replace("{{URL_STORIA}}", story_url)
                .replace("{{DESCRIZIONE_POST}}", summary)
                .replace("{{DATA_POST}}", date_it)
                .replace("{{DATA_ISO}}", entry_iso)
                .replace("{{CATEGORIA_TAG}}", tag_label)
                .replace("{{ACCENT_COLOR}}", accent_color)
                .replace("{{IMMAGINE_BG}}", final_bg)
            )

            with open(f"stories/{slug}.html", "w", encoding="utf-8") as f:
                f.write(story_html)

    # 3. PULIZIA FILE PIU VECCHI DI 45 GIORNI
    cutoff = now.timestamp() - (RETENTION_DAYS * 86400)
    active_files = []
    for fname in sorted(os.listdir("stories"), key=lambda x: os.path.getmtime(f"stories/{x}"), reverse=True):
        if not fname.endswith(".html") or fname == "index.html":
            continue
        fpath = f"stories/{fname}"
        if fname != "prime-pagine-dei-giornali.html" and os.path.getmtime(fpath) < cutoff:
            os.remove(fpath)
        else:
            active_files.append(fname)

    # 4. GENERAZIONE SITEMAP.XML
    urls_xml = []
    for fname in active_files:
        lastmod = datetime.datetime.fromtimestamp(os.path.getmtime(f"stories/{fname}"), tz=datetime.timezone.utc).strftime("%Y-%m-%d")
        urls_xml.append(f"  <url><loc>{SITE_DOMAIN}/stories/{fname}</loc><lastmod>{lastmod}</lastmod></url>")

    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls_xml) + "\n</urlset>"
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap)

    # 5. GENERAZIONE STORIES.JSON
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
                default_bg, tag_label, _ = get_style_by_title(entry.title)
                latest_items.append({
                    "title": entry.title.strip(),
                    "tag": tag_label,
                    "story_url": f"{SITE_DOMAIN}/stories/{slug}.html",
                    "article_url": entry.link.strip(),
                    "cover": extract_post_image(entry, default_bg)
                })

    with open("stories.json", "w", encoding="utf-8") as f:
        json.dump(latest_items, f, ensure_ascii=False, indent=2)

    # 6. GENERAZIONE PAGINA INDICE SEO (index.html e stories/index.html)
    cards_html = []
    for item in latest_items:
        tag_esc = html.escape(item["tag"])
        title_esc = html.escape(item["title"])
        cards_html.append(f"""
        <article class="card">
          <a href="{item['story_url']}" title="{title_esc}">
            <div class="thumb">
              <img src="{item['cover']}" alt="{title_esc}" loading="lazy">
              <span class="tag">{tag_esc}</span>
            </div>
            <h2>{title_esc}</h2>
          </a>
        </article>""")

    archive_links = []
    for fname in active_files:
        slug_label = fname.replace(".html", "").replace("-", " ").title()
        archive_links.append(f'<li><a href="{SITE_DOMAIN}/stories/{fname}">{html.escape(slug_label)}</a></li>')

    index_page = f"""<!doctype html>
<html lang="it">
<head>
  <meta charset="utf-8">
  <title>Web Stories | brunorachiele.it</title>
  <meta name="description" content="Tutte le Web Stories, le Prime Pagine dei giornali, i sondaggi politici e le ultime notizie di brunorachiele.it in formato visivo.">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta property="og:site_name" content="brunorachiele.it">
  <link rel="canonical" href="{SITE_DOMAIN}/">
  <link rel="icon" type="image/png" href="https://static.brunorachiele.it/logo.png">
  <link rel="apple-touch-icon" href="https://static.brunorachiele.it/logo.png">

  <!-- Nome Sito su Google Search (brunorachiele.it) -->
  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "WebSite",
    "name": "brunorachiele.it",
    "alternateName": ["Bruno Rachiele", "stories.brunorachiele.it"],
    "url": "https://stories.brunorachiele.it/"
  }}
  </script>

  <!-- Google tag (gtag.js) - Stream: Storie Web (16479178766) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-088DJKTTRJ"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-088DJKTTRJ');
  </script>

  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: #0b0f19;
      color: #f8fafc;
    }}
    header {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 28px 20px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid rgba(255,255,255,0.1);
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
      text-decoration: none;
      color: #fff;
    }}
    .brand img {{
      width: 36px;
      height: 36px;
      border-radius: 8px;
      background: #fff;
    }}
    .brand span {{
      font-size: 18px;
      font-weight: 800;
      letter-spacing: -0.3px;
    }}
    .back-btn {{
      text-decoration: none;
      color: #e2e8f0;
      font-size: 14px;
      font-weight: 600;
      padding: 8px 14px;
      border-radius: 8px;
      background: rgba(255,255,255,0.08);
    }}
    main {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 28px 20px 50px;
    }}
    h1 {{
      font-size: 26px;
      font-weight: 900;
      margin: 0 0 8px;
    }}
    .subtitle {{
      color: #94a3b8;
      font-size: 15px;
      margin: 0 0 26px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
      gap: 18px;
    }}
    .card {{
      background: #131a2a;
      border-radius: 14px;
      overflow: hidden;
      border: 1px solid rgba(255,255,255,0.08);
      transition: transform 0.2s ease, border-color 0.2s ease;
    }}
    .card:hover {{
      transform: translateY(-4px);
      border-color: #e63946;
    }}
    .card a {{
      text-decoration: none;
      color: inherit;
      display: block;
    }}
    .thumb {{
      position: relative;
      aspect-ratio: 9 / 16;
      background: #1e293b;
      overflow: hidden;
    }}
    .thumb img {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }}
    .tag {{
      position: absolute;
      top: 10px;
      left: 10px;
      background: rgba(11, 74, 159, 0.92);
      color: #fff;
      font-size: 11px;
      font-weight: 800;
      text-transform: uppercase;
      padding: 4px 8px;
      border-radius: 5px;
    }}
    .card h2 {{
      font-size: 15px;
      font-weight: 700;
      line-height: 1.35;
      margin: 0;
      padding: 14px;
      color: #f1f5f9;
    }}
    .archive {{
      margin-top: 44px;
      padding-top: 24px;
      border-top: 1px solid rgba(255,255,255,0.1);
    }}
    .archive h3 {{
      font-size: 16px;
      margin: 0 0 12px;
      color: #cbd5e1;
    }}
    .archive ul {{
      columns: 2;
      padding-left: 18px;
      margin: 0;
      color: #94a3b8;
      font-size: 14px;
      line-height: 1.8;
    }}
    .archive a {{
      color: #93c5fd;
      text-decoration: none;
    }}
    .archive a:hover {{
      text-decoration: underline;
    }}
    @media (max-width: 600px) {{
      .archive ul {{ columns: 1; }}
    }}
  </style>
</head>
<body>
  <header>
    <a class="brand" href="https://www.brunorachiele.it">
      <img src="https://static.brunorachiele.it/logo.png" alt="brunorachiele.it">
      <span>brunorachiele.it</span>
    </a>
    <a class="back-btn" href="https://www.brunorachiele.it">← Torna al Blog</a>
  </header>
  <main>
    <h1>Web Stories</h1>
    <p class="subtitle">Le notizie principali, le prime pagine e i sondaggi in formato visivo.</p>
    <section class="grid">
      {"".join(cards_html)}
    </section>
    <section class="archive">
      <h3>Archivio Storie Recenti</h3>
      <ul>
        {"".join(archive_links)}
      </ul>
    </section>
  </main>
</body>
</html>"""

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(index_page)
    with open("stories/index.html", "w", encoding="utf-8") as f:
        f.write(index_page)

if __name__ == "__main__":
    main()
