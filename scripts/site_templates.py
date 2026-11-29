from __future__ import annotations

import html
import unicodedata
from datetime import datetime, timezone

CATEGORY_META = {
    "solutions-locataires": {
        "label": "Solutions locataires",
        "description": "Méthodes réversibles, sans perçage ni perte de caution, pour retrouver le calme en location.",
    },
    "isolation-portes-fenetres": {
        "label": "Portes & Fenêtres",
        "description": "Traiter les fuites d’air, joints EPDM, bas de porte, entrées d’air acoustiques et rideaux lourds.",
    },
    "murs-plafonds-sols": {
        "label": "Murs, plafonds & sols",
        "description": "Comprendre les bruits de voisinage, bruits d’impact et vibrations mécaniques sans céder aux fausses promesses.",
    },
    "acoustique-teletravail": {
        "label": "Télétravail & écho",
        "description": "Supprimer la réverbération d’un bureau à domicile et améliorer la clarté de votre voix en visioconférence.",
    },
    "equipements-mesure": {
        "label": "Équipements & mesure",
        "description": "Sonomètres, casques à réduction de bruit, bouchons filtrés et critères techniques vérifiables avant achat.",
    },
}

DEFAULT_AFFILIATE_DISCLOSURE = (
    "Certains boutons ci-dessous peuvent contenir des liens affiliés vers des marchands partenaires : "
    "si vous achetez un produit après avoir cliqué, le site peut percevoir une petite commission sans aucun surcoût pour vous. "
    "Les critères techniques restent strictement indépendants."
)

THEME_INIT_SCRIPT = (
    "<script>(function(){try{"
    "var t=localStorage.getItem('calme-theme');"
    "if(!t&&window.matchMedia('(prefers-color-scheme:dark)').matches){t='dark';}"
    "if(t==='dark'){document.documentElement.setAttribute('data-theme','dark');}"
    "}catch(e){}})();</script>"
)


