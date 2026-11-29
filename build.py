"""Build the shared home and mirror both apartment sites from their source ZIPs."""
from pathlib import Path, PurePosixPath
import shutil
import sys
import urllib.request
import json
import re
import zipfile
from sekula_links import update_html, CSS

root = Path(__file__).resolve().parent
output = root / 'site'
if output.exists():
    shutil.rmtree(output)
output.mkdir()
for name in ('index.html', 'home.css', 'favicon.png'):
    shutil.copy2(root / name, output / name)
for unit in ('kun', 'tkon'):
    source = Path(sys.argv[1]) / f'source-{unit}' / 'website.zip'
    target = output / unit
    target.mkdir()
    with zipfile.ZipFile(source) as archive:
        for name in archive.namelist():
            path = PurePosixPath(name)
            if path.is_absolute() or '..' in path.parts:
                raise ValueError('Invalid ZIP path')
            if name.endswith('/') or path.parts[0] in ('.github', 'scripts'):
                continue
            archive.extract(name, target)
    index = target / 'index.html'
    other = 'tkon' if unit == 'kun' else 'kun'
    html = update_html(index.read_text(), unit, portal='../', peer_url=f'../{other}/', peer_image=f'../{other}/photo_01.jpg')
    url = f'https://apartmanisekula.com/{unit}/'
    capacity_label = '4 osobe' if unit == 'kun' else '6 osoba'
    title = f'Apartman {unit.upper()} za {capacity_label} | Apartmani Sekula – Tkon, Pašman'
    description = (
        'Apartmani Sekula u Tkonu na Pašmanu. KUN za do 4 osobe, dvije spavaće sobe, '
        'more oko 100 m, klima i WiFi. Provjerite datume i pošaljite upit domaćinu.'
        if unit == 'kun' else
        'Apartmani Sekula u Tkonu na Pašmanu. TKON za do 6 osoba, tri spavaće sobe '
        'i privatna terasa s pogledom na more. Provjerite datume i cijenu boravka.'
    )
    html = re.sub(r'<title>.*?</title>', f'<title>{title}</title>', html, count=1, flags=re.S)
    html = re.sub(r'<meta name="description"[^>]*>', f'<meta name="description" content="{description}">', html, count=1)
    for prop, value in [('og:title', title), ('og:description', description),
                        ('og:image', f'{url}photo_01.jpg')]:
        html = re.sub(r'<meta property="' + prop + r'"[^>]*>',
                      f'<meta property="{prop}" content="{value}">', html, count=1)
    html = re.sub(r'<link rel="canonical"[^>]*>\s*', '', html)
    html = re.sub(r'<meta property="og:(url|site_name)"[^>]*>\s*', '', html)
    html = html.replace('</head>', f'  <link rel="canonical" href="{url}">\n'
                        '  <link rel="icon" type="image/png" sizes="96x96" href="../favicon.png">\n'
                        f'  <meta property="og:url" content="{url}">\n'
                        '  <meta property="og:site_name" content="Apartmani Sekula">\n</head>', 1)
    index.write_text(html)
    (target / 'sekula.css').write_text(CSS)
    try:
        url = f'https://alensekula-ship-it.github.io/apartman-{unit}/busy-dates.json'
        request = urllib.request.Request(url, headers={'User-Agent': 'Apartmani Sekula availability mirror', 'Cache-Control': 'no-cache'})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        if not isinstance(data.get('busy'), list) or not data.get('updated'):
            raise ValueError('Invalid availability snapshot')
        (target / 'busy-dates.json').write_text(json.dumps(data, ensure_ascii=False))
        print(f'{unit}: copied original availability timestamp; complete={data.get("complete")}')
    except Exception:
        # Never label a failed download fresh. The client expires the existing snapshot.
        print(f'{unit}: using packaged availability snapshot, subject to the freshness check')
    print(f'{unit}: built with original prices, photographs and inquiry calculator')
(output / 'robots.txt').write_text(
    'User-agent: *\nAllow: /\n\nSitemap: https://apartmanisekula.com/sitemap.xml\n'
)
urls = ['https://apartmanisekula.com/', 'https://apartmanisekula.com/kun/',
        'https://apartmanisekula.com/tkon/']
(output / 'sitemap.xml').write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join(f'  <url><loc>{url}</loc></url>\n' for url in urls)
    + '</urlset>\n'
)
(output / '.nojekyll').touch()
