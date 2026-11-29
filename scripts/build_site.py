from __future__ import annotations

import html
import json
import os
import re
import shutil
import sys
import unicodedata
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlparse

import markdown
from dotenv import load_dotenv

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from site_templates import (
    CATEGORY_META,
    category_description,
    category_label,
    render_about_page,
    render_article_card,
    render_credits_page,
    render_diagnostic_section,
    render_equipment_box,
    render_layout,
    render_legal_page,
    render_physics_diagram,
    render_privacy_page,
)

BASE_DIR = SCRIPTS_DIR.parent
load_dotenv(BASE_DIR / ".env")

POSTS_DIR = BASE_DIR / "content" / "posts"
MEDIA_IMAGES_DIR = BASE_DIR / "content" / "media" / "images"
MANIFEST_FILE = BASE_DIR / "content" / "media" / "manifest.json"
ASSETS_SRC_DIR = BASE_DIR / "assets_src"
DOCS_DIR = BASE_DIR / "docs"
AFFILIATES_FILE = BASE_DIR / "config" / "affiliates.json"

SITE_NAME = os.getenv("SITE_NAME", "CalmeAppart").strip()
SITE_TAGLINE = os.getenv(
    "SITE_TAGLINE",
    "Acoustique domestique et silence en appartement, fondés sur la physique",
).strip()
SITE_URL = os.getenv("SITE_URL", "https://ychintos.github.io/calme-appart").strip().rstrip("/")
OWNER_NAME = os.getenv("OWNER_NAME", f"Éditeur {SITE_NAME}").strip()
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "").strip()
AMAZON_TAG = os.getenv("AMAZON_TAG", "").strip()
GOATCOUNTER_CODE = os.getenv("GOATCOUNTER_CODE", "").strip()

PARSED_URL = urlparse(SITE_URL)
BASE_PATH = PARSED_URL.path.rstrip("/")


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


def slugify_id(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    norm = re.sub(r"[^a-zA-Z0-9]+", "-", norm.lower()).strip("-")
    return norm[:60].rstrip("-")


def add_heading_ids(html_body: str) -> tuple[str, list[dict]]:
    toc: list[dict] = []
    used_ids: set[str] = set()

    def repl(match: re.Match) -> str:
        tag = match.group(1).lower()
        inner = match.group(2)
        plain = html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        slug = slugify_id(plain) or f"section-{len(toc) + 1}"
        base = slug
        idx = 2
        while slug in used_ids:
            slug = f"{base}-{idx}"
            idx += 1
        used_ids.add(slug)
        toc.append({"level": int(tag[1]), "id": slug, "text": plain})
        return f'<{tag} id="{slug}">{inner}</{tag}>'

    updated = re.sub(r"<(h[23])(?:\s[^>]*)?>(.*?)</\1>", repl, html_body, flags=re.IGNORECASE | re.DOTALL)
    return updated, toc


def load_manifest() -> dict:
    if MANIFEST_FILE.exists():
        try:
            return json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"items": {}}


def get_image_variant(manifest_items: dict, key: str, variant: str = "main", fallback_key: str = "hero-home") -> dict:
    entry = manifest_items.get(key) or manifest_items.get(fallback_key)
    if not entry and manifest_items:
        entry = next(iter(manifest_items.values()))
    if not entry:
        raise RuntimeError(
            "Aucune image Pixabay trouvée dans content/media/manifest.json. Lancez d'abord scripts/fetch_images.py."
        )
    files = entry.get("files", {})
    file_info = files.get(variant) or files.get("main") or next(iter(files.values()))
    return {
        "filename": file_info["filename"],
        "width": file_info["width"],
        "height": file_info["height"],
        "alt": entry.get("alt", SITE_NAME),
        "photographer": entry.get("photographer", "Contributeur Pixabay"),
        "photographer_url": entry.get("photographer_url", "https://pixabay.com/"),
        "pexels_url": entry.get("pexels_url", "https://pixabay.com/"),
    }


def load_affiliates() -> dict:
    if not AFFILIATES_FILE.exists():
        return {"categories": {}}
    return json.loads(AFFILIATES_FILE.read_text(encoding="utf-8"))


def load_published_posts() -> list[dict]:
    posts = []
    if not POSTS_DIR.exists():
        return posts
    for path in POSTS_DIR.glob("*.json"):
        try:
            art = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if art.get("status") == "published":
            posts.append(art)
    posts.sort(key=lambda x: (x.get("published_at", ""), x.get("slug", "")), reverse=True)
    return posts