def normalize_search(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def category_label(slug: str, fallback: str = "") -> str:
    meta = CATEGORY_META.get(slug)
    if meta:
        return meta["label"]
    return fallback or slug


def category_description(slug: str) -> str:
    meta = CATEGORY_META.get(slug)
    if meta:
        return meta["description"]
    return "Guides pratiques d’acoustique domestique fondés sur la physique du son."


def render_layout(
    *,
    title: str,
    description: str,
    body_html: str,
    canonical: str,
    og_image: str,
    site_name: str,
    site_tagline: str,
    base_path: str,
    url_for,
    active_nav: str = "",
    json_ld: str = "",
    og_type: str = "website",
    show_progress: bool = False,
    goatcounter_code: str = "",
) -> str:
    esc_title = html.escape(title)
    esc_desc = html.escape(description)
    esc_site = html.escape(site_name)
    esc_canon = html.escape(canonical)
    esc_og_img = html.escape(og_image)
    year = datetime.now(timezone.utc).year

    ld_block = f'<script type="application/ld+json">{json_ld}</script>' if json_ld else ""
    gc_block = (
        f'<script data-goatcounter="https://{html.escape(goatcounter_code)}.goatcounter.com/count" '
        f'async src="//gc.zgo.at/count.js"></script>'
        if goatcounter_code
        else ""
    )
    progress_html = (
        '<div class="reading-progress" aria-hidden="true">'
        '<div class="reading-progress-bar" id="reading-progress-bar"></div></div>'
        if show_progress
        else ""
    )

    nav_items = [
        ("home", "Accueil", url_for("")),
        ("solutions-locataires", "Locataires", url_for("categories/solutions-locataires.html")),
        ("isolation-portes-fenetres", "Portes & Fenêtres", url_for("categories/isolation-portes-fenetres.html")),
        ("acoustique-teletravail", "Télétravail", url_for("categories/acoustique-teletravail.html")),
        ("a-propos", "À propos", url_for("a-propos.html")),
    ]
    nav_links = []
    for key, label, href in nav_items:
        curr = ' aria-current="page"' if active_nav == key else ""
        nav_links.append(f'<a href="{href}"{curr}>{html.escape(label)}</a>')
    nav_html = "".join(nav_links)

    return f"""<!DOCTYPE html>
<html lang="fr" data-base-path="{html.escape(base_path)}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc_title} — {esc_site}</title>
  <meta name="description" content="{esc_desc}">
  <link rel="canonical" href="{esc_canon}">
  <meta property="og:locale" content="fr_FR">
  <meta property="og:type" content="{html.escape(og_type)}">
  <meta property="og:site_name" content="{esc_site}">
  <meta property="og:title" content="{esc_title}">
  <meta property="og:description" content="{esc_desc}">
  <meta property="og:url" content="{esc_canon}">
  <meta property="og:image" content="{esc_og_img}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc_title}">
  <meta name="twitter:description" content="{esc_desc}">
  <meta name="twitter:image" content="{esc_og_img}">
  <link rel="alternate" type="application/rss+xml" title="Flux RSS {esc_site}" href="{url_for('rss.xml')}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700&display=swap" rel="stylesheet">
  {THEME_INIT_SCRIPT}
  <link rel="stylesheet" href="{url_for('assets/style.css')}">
  {ld_block}
  {gc_block}
</head>
<body>
  <a class="skip-link" href="#main-content">Aller au contenu principal</a>
  {progress_html}

  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{url_for('')}">
        <span class="brand-mark" aria-hidden="true">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round">
            <path d="M4 12h2M9 7v10M14 4v16M19 9v6"/>
          </svg>
        </span>
        <span>{esc_site}</span>
      </a>

      <nav class="desktop-nav" aria-label="Navigation principale">
        {nav_html}
      </nav>

      <div class="header-actions">
        <button id="theme-toggle" class="icon-btn" type="button" aria-label="Activer le mode sombre" aria-pressed="false">
          <svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M21 12.79A9 9 0 1 1 11.21 3a7 7 0 0 0 9.79 9.79z"/>
          </svg>
          <svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="4"/>
            <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>
          </svg>
        </button>
        <button id="menu-toggle" class="icon-btn" type="button" aria-label="Ouvrir le menu" aria-expanded="false" aria-controls="mobile-nav">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
            <path d="M4 7h16M4 12h16M4 17h16"/>
          </svg>
        </button>
      </div>
    </div>
  </header>

  <nav id="mobile-nav" class="mobile-nav" aria-label="Navigation mobile">
    {nav_html}
  </nav>

  <main id="main-content">
    {body_html}
  </main>

  <footer class="site-footer">
    <div class="container">
      <div class="footer-grid">
        <div class="footer-col">
          <h3>{esc_site}</h3>
          <p>{html.escape(site_tagline)}. Guides pratiques rédigés avec assistance IA, vérifiés sur les principes physiques de l’acoustique du bâtiment.</p>
        </div>
        <div class="footer-col">
          <h3>Rubriques</h3>
          <ul>
            <li><a href="{url_for('categories/solutions-locataires.html')}">Solutions locataires</a></li>
            <li><a href="{url_for('categories/isolation-portes-fenetres.html')}">Portes &amp; Fenêtres</a></li>
            <li><a href="{url_for('categories/murs-plafonds-sols.html')}">Murs, plafonds &amp; sols</a></li>
            <li><a href="{url_for('categories/acoustique-teletravail.html')}">Télétravail &amp; écho</a></li>
            <li><a href="{url_for('categories/equipements-mesure.html')}">Équipements &amp; mesure</a></li>
          </ul>
        </div>
        <div class="footer-col">
          <h3>Informations</h3>
          <ul>
            <li><a href="{url_for('a-propos.html')}">À propos &amp; méthodologie</a></li>
            <li><a href="{url_for('mentions-legales.html')}">Mentions légales</a></li>
            <li><a href="{url_for('confidentialite.html')}">Confidentialité (RGPD)</a></li>
            <li><a href="{url_for('credits.html')}">Crédits photographiques</a></li>
            <li><a href="{url_for('rss.xml')}">Flux RSS</a></li>
          </ul>
        </div>
      </div>
      <div class="footer-bottom">
        <span>&copy; {year} {esc_site} — Acoustique domestique en appartement.</span>
        <span>Photographies libres de droits via <a href="https://pixabay.com/" rel="noopener" target="_blank">Pixabay</a> (<a href="{url_for('credits.html')}">voir tous les crédits</a>).</span>
      </div>
    </div>
  </footer>

  <script src="{url_for('assets/app.js')}" defer></script>
</body>
</html>
"""


def render_article_card(post: dict, img_info: dict, url_for) -> str:
    cat_slug = post["category"]
    cat_lbl = category_label(cat_slug, post.get("category_label", ""))
    search_blob = normalize_search(
        f"{post['title']} {post.get('summary', '')} {cat_lbl} {post.get('target_keyword', '')}"
    )
    return f"""<article class="article-card reveal" data-category="{html.escape(cat_slug)}" data-search="{html.escape(search_blob)}">
      <a class="card-media" href="{url_for('articles/' + post['slug'] + '.html')}">
        <img src="{url_for('assets/images/' + img_info['filename'])}" alt="{html.escape(img_info['alt'])}" width="{int(img_info['width'])}" height="{int(img_info['height'])}" loading="lazy" decoding="async">
      </a>
      <div class="card-body">
        <div class="card-badge">{html.escape(cat_lbl)}</div>
        <h3 class="card-title"><a href="{url_for('articles/' + post['slug'] + '.html')}">{html.escape(post['title'])}</a></h3>
        <p class="card-excerpt">{html.escape(post.get('summary', ''))}</p>
        <div class="card-meta">
          <span>Mis à jour le {html.escape(post.get('updated_at', post.get('published_at', '')))}</span>
          <span>{int(post.get('reading_minutes', 5))} min de lecture</span>
        </div>
      </div>
    </article>"""


def render_diagnostic_section() -> str:
    return """<section class="section" id="diagnostic">
      <div class="container">
        <div class="section-head reveal">
          <span class="section-kicker">Outil interactif</span>
          <h2>Quel type de bruit subissez-vous ?</h2>
          <p>Sélectionnez votre situation pour obtenir immédiatement un plan d’action réaliste, fondé sur la physique du son, et éviter les achats inefficaces.</p>
        </div>

        <div class="diag-shell reveal" id="diagnostic-tool">
          <div>
            <div class="diag-group">
              <span class="diag-label">1. Origine principale du bruit</span>
              <div class="diag-chips">
                <button type="button" class="diag-chip is-active" data-group="noise" data-value="porte-entree" aria-pressed="true">Palier / porte d’entrée</button>
                <button type="button" class="diag-chip" data-group="noise" data-value="bruit-rue" aria-pressed="false">Rue / fenêtre</button>
                <button type="button" class="diag-chip" data-group="noise" data-value="echo-bureau" aria-pressed="false">Écho en télétravail</button>
                <button type="button" class="diag-chip" data-group="noise" data-value="mur-mitoyen" aria-pressed="false">Voix / mur mitoyen</button>
                <button type="button" class="diag-chip" data-group="noise" data-value="pas-dessus" aria-pressed="false">Pas du voisin du dessus</button>
                <button type="button" class="diag-chip" data-group="noise" data-value="vibrations" aria-pressed="false">Lave-linge / vibrations</button>
              </div>
            </div>

            <div class="diag-group">
              <span class="diag-label">2. Votre statut dans le logement</span>
              <div class="diag-chips">
                <button type="button" class="diag-chip is-active" data-group="status" data-value="locataire" aria-pressed="true">Locataire (sans travaux)</button>
                <button type="button" class="diag-chip" data-group="status" data-value="proprietaire" aria-pressed="false">Propriétaire</button>
              </div>
            </div>

            <div class="diag-group">
              <span class="diag-label">3. Budget envisagé</span>
              <div class="diag-chips">
                <button type="button" class="diag-chip" data-group="budget" data-value="petit" aria-pressed="false">Moins de 80 €</button>
                <button type="button" class="diag-chip is-active" data-group="budget" data-value="moyen" aria-pressed="true">80 à 250 €</button>
                <button type="button" class="diag-chip" data-group="budget" data-value="confort" aria-pressed="false">Plus de 250 €</button>
              </div>
            </div>
          </div>

          <div class="diag-output" id="diagnostic-result" aria-live="polite"></div>
        </div>
      </div>
    </section>"""


def render_physics_diagram() -> str:
    return """<section class="section" id="physique">
      <div class="container">
        <div class="section-head reveal">
          <span class="section-kicker">Principe fondamental</span>
          <h2>Isolation phonique vs absorption acoustique</h2>
          <p>C’est la confusion n° 1 qui coûte le plus cher en appartement : un matériau qui supprime l’écho d’une pièce n’arrête presque jamais le bruit venant d’un voisin.</p>
        </div>

        <div class="diagram-grid">
          <div class="diagram-card reveal">
            <h3>1. Isolation phonique (bloquer)</h3>
            <p>Objectif : empêcher le son extérieur ou voisin d’entrer. Cela demande de la <strong>masse</strong>, de l’<strong>étanchéité à l’air</strong> (joints) et une <strong>désolidarisation</strong>.</p>
            <svg class="diagram-svg" viewBox="0 0 480 200" role="img" aria-label="Schéma d’isolation phonique : une paroi lourde et étanche renvoie l’onde sonore extérieure">
              <text x="20" y="26" fill="var(--text-secondary)" font-size="12" font-family="Inter, sans-serif" font-weight="600">SOURCE EXTERNE (RUE / VOISIN)</text>
              <text x="325" y="26" fill="var(--text-secondary)" font-size="12" font-family="Inter, sans-serif" font-weight="600">VOTRE PIÈCE</text>
              <rect x="220" y="42" width="40" height="136" rx="6" fill="var(--accent)" opacity="0.22" stroke="var(--accent)" stroke-width="2"/>
              <text x="240" y="114" fill="var(--text)" font-size="11" font-family="Inter, sans-serif" font-weight="700" text-anchor="middle" transform="rotate(-90 240 114)">PAROI LOURDE + JOINTS</text>
              <path d="M 35 110 Q 65 70, 95 110 T 155 110 T 212 110" fill="none" stroke="var(--accent)" stroke-width="3" stroke-linecap="round"/>
              <path d="M 205 110 L 194 103 M 205 110 L 194 117" stroke="var(--accent)" stroke-width="2.5" stroke-linecap="round"/>
              <path d="M 210 132 Q 165 156, 120 144" fill="none" stroke="var(--text-tertiary)" stroke-width="2" stroke-dasharray="5 5"/>
              <text x="118" y="166" fill="var(--text-tertiary)" font-size="11" font-family="Inter, sans-serif">Onde réfléchie</text>
              <path d="M 272 110 Q 305 104, 340 110 T 415 110" fill="none" stroke="var(--accent)" stroke-width="1.5" opacity="0.5"/>
              <text x="348" y="142" fill="var(--text-secondary)" font-size="11" font-family="Inter, sans-serif" text-anchor="middle">Énergie fortement atténuée</text>
            </svg>
          </div>

          <div class="diagram-card reveal">
            <h3>2. Absorption acoustique (amortir)</h3>
            <p>Objectif : supprimer l’écho et la réverbération <strong>à l’intérieur</strong> de votre pièce grâce à des matériaux <strong>poreux et épais</strong> (tapis, rideaux, panneaux ≥ 4 cm).</p>
            <svg class="diagram-svg" viewBox="0 0 480 200" role="img" aria-label="Schéma d’absorption acoustique : un panneau poreux épais dissipe l’onde sonore interne en chaleur">
              <text x="20" y="26" fill="var(--text-secondary)" font-size="12" font-family="Inter, sans-serif" font-weight="600">VOIX / SOURCE INTERNE</text>
              <text x="315" y="26" fill="var(--text-secondary)" font-size="12" font-family="Inter, sans-serif" font-weight="600">PANNEAU POREUX</text>
              <circle cx="72" cy="110" r="18" fill="var(--accent)" opacity="0.16" stroke="var(--accent)" stroke-width="2"/>
              <circle cx="72" cy="110" r="6" fill="var(--accent)"/>
              <path d="M 102 110 Q 145 64, 190 110 T 280 110 T 352 110" fill="none" stroke="var(--accent)" stroke-width="3" stroke-linecap="round"/>
              <path d="M 346 110 L 335 103 M 346 110 L 335 117" stroke="var(--accent)" stroke-width="2.5" stroke-linecap="round"/>
              <rect x="358" y="42" width="52" height="136" rx="8" fill="var(--accent)" opacity="0.14" stroke="var(--accent)" stroke-width="2" stroke-dasharray="4 3"/>
              <circle cx="376" cy="76" r="3" fill="var(--accent)" opacity="0.6"/>
              <circle cx="394" cy="96" r="3" fill="var(--accent)" opacity="0.6"/>
              <circle cx="378" cy="120" r="3" fill="var(--accent)" opacity="0.6"/>
              <circle cx="392" cy="146" r="3" fill="var(--accent)" opacity="0.6"/>
              <line x1="422" y1="42" x2="422" y2="178" stroke="var(--border-strong)" stroke-width="4"/>
              <text x="220" y="168" fill="var(--text-secondary)" font-size="11" font-family="Inter, sans-serif" text-anchor="middle">L’énergie se dissipe dans les fibres : plus d’écho parasite</text>
            </svg>
          </div>
        </div>
      </div>
    </section>"""


def render_equipment_box(product_types: list[str], affiliates: dict, amazon_tag: str) -> str:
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
            btn_html = ""
            if url:
                has_any_link = True
                if "amazon." in url and amazon_tag and "tag=" not in url:
                    sep = "&" if "?" in url else "?"
                    url = f"{url}{sep}tag={amazon_tag}"
                btn_html = (
                    f'<a class="btn-accent" href="{html.escape(url)}" '
                    f'rel="nofollow sponsored noopener" target="_blank">Voir la fiche produit &rarr;</a>'
                )
            items_html.append(
                f"""<li class="equip-item">
                  <div class="equip-item-info"><strong>{name}</strong><span>{note}</span></div>
                  {btn_html}
                </li>"""
            )

        groups_html.append(
            f"""<div class="equip-group">
              <h3>{html.escape(cfg.get('title', ptype))}</h3>
              <p class="equip-criteria"><strong>Critère clé :</strong> {html.escape(cfg.get('criteria', ''))}</p>
              <ul class="equip-list">{''.join(items_html)}</ul>
            </div>"""
        )

    if not groups_html:
        return ""

    disclosure_txt = DEFAULT_AFFILIATE_DISCLOSURE
    if has_any_link:
        banner_title = "Liens affiliés — Transparence"
    else:
        banner_title = "Transparence & liens affiliés"

    return f"""<section class="affiliate-box" aria-labelledby="equip-heading">
      <div class="affiliate-banner">
        <div><strong>{banner_title} :</strong> {html.escape(disclosure_txt)}</div>
      </div>
      <h2 id="equip-heading">Équipements et critères techniques à vérifier</h2>
      {''.join(groups_html)}
    </section>"""


def render_about_page(site_name: str, contact_email: str, url_for) -> str:
    esc_site = html.escape(site_name)
    esc_email = html.escape(contact_email)
    return f"""<section class="page-banner">
      <div class="container">
        <nav class="breadcrumb" aria-label="Fil d’Ariane">
          <a href="{url_for('')}">Accueil</a><span>/</span><span>À propos</span>
        </nav>
        <h1>À propos de {esc_site}</h1>
        <p>Des guides pratiques et honnêtes sur l’acoustique domestique en appartement, fondés sur la physique du son plutôt que sur les promesses publicitaires.</p>
      </div>
    </section>
    <div class="container">
      <div class="prose-page">
        <h2>Notre ligne éditoriale</h2>
        <ul>
          <li><strong>Rigueur physique :</strong> distinguer systématiquement l’isolation phonique (bloquer un bruit extérieur ou voisin) de l’absorption acoustique (réduire la réverbération d’une pièce).</li>
          <li><strong>Priorité aux locataires :</strong> privilégier les gestes réversibles, mesurables et adaptés aux budgets maîtrisés, sans perte de caution.</li>
          <li><strong>Sécurité du logement :</strong> rappeler qu’une entrée d’air ou une bouche de VMC ne doit jamais être obstruée.</li>
        </ul>

        <h2>Transparence sur l’utilisation d’outils d’IA</h2>
        <p>Les guides publiés sur {esc_site} sont rédigés avec l’assistance d’outils d’intelligence artificielle, structurés autour de règles techniques strictes et supervisés par l’éditeur. Aucun faux avis client, faux témoignage ni mesure inventée n’est publié sur ce site.</p>

        <h2>Financement et liens affiliés</h2>
        <p>Certains guides peuvent intégrer des liens affiliés vers des marchands partenaires. Lorsque c’est le cas, un encadré visible le signale directement à proximité des liens concernés. Une éventuelle commission perçue n’entraîne aucun surcoût pour le lecteur.</p>

        <h2>Contact</h2>
        <p>Pour signaler une erreur technique, proposer un sujet ou exercer vos droits : <a href="mailto:{esc_email}">{esc_email}</a>.</p>
      </div>
    </div>"""


def render_legal_page(site_name: str, owner_name: str, contact_email: str, url_for) -> str:
    esc_site = html.escape(site_name)
    esc_owner = html.escape(owner_name)
    esc_email = html.escape(contact_email)
    return f"""<section class="page-banner">
      <div class="container">
        <nav class="breadcrumb" aria-label="Fil d’Ariane">
          <a href="{url_for('')}">Accueil</a><span>/</span><span>Mentions légales</span>
        </nav>
        <h1>Mentions légales</h1>
        <p>Informations réglementaires relatives à l’édition et à l’hébergement du site {esc_site}.</p>
      </div>
    </section>
    <div class="container">
      <div class="prose-page">
        <h2>Éditeur du site</h2>
        <p><strong>Responsable de publication :</strong> {esc_owner}<br>
        <strong>Contact :</strong> <a href="mailto:{esc_email}">{esc_email}</a></p>

        <h2>Hébergement</h2>
        <p>Ce site statique est hébergé gratuitement par <strong>GitHub Pages</strong> — GitHub, Inc., 88 Colin P Kelly Jr St, San Francisco, CA 94107, États-Unis.</p>

        <h2>Liens affiliés et transparence éditoriale</h2>
        <p>{esc_site} peut participer à des programmes d’affiliation et percevoir une rémunération sur les achats éligibles effectués via les liens signalés dans nos encadrés dédiés, sans surcoût pour l’utilisateur. Certains contenus sont élaborés avec l’assistance d’outils d’intelligence artificielle puis contrôlés par l’éditeur.</p>

        <h2>Propriété intellectuelle et crédits</h2>
        <p>Les textes originaux et schémas SVG sont propres à {esc_site}. Les photographies utilisées sur le site sont des œuvres libres de droits issues de Pixabay ; leurs auteurs sont attribués individuellement sur la page <a href="{url_for('credits.html')}">Crédits photographiques</a>.</p>

        <h2>Limitation de responsabilité</h2>
        <p>Les informations publiées ont une vocation purement informative. Elles ne se substituent ni au diagnostic d’un acousticien professionnel, ni aux règles de sécurité de votre logement (ventilation, électricité), ni à votre contrat de bail ou règlement de copropriété.</p>
      </div>
    </div>"""


def render_privacy_page(site_name: str, contact_email: str, goatcounter_code: str, url_for) -> str:
    esc_site = html.escape(site_name)
    esc_email = html.escape(contact_email)
    analytics_note = (
        "<p><strong>Mesure d’audience sans cookies :</strong> ce site utilise GoatCounter afin de connaître le nombre de pages consultées "
        "sans déposer de cookie publicitaire ni suivre les internautes d’un site à l’autre.</p>"
        if goatcounter_code
        else "<p><strong>Absence de traceurs publicitaires :</strong> ce site statique ne dépose aucun cookie publicitaire ni traceur tiers par défaut.</p>"
    )
    return f"""<section class="page-banner">
      <div class="container">
        <nav class="breadcrumb" aria-label="Fil d’Ariane">
          <a href="{url_for('')}">Accueil</a><span>/</span><span>Confidentialité</span>
        </nav>
        <h1>Politique de confidentialité (RGPD)</h1>
        <p>Comment {esc_site} respecte votre vie privée et minimise la collecte de données.</p>
      </div>
    </section>
    <div class="container">
      <div class="prose-page">
        <h2>Cookies et stockage local</h2>
        {analytics_note}
        <p>Votre préférence d’affichage (mode clair ou mode sombre) est enregistrée uniquement sur votre propre appareil via <code>localStorage</code> et n’est jamais transmise à un serveur externe.</p>

        <h2>Données échangées par e-mail</h2>
        <p>Ce site ne comporte aucun formulaire de collecte de données personnelles. Si vous nous écrivez à <a href="mailto:{esc_email}">{esc_email}</a>, votre adresse sert exclusivement à vous répondre. Conformément au RGPD, vous pouvez demander l’effacement de tout échange sur simple demande à cette même adresse.</p>

        <h2>Polices et liens externes</h2>
        <p>Les polices typographiques sont chargées via Google Fonts. Lorsque vous cliquez sur un lien externe ou un lien affilié, la politique de confidentialité du site marchand concerné s’applique.</p>
      </div>
    </div>"""


def render_credits_page(manifest_items: dict, url_for) -> str:
    cards = []
    seen_ids = set()
    for key, entry in sorted(manifest_items.items()):
        pid = entry.get("pexels_id")
        if pid and pid in seen_ids:
            continue
        if pid:
            seen_ids.add(pid)
        files = entry.get("files", {})
        thumb = files.get("-card") or files.get("-sm") or files.get("main")
        if not thumb:
            continue
        author = html.escape(entry.get("photographer", "Contributeur Pixabay"))
        author_url = html.escape(entry.get("photographer_url", "https://pixabay.com/"))
        photo_url = html.escape(entry.get("pexels_url", "https://pixabay.com/"))
        alt = html.escape(entry.get("alt", "Photographie Pixabay"))
        cards.append(
            f"""<article class="credit-card">
              <img src="{url_for('assets/images/' + thumb['filename'])}" alt="{alt}" width="{int(thumb['width'])}" height="{int(thumb['height'])}" loading="lazy" decoding="async">
              <div class="credit-card-body">
                <strong>Photo par <a href="{author_url}" rel="noopener" target="_blank">{author}</a></strong>
                <div><a href="{photo_url}" rel="noopener" target="_blank">Voir l’original sur Pixabay &rarr;</a></div>
              </div>
            </article>"""
        )

    grid_html = "".join(cards) if cards else "<p>Les crédits photographiques s’afficheront ici après téléchargement des médias Pixabay.</p>"
    return f"""<section class="page-banner">
      <div class="container">
        <nav class="breadcrumb" aria-label="Fil d’Ariane">
          <a href="{url_for('')}">Accueil</a><span>/</span><span>Crédits photographiques</span>
        </nav>
        <h1>Crédits photographiques</h1>
        <p>Toutes les photographies présentes sur le site sont de vraies images libres de droits issues de la plateforme Pixabay, converties au format WebP pour la rapidité de chargement.</p>
      </div>
    </section>
    <div class="container">
      <div class="prose-page" style="max-width: 100%;">
        <div class="credits-grid">{grid_html}</div>
      </div>
    </div>"""