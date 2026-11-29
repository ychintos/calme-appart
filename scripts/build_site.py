from __future__ import annotations

import html
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import markdown
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

POSTS_DIR = BASE_DIR / "content" / "posts"
DOCS_DIR = BASE_DIR / "docs"
AFFILIATES_FILE = BASE_DIR / "config" / "affiliates.json"

SITE_NAME = os.getenv("SITE_NAME", "CalmeAppart").strip()
SITE_TAGLINE = os.getenv(
    "SITE_TAGLINE",
    "Solutions concretes d'acoustique et de reduction du bruit en appartement",
).strip()
SITE_URL = os.getenv("SITE_URL", "https://exemple.github.io/calme-appart").strip().rstrip("/")
OWNER_NAME = os.getenv("OWNER_NAME", f"Editeur {SITE_NAME}").strip()
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "contact@exemple.fr").strip()
AMAZON_TAG = os.getenv("AMAZON_TAG", "").strip()

PARSED_URL = urlparse(SITE_URL)
BASE_PATH = PARSED_URL.path.rstrip("/")

CSS_CONTENT = """
:root {
  --bg: #f7f8fa;
  --surface: #ffffff;
  --text: #1c2430;
  --muted: #526072;
  --accent: #1d5b79;
  --accent-dark: #144259;
  --border: #dde3ea;
  --soft: #edf4f7;
  --radius: 10px;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
  color: var(--text);
  background: var(--bg);
  line-height: 1.68;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.container { max-width: 960px; margin: 0 auto; padding: 0 20px; }
header.site-header {
  background: var(--accent-dark);
  color: #fff;
  padding: 18px 0;
  border-bottom: 3px solid var(--accent);
}
.header-inner {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.brand { font-size: 1.35rem; font-weight: 700; color: #fff; }
.brand:hover { text-decoration: none; opacity: 0.92; }
nav.main-nav { display: flex; flex-wrap: wrap; gap: 16px; font-size: 0.95rem; }
nav.main-nav a { color: #e2eff5; }
nav.main-nav a:hover { color: #fff; }
.hero {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 28px;
  margin: 26px 0;
}
.hero h1 { margin: 0 0 10px; font-size: 1.9rem; line-height: 1.25; }
.hero p { margin: 0; color: var(--muted); font-size: 1.05rem; }
.cat-pills { display: flex; flex-wrap: wrap; gap: 10px; margin: 20px 0 28px; }
.pill {
  background: var(--surface);
  border: 1px solid var(--border);
  padding: 7px 14px;
  border-radius: 999px;
  font-size: 0.9rem;
  font-weight: 500;
  color: var(--text);
}
.pill:hover { background: var(--soft); text-decoration: none; border-color: var(--accent); }
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 20px;
  margin-bottom: 36px;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.card-cat {
  font-size: 0.78rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--accent);
  font-weight: 700;
  margin-bottom: 8px;
}
.card h2 { margin: 0 0 10px; font-size: 1.15rem; line-height: 1.35; }
.card h2 a { color: var(--text); }
.card p { margin: 0 0 14px; color: var(--muted); font-size: 0.95rem; }
.card-meta { font-size: 0.82rem; color: var(--muted); }
article.post {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 32px;
  margin: 26px 0;
}
.breadcrumb { font-size: 0.88rem; color: var(--muted); margin-bottom: 14px; }
article.post h1 { margin: 0 0 12px; font-size: 2rem; line-height: 1.25; }
.post-meta { font-size: 0.9rem; color: var(--muted); margin-bottom: 22px; }
.summary-box {
  background: var(--soft);
  border-left: 4px solid var(--accent);
  padding: 16px 20px;
  border-radius: 6px;
  margin-bottom: 24px;
}
.post-body h2 { margin-top: 30px; font-size: 1.4rem; color: var(--accent-dark); }
.post-body h3 { margin-top: 22px; font-size: 1.15rem; }
.post-body table {
  width: 100%;
  border-collapse: collapse;
  margin: 20px 0;
  font-size: 0.94rem;
  display: block;
  overflow-x: auto;
}
.post-body th, .post-body td {
  border: 1px solid var(--border);
  padding: 10px 12px;
  text-align: left;
}
.post-body th { background: var(--soft); }
.equipment-box {
  background: #fafcfd;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px;
  margin: 28px 0;
}
.equipment-box h2 { margin-top: 0; font-size: 1.25rem; }
.equip-group { margin-bottom: 16px; }
.equip-group h3 { margin: 0 0 6px; font-size: 1.02rem; }
.btn-link {
  display: inline-block;
  margin-top: 6px;
  padding: 7px 14px;
  background: var(--accent);
  color: #fff !important;
  border-radius: 6px;
  font-size: 0.88rem;
  font-weight: 600;
}
.btn-link:hover { background: var(--accent-dark); text-decoration: none; }
.disclosure { font-size: 0.82rem; color: var(--muted); margin-top: 12px; }
.faq-section { margin-top: 30px; }
.faq-section details {
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px 16px;
  margin-bottom: 10px;
  background: #fbfcfd;
}
.faq-section summary { font-weight: 600; cursor: pointer; }
.faq-section p { margin: 10px 0 0; color: var(--muted); }
.editorial-note {
  margin-top: 28px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  font-size: 0.84rem;
  color: var(--muted);
}
footer.site-footer {
  margin-top: 40px;
  padding: 24px 0;
  border-top: 1px solid var(--border);
  background: var(--surface);
  font-size: 0.88rem;
  color: var(--muted);
}
.footer-links { display: flex; flex-wrap: wrap; gap: 16px; margin-bottom: 8px; }
@media (max-width: 640px) {
  article.post { padding: 20px; }
  article.post h1 { font-size: 1.55rem; }
}
""".strip()