def render_toc_items(toc: list[dict]) -> str:
    items = []
    for item in toc:
        cls = ' class="toc-sub"' if item["level"] == 3 else ""
        items.append(f'<li{cls}><a href="#{html.escape(item["id"])}">{html.escape(item["text"])}</a></li>')
    return "".join(items)


def build_all() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    # Nettoyer uniquement les sous-dossiers generes (conserve google*.html et CNAME a la racine de docs/)
    for sub in ("articles", "categories", "assets"):
        target = DOCS_DIR / sub
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "assets" / "images").mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # Copier CSS, JS et images WebP optimisees
    for asset_name in ("style.css", "app.js"):
        src = ASSETS_SRC_DIR / asset_name
        if not src.exists():
            raise RuntimeError(f"Fichier asset manquant : {src}")
        shutil.copy2(src, DOCS_DIR / "assets" / asset_name)

    if MEDIA_IMAGES_DIR.exists():
        for webp in MEDIA_IMAGES_DIR.glob("*.webp"):
            shutil.copy2(webp, DOCS_DIR / "assets" / "images" / webp.name)

    manifest_items = load_manifest().get("items", {})
    posts = load_published_posts()
    affiliates = load_affiliates()

    hero_main = get_image_variant(manifest_items, "hero-home", "main")
    hero_sm = get_image_variant(manifest_items, "hero-home", "-sm")
    default_og_image = full_url(f"assets/images/{hero_main['filename']}")

    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sitemap_urls: list[tuple[str, str]] = [(full_url(""), today_iso)]

    categories_map: dict[str, dict] = {
        cslug: {"label": meta["label"], "posts": []}
        for cslug, meta in CATEGORY_META.items()
    }
    for post in posts:
        cslug = post["category"]
        if cslug not in categories_map:
            categories_map[cslug] = {"label": category_label(cslug, post.get("category_label", "")), "posts": []}
        categories_map[cslug]["posts"].append(post)

    # 1. Pages Articles
    for post in posts:
        slug = post["slug"]
        cat_slug = post["category"]
        cat_lbl = category_label(cat_slug, post.get("category_label", ""))

        raw_html = markdown.markdown(
            post["content_markdown"],
            extensions=["tables", "fenced_code", "sane_lists"],
        )
        body_with_ids, toc = add_heading_ids(raw_html)
        toc_items_html = render_toc_items(toc)

        toc_mobile_html = (
            f'<details class="toc-mobile"><summary>Sommaire de l’article</summary>'
            f'<ul class="toc-list">{toc_items_html}</ul></details>'
            if toc
            else ""
        )
        toc_sidebar_html = (
            f'<aside class="toc-sidebar" aria-label="Sommaire">'
            f'<p class="toc-title">Dans ce guide</p>'
            f'<ul class="toc-list">{toc_items_html}</ul></aside>'
            if toc
            else ""
        )

        cover = get_image_variant(manifest_items, f"post-{slug}", "main", fallback_key=f"cat-{cat_slug}")
        post_og_image = full_url(f"assets/images/{cover['filename']}")

        faq_html_items = []
        faq_ld_entities = []
        for q in post.get("faq", []):
            q_txt = str(q.get("question", "")).strip()
            a_txt = str(q.get("answer", "")).strip()
            if q_txt and a_txt:
                faq_html_items.append(
                    f"<details><summary>{html.escape(q_txt)}</summary><p>{html.escape(a_txt)}</p></details>"
                )
                faq_ld_entities.append(
                    {
                        "@type": "Question",
                        "name": q_txt,
                        "acceptedAnswer": {"@type": "Answer", "text": a_txt},
                    }
                )

        faq_block = (
            f'<section class="faq-section" id="faq"><h2>Questions fréquentes</h2>{"".join(faq_html_items)}</section>'
            if faq_html_items
            else ""
        )
        equip_block = render_equipment_box(post.get("product_types", []), affiliates, AMAZON_TAG)

        related = [p for p in posts if p["slug"] != slug and p["category"] == cat_slug][:3]
        if not related:
            related = [p for p in posts if p["slug"] != slug][:3]
        related_block = ""
        if related:
            rel_cards = "".join(
                render_article_card(
                    r,
                    get_image_variant(manifest_items, f"post-{r['slug']}", "-card", fallback_key=f"cat-{r['category']}"),
                    url_for,
                )
                for r in related
            )
            related_block = (
                f'<section class="section section-alt"><div class="container">'
                f'<div class="section-head"><span class="section-kicker">Poursuivre la lecture</span>'
                f'<h2>Guides complémentaires</h2></div>'
                f'<div class="articles-grid">{rel_cards}</div></div></section>'
            )

        post_canonical = full_url(f"articles/{slug}.html")
        schema_graph = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "Article",
                    "headline": post["title"],
                    "description": post["meta_description"],
                    "image": [post_og_image],
                    "inLanguage": "fr-FR",
                    "datePublished": post.get("published_at"),
                    "dateModified": post.get("updated_at", post.get("published_at")),
                    "author": {"@type": "Organization", "name": SITE_NAME},
                    "publisher": {"@type": "Organization", "name": SITE_NAME},
                    "mainEntityOfPage": post_canonical,
                }
            ],
        }
        if faq_ld_entities:
            schema_graph["@graph"].append({"@type": "FAQPage", "mainEntity": faq_ld_entities})

        article_body = f"""<div class="container">
          <header class="article-header">
            <nav class="breadcrumb" aria-label="Fil d’Ariane">
              <a href="{url_for('')}">Accueil</a><span>/</span>
              <a href="{url_for('categories/' + cat_slug + '.html')}">{html.escape(cat_lbl)}</a>
            </nav>
            <h1>{html.escape(post['title'])}</h1>
            <div class="article-meta">
              <span>Publié le {html.escape(post.get('published_at', ''))}</span>
              <span>Mis à jour le {html.escape(post.get('updated_at', post.get('published_at', '')))}</span>
              <span>{int(post.get('reading_minutes', 5))} min de lecture</span>
            </div>
          </header>

          <figure class="article-cover">
            <img src="{url_for('assets/images/' + cover['filename'])}" alt="{html.escape(cover['alt'])}" width="{int(cover['width'])}" height="{int(cover['height'])}" fetchpriority="high" decoding="async">
            <figcaption>Photo : <a href="{html.escape(cover['photographer_url'])}" rel="noopener" target="_blank">{html.escape(cover['photographer'])}</a> via <a href="{html.escape(cover['pexels_url'])}" rel="noopener" target="_blank">Pixabay</a> (licence libre).</figcaption>
          </figure>

          <div class="article-layout">
            <article class="article-main">
              {toc_mobile_html}
              <div class="summary-callout">
                <strong>L’essentiel à retenir</strong>
                {html.escape(post.get('summary', ''))}
              </div>
              <div class="post-body">{body_with_ids}</div>
              {equip_block}
              {faq_block}
              <div class="editorial-box">
                <strong>Transparence éditoriale :</strong> ce guide est rédigé à titre informatif avec l’assistance d’outils d’intelligence artificielle et structuré autour des principes physiques de l’acoustique du bâtiment. Ne bouchez jamais une ventilation (entrée d’air ou VMC) et vérifiez toujours votre bail ou règlement de copropriété avant toute modification permanente.
              </div>
            </article>
            {toc_sidebar_html}
          </div>
        </div>
        {related_block}"""

        page_html = render_layout(
            title=post["title"],
            description=post["meta_description"],
            body_html=article_body,
            canonical=post_canonical,
            og_image=post_og_image,
            site_name=SITE_NAME,
            site_tagline=SITE_TAGLINE,
            base_path=BASE_PATH,
            url_for=url_for,
            active_nav=cat_slug,
            json_ld=json.dumps(schema_graph, ensure_ascii=False),
            og_type="article",
            show_progress=True,
            goatcounter_code=GOATCOUNTER_CODE,
        )
        (DOCS_DIR / "articles" / f"{slug}.html").write_text(page_html, encoding="utf-8")
        sitemap_urls.append((post_canonical, post.get("updated_at", post.get("published_at", today_iso))))

    # 2. Pages Categories
    for cslug, cdata in categories_map.items():
        clabel = cdata["label"]
        cdesc = category_description(cslug)
        cat_banner_img = get_image_variant(manifest_items, f"cat-{cslug}", "main")
        cat_og_image = full_url(f"assets/images/{cat_banner_img['filename']}")

        cards_html = "".join(
            render_article_card(
                p,
                get_image_variant(manifest_items, f"post-{p['slug']}", "-card", fallback_key=f"cat-{cslug}"),
                url_for,
            )
            for p in cdata["posts"]
        )
        if not cards_html:
            cards_html = (
                f'<div class="empty-state"><h3>Premiers guides en cours de publication</h3>'
                f'<p>Les guides de la rubrique « {html.escape(clabel)} » seront ajoutés très prochainement. '
                f'En attendant, utilisez notre <a href="{url_for("")}#diagnostic">outil de diagnostic acoustique</a>.</p></div>'
            )
            grid_wrap = cards_html
        else:
            grid_wrap = f'<div class="articles-grid">{cards_html}</div>'

        cat_body = f"""<section class="page-banner has-photo">
          <img class="banner-bg" src="{url_for('assets/images/' + cat_banner_img['filename'])}" alt="{html.escape(cat_banner_img['alt'])}" width="{int(cat_banner_img['width'])}" height="{int(cat_banner_img['height'])}" decoding="async">
          <div class="container">
            <nav class="breadcrumb" aria-label="Fil d’Ariane">
              <a href="{url_for('')}">Accueil</a><span>/</span><span>{html.escape(clabel)}</span>
            </nav>
            <h1>{html.escape(clabel)}</h1>
            <p>{html.escape(cdesc)}</p>
          </div>
        </section>
        <section class="section">
          <div class="container">{grid_wrap}</div>
        </section>"""

        cat_canonical = full_url(f"categories/{cslug}.html")
        (DOCS_DIR / "categories" / f"{cslug}.html").write_text(
            render_layout(
                title=clabel,
                description=f"{clabel} — {cdesc}",
                body_html=cat_body,
                canonical=cat_canonical,
                og_image=cat_og_image,
                site_name=SITE_NAME,
                site_tagline=SITE_TAGLINE,
                base_path=BASE_PATH,
                url_for=url_for,
                active_nav=cslug,
                goatcounter_code=GOATCOUNTER_CODE,
            ),
            encoding="utf-8",
        )
        sitemap_urls.append((cat_canonical, today_iso))

    # 3. Page d'accueil (Hero plein ecran + Outil interactif + Recherche/Filtres + Schema SVG + Rubriques)
    filter_pills = [
        f'<button type="button" class="filter-pill is-active" data-category="all" aria-pressed="true">Tous ({len(posts)})</button>'
    ]
    for cslug, cdata in categories_map.items():
        filter_pills.append(
            f'<button type="button" class="filter-pill" data-category="{html.escape(cslug)}" aria-pressed="false">'
            f'{html.escape(cdata["label"])} ({len(cdata["posts"])})</button>'
        )

    home_cards_html = "".join(
        render_article_card(
            p,
            get_image_variant(manifest_items, f"post-{p['slug']}", "-card", fallback_key=f"cat-{p['category']}"),
            url_for,
        )
        for p in posts
    )

    if posts:
        catalog_block = f"""<div class="search-toolbar reveal">
            <div class="search-box">
              <label for="search-input" class="sr-only">Rechercher un guide acoustique</label>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/>
              </svg>
              <input id="search-input" type="search" placeholder="Rechercher : porte, rideau, télétravail, voisin, joint EPDM…" autocomplete="off">
              <button id="search-clear" type="button" aria-label="Effacer la recherche">&times;</button>
            </div>
            <div class="filter-bar" role="group" aria-label="Filtrer par rubrique">{"".join(filter_pills)}</div>
          </div>
          <p class="results-meta" id="results-counter" aria-live="polite"></p>
          <div class="articles-grid">{home_cards_html}</div>
          <div class="empty-state" id="empty-state" hidden>
            <h3>Aucun guide ne correspond à cette recherche</h3>
            <p>Essayez un mot-clé plus large ou réinitialisez les filtres.</p>
            <button type="button" class="btn-outline" id="reset-filters">Afficher tous les guides</button>
          </div>"""
    else:
        catalog_block = (
            '<div class="empty-state"><h3>Les premiers guides arrivent très prochainement</h3>'
            '<p>Explorez déjà les 5 thématiques ci-dessous ou lancez le diagnostic acoustique interactif pour obtenir un plan d’action immédiat.</p></div>'
        )

    theme_cards_html = []
    for cslug, meta in CATEGORY_META.items():
        cimg = get_image_variant(manifest_items, f"cat-{cslug}", "-card")
        count = len(categories_map.get(cslug, {}).get("posts", []))
        theme_cards_html.append(
            f"""<article class="credit-card reveal">
              <a href="{url_for('categories/' + cslug + '.html')}">
                <img src="{url_for('assets/images/' + cimg['filename'])}" alt="{html.escape(cimg['alt'])}" width="{int(cimg['width'])}" height="{int(cimg['height'])}" loading="lazy" decoding="async">
              </a>
              <div class="credit-card-body">
                <strong><a href="{url_for('categories/' + cslug + '.html')}">{html.escape(meta['label'])}</a></strong>
                <p style="margin:6px 0 8px;color:var(--text-secondary);">{html.escape(meta['description'])}</p>
                <span style="color:var(--text-tertiary);font-size:0.8rem;">{count} guide{"s" if count > 1 else ""} disponible{"s" if count > 1 else ""}</span>
              </div>
            </article>"""
        )

    hero_srcset = f"{url_for('assets/images/' + hero_sm['filename'])} 800w, {url_for('assets/images/' + hero_main['filename'])} 1600w"
    home_body = f"""<section class="hero-full">
      <div class="hero-media">
        <img class="hero-bg-img" src="{url_for('assets/images/' + hero_main['filename'])}" srcset="{hero_srcset}" sizes="100vw" alt="{html.escape(hero_main['alt'])}" width="{int(hero_main['width'])}" height="{int(hero_main['height'])}" fetchpriority="high" decoding="async">
        <div class="hero-overlay" aria-hidden="true"></div>
      </div>
      <div class="hero-content">
        <div class="container">
          <div class="hero-inner">
            <span class="hero-eyebrow">Acoustique domestique &middot; Guides indépendants</span>
            <h1>Retrouvez le silence en appartement, sans promesses creuses.</h1>
            <p class="hero-lead">Des méthodes concrètes et mesurables, fondées sur la physique du son, pour réduire les bruits de voisinage, de rue et l’écho en télétravail — pensées d’abord pour les locataires.</p>
            <div class="hero-actions">
              <a class="btn-primary" href="#diagnostic">Diagnostiquer mon bruit &rarr;</a>
              <a class="btn-secondary" href="#guides">Explorer les guides</a>
            </div>
            <div class="hero-metrics">
              <div class="hero-metric"><strong>100 % physique</strong><span>Isolation vs absorption</span></div>
              <div class="hero-metric"><strong>Sans travaux</strong><span>Solutions réversibles</span></div>
              <div class="hero-metric"><strong>Zéro pub invasive</strong><span>Critères techniques clairs</span></div>
            </div>
          </div>
        </div>
      </div>
    </section>

    {render_diagnostic_section()}

    <section class="section section-alt" id="guides">
      <div class="container">
        <div class="section-head reveal">
          <span class="section-kicker">Bibliothèque pratique</span>
          <h2>Guides et méthodes pas à pas</h2>
          <p>Filtrez par rubrique ou recherchez directement votre problème acoustique en temps réel.</p>
        </div>
        {catalog_block}
      </div>
    </section>

    {render_physics_diagram()}

    <section class="section section-alt">
      <div class="container">
        <div class="section-head reveal">
          <span class="section-kicker">Parcourir par domaine</span>
          <h2>Les 5 piliers du calme en appartement</h2>
          <p>Chaque rubrique regroupe les gestes à plus fort impact par euro investi.</p>
        </div>
        <div class="credits-grid">{"".join(theme_cards_html)}</div>
      </div>
    </section>"""

    home_schema = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": SITE_NAME,
        "url": full_url(""),
        "description": SITE_TAGLINE,
        "inLanguage": "fr-FR",
    }
    (DOCS_DIR / "index.html").write_text(
        render_layout(
            title="Acoustique et réduction du bruit en appartement",
            description=SITE_TAGLINE,
            body_html=home_body,
            canonical=full_url(""),
            og_image=default_og_image,
            site_name=SITE_NAME,
            site_tagline=SITE_TAGLINE,
            base_path=BASE_PATH,
            url_for=url_for,
            active_nav="home",
            json_ld=json.dumps(home_schema, ensure_ascii=False),
            goatcounter_code=GOATCOUNTER_CODE,
        ),
        encoding="utf-8",
    )

    # 4. Pages institutionnelles (URLs existantes conservees + page Credits)
    static_pages = [
        ("a-propos.html", "À propos & méthodologie", f"Ligne éditoriale, transparence IA et contact — {SITE_NAME}", "a-propos", render_about_page(SITE_NAME, CONTACT_EMAIL, url_for)),
        ("mentions-legales.html", "Mentions légales", f"Mentions légales et transparence — {SITE_NAME}", "", render_legal_page(SITE_NAME, OWNER_NAME, CONTACT_EMAIL, url_for)),
        ("confidentialite.html", "Politique de confidentialité (RGPD)", f"Protection des données personnelles — {SITE_NAME}", "", render_privacy_page(SITE_NAME, CONTACT_EMAIL, GOATCOUNTER_CODE, url_for)),
        ("credits.html", "Crédits photographiques", f"Attribution des photographies libres de droits Pixabay — {SITE_NAME}", "", render_credits_page(manifest_items, url_for)),
    ]
    for fname, ptitle, pdesc, nav_key, pbody in static_pages:
        pcanon = full_url(fname)
        (DOCS_DIR / fname).write_text(
            render_layout(
                title=ptitle,
                description=pdesc,
                body_html=pbody,
                canonical=pcanon,
                og_image=default_og_image,
                site_name=SITE_NAME,
                site_tagline=SITE_TAGLINE,
                base_path=BASE_PATH,
                url_for=url_for,
                active_nav=nav_key,
                goatcounter_code=GOATCOUNTER_CODE,
            ),
            encoding="utf-8",
        )
        sitemap_urls.append((pcanon, today_iso))

    not_found_body = f"""<section class="page-banner">
      <div class="container">
        <h1>Page introuvable (404)</h1>
        <p>La page demandée n’existe pas ou a été déplacée.</p>
        <p style="margin-top:24px;"><a class="btn-accent" href="{url_for('')}">Retour à l’accueil &rarr;</a></p>
      </div>
    </section>"""
    (DOCS_DIR / "404.html").write_text(
        render_layout(
            title="Page introuvable",
            description="Erreur 404 — Page introuvable",
            body_html=not_found_body,
            canonical=full_url("404.html"),
            og_image=default_og_image,
            site_name=SITE_NAME,
            site_tagline=SITE_TAGLINE,
            base_path=BASE_PATH,
            url_for=url_for,
            goatcounter_code=GOATCOUNTER_CODE,
        ),
        encoding="utf-8",
    )

    # 5. sitemap.xml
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

    # 6. robots.txt
    (DOCS_DIR / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {full_url('sitemap.xml')}\n",
        encoding="utf-8",
    )

    # 7. rss.xml (valide RSS 2.0 avec dates RFC 2822)
    now_rfc = format_datetime(datetime.now(timezone.utc))
    rss_items = []
    for p in posts[:20]:
        link = full_url(f"articles/{p['slug']}.html")
        pub_str = p.get("published_at", today_iso)
        try:
            pub_dt = datetime.strptime(pub_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            pub_rfc = format_datetime(pub_dt)
        except Exception:
            pub_rfc = now_rfc
        rss_items.append(
            f"""    <item>
      <title>{html.escape(p['title'])}</title>
      <link>{html.escape(link)}</link>
      <guid isPermaLink="true">{html.escape(link)}</guid>
      <pubDate>{html.escape(pub_rfc)}</pubDate>
      <description>{html.escape(p.get('summary', ''))}</description>
    </item>"""
        )

    rss_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{html.escape(SITE_NAME)}</title>
    <link>{html.escape(full_url(''))}</link>
    <atom:link href="{html.escape(full_url('rss.xml'))}" rel="self" type="application/rss+xml"/>
    <description>{html.escape(SITE_TAGLINE)}</description>
    <language>fr-FR</language>
    <lastBuildDate>{html.escape(now_rfc)}</lastBuildDate>
{"".join(rss_items)}
  </channel>
</rss>
"""
    (DOCS_DIR / "rss.xml").write_text(rss_xml, encoding="utf-8")

    print(f"[OK] Site premium généré dans {DOCS_DIR} ({len(posts)} article(s) publié(s), {len(sitemap_urls)} URLs au sitemap).")


if __name__ == "__main__":
    build_all()