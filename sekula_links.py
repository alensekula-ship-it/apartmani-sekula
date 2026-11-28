"""Shared navigation for the apartment pages; leaves prices and photos intact."""
from pathlib import Path
import re
from urllib.parse import quote

PORTAL = "https://alensekula-ship-it.github.io/apartmani-sekula/"
GROUP_TEXT = "Pozdrav, zanima me najam oba apartmana, KUN i TKON, za iste datume. Molim provjeru raspoloživosti i ponudu."
GROUP_WA = "https://wa.me/385952512033?text=" + quote(GROUP_TEXT)

CSS = """
.sekula-nav{background:#082a4a;color:#fff;display:flex;align-items:center;justify-content:space-between;gap:16px;padding:14px max(20px,calc((100% - 1180px)/2));font:600 15px/1.4 Arial,sans-serif;flex-wrap:wrap}
.sekula-nav a{color:#fff;text-decoration:none;padding:8px 0}.sekula-nav .sekula-brand{font:700 23px Georgia,serif;color:#e3b56b}.sekula-nav .sekula-links{display:flex;gap:20px;flex-wrap:wrap}.sekula-nav a[aria-current=page]{border-bottom:2px solid #e3b56b}.sekula-nav a:hover{text-decoration:underline}
.sekula-related{display:grid;grid-template-columns:150px 1fr;gap:24px;align-items:center;background:white;border:1px solid #dec9a8;border-radius:20px;padding:24px;margin:20px 0 48px}.sekula-related img{width:150px;height:125px;object-fit:cover;border-radius:12px}.sekula-related h2{text-align:left;font-size:24px;margin:0 0 10px;text-transform:none}.sekula-related p{font-size:17px;line-height:1.5;margin:8px 0 14px}.sekula-related a{color:#082a4a;font-weight:700}.sekula-related .sekula-peer{display:inline-block;background:#082a4a;color:white;text-decoration:none;padding:12px 18px;border-radius:12px;margin:0 16px 8px 0}.sekula-related a:focus-visible,.sekula-nav a:focus-visible{outline:3px solid #c99342;outline-offset:4px}
@media(max-width:600px){.sekula-nav{gap:5px;padding:12px 18px}.sekula-nav .sekula-brand{width:100%}.sekula-nav .sekula-links{gap:16px;font-size:14px}.sekula-related{grid-template-columns:1fr;padding:20px;gap:14px}.sekula-related img{width:100%;height:190px}}
"""

def update_html(html, unit, portal=PORTAL, peer_url=None, peer_image=None):
    other = "tkon" if unit == "kun" else "kun"
    other_capacity = 6 if other == "tkon" else 4
    capacity = 4 if unit == "kun" else 6
    peer_url = peer_url or f"https://alensekula-ship-it.github.io/apartman-{other}/"
    peer_image = peer_image or f"https://alensekula-ship-it.github.io/apartman-{other}/photo_01.jpg"
    home = portal
    unit_links = {unit: "#", other: peer_url}
    nav = f'''<!-- SEKULA NAV START -->
<nav class="sekula-nav" aria-label="Apartmani Sekula">
  <a class="sekula-brand" href="{home}">Apartmani Sekula</a>
  <div class="sekula-links"><a href="{home}">Oba apartmana</a><a href="{unit_links['kun']}"{' aria-current="page"' if unit == 'kun' else ''}>KUN · 4 osobe</a><a href="{unit_links['tkon']}"{' aria-current="page"' if unit == 'tkon' else ''}>TKON · 6 osoba</a></div>
</nav>
<!-- SEKULA NAV END -->'''
    detail = "Tri spavaće sobe i velika privatna terasa s pogledom na more." if other == "tkon" else "Dvije spavaće sobe za do četiri osobe, bez balkona i terase."
    related = f'''<!-- SEKULA RELATED START -->
<section class="sekula-related" aria-labelledby="sekulaOtherTitle">
  <a href="{peer_url}" aria-label="Pogledaj apartman {other.upper()}"><img src="{peer_image}" alt="Apartman {other.upper()}" loading="lazy" width="150" height="125"></a>
  <div><h2 id="sekulaOtherTitle">Imamo i drugi apartman</h2><p><strong>{other.upper()} — do {other_capacity} osoba.</strong> {detail} Trebate oba apartmana za iste datume? Pošaljite nam zajednički upit.</p><a class="sekula-peer" href="{peer_url}">Pogledaj {other.upper()}</a><a href="{GROUP_WA}" target="_blank" rel="noopener">Upit za oba apartmana</a></div>
</section>
<!-- SEKULA RELATED END -->'''
    if '<!-- SEKULA NAV START -->' in html:
        html = re.sub(r'<!-- SEKULA NAV START -->.*?<!-- SEKULA NAV END -->', lambda _: nav, html, flags=re.S)
        html = re.sub(r'<!-- SEKULA RELATED START -->.*?<!-- SEKULA RELATED END -->', lambda _: related, html, flags=re.S)
    else:
        html = html.replace('<body>', '<body>\n' + nav, 1)
        html = html.replace('  <section class="features">', related + '\n\n  <section class="features">', 1)
    if 'href="sekula.css' not in html:
        html = html.replace('</head>', '  <link rel="stylesheet" href="sekula.css?v=20261128">\n</head>', 1)
    return html