def url_for(rel_path: str) -> str:
    rel_clean = rel_path.lstrip("/")
    if not rel_clean:
        return f"{BASE_PATH}/" if BASE_PATH else "/"
    return f"{BASE_PATH}/{rel_clean}"


def full_url(rel_path: str) -> str:
    rel_clean = rel_path.lstrip("/")
    if not rel_clean:
        return f"{SITE_URL}/"
    return f"{SITE_URL}/{rel_clean}"


def load_affiliates() -> dict:
    if not AFFILIATES_FILE.exists():
        return {"disclosure_text": "", "categories": {}}
    with open(AFFILIATES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_published_posts() -> list[dict]:
    posts = []
    if not POSTS_DIR.exists():
        return posts
    for path in POSTS_DIR.glob("*.json"):
        with open(path, "r", encoding="utf-8") as f:
            art = json.load(f)
        if art.get("status") == "published":
            posts.append(art)
    posts.sort(key=lambda x: (x.get("published_at", ""), x.get("slug", "")), reverse=True)
    return posts


def render_layout(title: str, description: str, body_html: str, canonical: str, json_ld: str = "") -> str:
    esc_title = html.escape(title)
    esc_desc = html.escape(description)
    esc_site = html.escape(SITE_NAME)
    year = datetime.now(timezone.utc).year
    ld_block = f'<script type="application/ld+json">{json_ld}</script>' if json_ld else ""

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc_title} | {esc_site}</title>
  <meta name="description" content="{esc_desc}">
  <link rel="canonical" href="{html.escape(canonical)}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{esc_title}">
  <meta property="og:description" content="{esc_desc}">
  <meta property="og:url" content="{html.escape(canonical)}">
  <link rel="alternate" type="application/rss+xml" title="{esc_site} RSS" href="{url_for('rss.xml')}">
  <link rel="stylesheet" href="{url_for('assets/style.css')}">
  {ld_block}
  <script data-goatcounter="https://calmeappart.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</head>
<body>
  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{url_for('')}">{esc_site}</a>
      <nav class="main-nav" aria-label="Navigation principale">
        <a href="{url_for('')}">Accueil</a>
        <a href="{url_for('categories/solutions-locataires.html')}">Locataires</a>
        <a href="{url_for('categories/isolation-portes-fenetres.html')}">Portes &amp; Fenetres</a>
        <a href="{url_for('categories/acoustique-teletravail.html')}">Teletravail</a>
        <a href="{url_for('a-propos.html')}">A propos</a>
      </nav>
    </div>
  </header>

  <main class="container">
    {body_html}
  </main>

  <footer class="site-footer">
    <div class="container">
      <div class="footer-links">
        <a href="{url_for('a-propos.html')}">A propos &amp; Methodologie</a>
        <a href="{url_for('mentions-legales.html')}">Mentions legales</a>
        <a href="{url_for('confidentialite.html')}">Confidentialite (RGPD)</a>
        <a href="{url_for('rss.xml')}">Flux RSS</a>
      </div>
      <div>&copy; {year} {esc_site}. Guides pratiques d'acoustique domestique.</div>
    </div>
  </footer>
</body>
</html>
"""


def render_equipment_box(product_types: list[str], affiliates: dict) -> str:
    cats = affiliates.get("categories", {})
    groups_html = []
    has_any_link = False

    for ptype in product_types:
        cfg = cats.get(ptype)
        if not cfg:
            continue
        items_html = []
        for item in cfg.get("items", []):
            name = html.escape(item.get("name", ""))
            note = html.escape(item.get("note", ""))
            url = str(item.get("url", "")).strip()
            link_html = ""
            if url:
                has_any_link = True
                if "amazon." in url and AMAZON_TAG and "tag=" not in url:
                    sep = "&" if "?" in url else "?"
                    url = f"{url}{sep}tag={AMAZON_TAG}"
                link_html = f'<div><a class="btn-link" href="{html.escape(url)}" rel="nofollow sponsored noopener" target="_blank">Voir les caracteristiques</a></div>'
            items_html.append(f"<li><strong>{name}</strong> &mdash; {note}{link_html}</li>")

        groups_html.append(
            f"""<div class="equip-group">
              <h3>{html.escape(cfg.get('title', ptype))}</h3>
              <p><em>Critere cle :</em> {html.escape(cfg.get('criteria', ''))}</p>
              <ul>{''.join(items_html)}</ul>
            </div>"""
        )

    if not groups_html:
        return ""

    disclosure = ""
    if has_any_link and affiliates.get("disclosure_text"):
        disclosure = f'<p class="disclosure">{html.escape(affiliates["disclosure_text"])}</p>'

    return f"""<section class="equipment-box">
      <h2>Equipements et criteres techniques a verifier</h2>
      {''.join(groups_html)}
      {disclosure}
    </section>"""


def render_post_card(post: dict) -> str:
    return f"""<article class="card">
      <div>
        <div class="card-cat">{html.escape(post.get('category_label', ''))}</div>
        <h2><a href="{url_for('articles/' + post['slug'] + '.html')}">{html.escape(post['title'])}</a></h2>
        <p>{html.escape(post.get('summary', ''))}</p>
      </div>
      <div class="card-meta">Mis a jour le {html.escape(post.get('updated_at', post.get('published_at', '')))} &middot; {int(post.get('reading_minutes', 5))} min de lecture</div>
    </article>"""


def build_all() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    for sub in ("articles", "categories", "assets"):
        target = DOCS_DIR / sub
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)

    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")
    (DOCS_DIR / "assets" / "style.css").write_text(CSS_CONTENT, encoding="utf-8")

    posts = load_published_posts()
    affiliates = load_affiliates()

    categories_map: dict[str, dict] = {}
    for p in posts:
        cslug = p["category"]
        if cslug not in categories_map:
            categories_map[cslug] = {"label": p["category_label"], "posts": []}
        categories_map[cslug]["posts"].append(p)

    sitemap_urls = [(full_url(""), datetime.now(timezone.utc).strftime("%Y-%m-%d"))]
    for post in posts:
        article_html_body = markdown.markdown(
            post["content_markdown"],
            extensions=["tables", "fenced_code", "sane_lists"],
        )
        faq_items_html = []
        faq_ld_entities = []
        for q in post.get("faq", []):
            q_txt = str(q.get("question", "")).strip()
            a_txt = str(q.get("answer", "")).strip()
            if q_txt and a_txt:
                faq_items_html.append(
                    f"<details><summary>{html.escape(q_txt)}</summary><p>{html.escape(a_txt)}</p></details>"
                )
                faq_ld_entities.append(
                    {
                        "@type": "Question",
                        "name": q_txt,
                        "acceptedAnswer": {"@type": "Answer", "text": a_txt},
                    }
                )

        faq_block = ""
        if faq_items_html:
            faq_block = f"""<section class="faq-section">
              <h2>Questions frequentes</h2>
              {''.join(faq_items_html)}
            </section>"""

        equip_block = render_equipment_box(post.get("product_types", []), affiliates)

        related = [p for p in posts if p["slug"] != post["slug"] and p["category"] == post["category"]][:3]
        if not related:
            related = [p for p in posts if p["slug"] != post["slug"]][:3]
        related_block = ""
        if related:
            rel_links = "".join(
                f'<li><a href="{url_for("articles/" + r["slug"] + ".html")}">{html.escape(r["title"])}</a></li>'
                for r in related
            )
            related_block = f"<section><h2>Articles complementaires</h2><ul>{rel_links}</ul></section>"

        post_canonical = full_url(f"articles/{post['slug']}.html")
        schema_graph = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "Article",
                    "headline": post["title"],
                    "description": post["meta_description"],
                    "datePublished": post.get("published_at"),
                    "dateModified": post.get("updated_at", post.get("published_at")),
                    "author": {"@type": "Organization", "name": SITE_NAME},
                    "mainEntityOfPage": post_canonical,
                }
            ],
        }
        if faq_ld_entities:
            schema_graph["@graph"].append({"@type": "FAQPage", "mainEntity": faq_ld_entities})

        body = f"""<article class="post">
          <div class="breadcrumb">
            <a href="{url_for('')}">Accueil</a> &rsaquo;
            <a href="{url_for('categories/' + post['category'] + '.html')}">{html.escape(post['category_label'])}</a>
          </div>
          <h1>{html.escape(post['title'])}</h1>
          <div class="post-meta">
            Publie le {html.escape(post.get('published_at', ''))} &middot;
            Mis a jour le {html.escape(post.get('updated_at', ''))} &middot;
            {int(post.get('reading_minutes', 5))} min de lecture
          </div>
          <div class="summary-box"><strong>En bref :</strong> {html.escape(post.get('summary', ''))}</div>
          <div class="post-body">{article_html_body}</div>
          {equip_block}
          {faq_block}
          {related_block}
          <div class="editorial-note">
            Transparence editoriale : ce guide est redige a titre informatif avec assistance IA et structure sur des principes physiques generaux d'acoustique. Verifiez toujours la reglementation de votre copropriete et votre bail avant toute modification permanente.
          </div>
        </article>"""

        full_page = render_layout(
            title=post["title"],
            description=post["meta_description"],
            body_html=body,
            canonical=post_canonical,
            json_ld=json.dumps(schema_graph, ensure_ascii=False),
        )
        (DOCS_DIR / "articles" / f"{post['slug']}.html").write_text(full_page, encoding="utf-8")
        sitemap_urls.append((post_canonical, post.get("updated_at", post.get("published_at", ""))))

    default_cats = {
        "solutions-locataires": "Solutions locataires",
        "isolation-portes-fenetres": "Portes et fenetres",
        "murs-plafonds-sols": "Murs, plafonds et sols",
        "acoustique-teletravail": "Teletravail et echo",
        "equipements-mesure": "Equipements et mesure",
    }
    for cslug, clabel in default_cats.items():
        if cslug not in categories_map:
            categories_map[cslug] = {"label": clabel, "posts": []}

    for cslug, cdata in categories_map.items():
        cards = "".join(render_post_card(p) for p in cdata["posts"])
        if not cards:
            cards = "<p>Les premiers guides de cette rubrique seront publies automatiquement tres prochainement.</p>"
        cat_body = f"""<section class="hero">
          <h1>{html.escape(cdata['label'])}</h1>
          <p>Tous nos guides pratiques dans la categorie {html.escape(cdata['label'].lower())}.</p>
        </section>
        <section class="grid">{cards}</section>"""
        cat_url = full_url(f"categories/{cslug}.html")
        (DOCS_DIR / "categories" / f"{cslug}.html").write_text(
            render_layout(cdata["label"], f"Guides {cdata['label']} - {SITE_NAME}", cat_body, cat_url),
            encoding="utf-8",
        )
        sitemap_urls.append((cat_url, datetime.now(timezone.utc).strftime("%Y-%m-%d")))

    pills_html = "".join(
        f'<a class="pill" href="{url_for("categories/" + cslug + ".html")}">{html.escape(cdata["label"])} ({len(cdata["posts"])})</a>'
        for cslug, cdata in categories_map.items()
    )
    cards_html = "".join(render_post_card(p) for p in posts)
    if not cards_html:
        cards_html = "<p>Aucun article publie pour le moment. Configurez votre cle API dans .env puis lancez generer_article.bat.</p>"

    index_body = f"""<section class="hero">
      <h1>{html.escape(SITE_NAME)} &mdash; {html.escape(SITE_TAGLINE)}</h1>
      <p>Des guides concrets, bases sur la physique du son, pour reduire les nuisances en appartement sans depenser dans des gadgets inefficaces.</p>
    </section>
    <div class="cat-pills">{pills_html}</div>
    <section class="grid">{cards_html}</section>"""

    (DOCS_DIR / "index.html").write_text(
        render_layout("Accueil", SITE_TAGLINE, index_body, full_url("")),
        encoding="utf-8",
    )

    about_body = f"""<article class="post">
      <h1>A propos de {html.escape(SITE_NAME)}</h1>
      <p>{html.escape(SITE_NAME)} publie des guides pratiques dedies a l'acoustique domestique et a la reduction du bruit en appartement.</p>
      <h2>Notre ligne editoriale</h2>
      <ul>
        <li>Distinguer clairement l'isolation phonique (bloquer un bruit) de l'absorption acoustique (reduire la reverberation).</li>
        <li>Proposer en priorite des solutions realistes pour les locataires et les budgets maitrises.</li>
        <li>Signaler de maniere transparente l'usage d'outils d'assistance a la redaction et d'eventuels liens affilies.</li>
      </ul>
      <p>Contact : <a href="mailto:{html.escape(CONTACT_EMAIL)}">{html.escape(CONTACT_EMAIL)}</a></p>
    </article>"""
    (DOCS_DIR / "a-propos.html").write_text(
        render_layout("A propos", f"Methodologie et contact - {SITE_NAME}", about_body, full_url("a-propos.html")),
        encoding="utf-8",
    )

    legal_body = f"""<article class="post">
      <h1>Mentions legales</h1>
      <p><strong>Editeur du site :</strong> {html.escape(OWNER_NAME)}</p>
      <p><strong>Contact :</strong> {html.escape(CONTACT_EMAIL)}</p>
      <p><strong>Hebergement :</strong> GitHub Pages &mdash; GitHub Inc., 88 Colin P Kelly Jr St, San Francisco, CA 94107, Etats-Unis.</p>
      <h2>Liens affilies et transparence</h2>
      <p>Ce site peut contenir des liens affilies vers des marchands partenaires. En tant que partenaire, l'editeur peut percevoir une commission sur les achats eligibles, sans surcout pour le lecteur.</p>
      <h2>Responsabilite</h2>
      <p>Les informations publiees sont fournies a titre indicatif et ne remplacent pas le diagnostic d'un acousticien qualifie ni les regles de votre bail ou reglement de copropriete.</p>
    </article>"""
    (DOCS_DIR / "mentions-legales.html").write_text(
        render_layout("Mentions legales", f"Mentions legales - {SITE_NAME}", legal_body, full_url("mentions-legales.html")),
        encoding="utf-8",
    )

    privacy_body = f"""<article class="post">
      <h1>Politique de confidentialite (RGPD)</h1>
      <p>Ce site statique ne depose aucun cookie publicitaire ni traceur tiers par defaut et ne collecte aucune donnee personnelle via formulaire.</p>
      <p>Si vous nous contactez par e-mail ({html.escape(CONTACT_EMAIL)}), votre adresse est utilisee uniquement pour repondre a votre demande. Conformement au RGPD, vous pouvez demander la suppression de tout echange par simple e-mail.</p>
      <p>Lorsque vous cliquez sur un lien externe ou affilie, la politique de confidentialite du site marchand s'applique.</p>
    </article>"""
    (DOCS_DIR / "confidentialite.html").write_text(
        render_layout("Confidentialite", f"Politique de confidentialite - {SITE_NAME}", privacy_body, full_url("confidentialite.html")),
        encoding="utf-8",
    )

    not_found_body = f"""<article class="post">
      <h1>Page introuvable (404)</h1>
      <p>La page demandee n'existe pas ou a ete deplacee.</p>
      <p><a class="btn-link" href="{url_for('')}">Retour a l'accueil</a></p>
    </article>"""
    (DOCS_DIR / "404.html").write_text(
        render_layout("Page introuvable", "Erreur 404", not_found_body, full_url("404.html")),
        encoding="utf-8",
    )

    url_entries = "\n".join(
        f"  <url><loc>{html.escape(u)}</loc><lastmod>{html.escape(d)}</lastmod></url>"
        for u, d in sitemap_urls
    )
    sitemap_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{url_entries}
</urlset>
"""
    (DOCS_DIR / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")

    robots_txt = f"User-agent: *\nAllow: /\n\nSitemap: {full_url('sitemap.xml')}\n"
    (DOCS_DIR / "robots.txt").write_text(robots_txt, encoding="utf-8")

    rss_items = []
    for p in posts[:20]:
        link = full_url(f"articles/{p['slug']}.html")
        rss_items.append(
            f"""    <item>
      <title>{html.escape(p['title'])}</title>
      <link>{html.escape(link)}</link>
      <guid>{html.escape(link)}</guid>
      <description>{html.escape(p.get('summary', ''))}</description>
    </item>"""
        )
    rss_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{html.escape(SITE_NAME)}</title>
    <link>{html.escape(full_url(''))}</link>
    <description>{html.escape(SITE_TAGLINE)}</description>
    <language>fr</language>
{''.join(rss_items)}
  </channel>
</rss>
"""
    (DOCS_DIR / "rss.xml").write_text(rss_xml, encoding="utf-8")

    print(f"[OK] Site statique genere dans {DOCS_DIR} ({len(posts)} article(s) publie(s)).")


if __name__ == "__main__":
    build_all()