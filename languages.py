"""Build localized pages over the shared apartment content and booking scripts."""
import csv
import json
import re
from html import escape
from html.parser import HTMLParser
from pathlib import PurePosixPath
from posixpath import relpath
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlsplit, urlunsplit
from zipfile import ZipFile

ORIGIN = 'https://apartmanisekula.com'
LANGUAGES = {
    'hr': ('Hrvatski', 'hr-HR', 'Jezik'),
    'en': ('English', 'en-GB', 'Language'),
    'sl': ('Slovenščina', 'sl-SI', 'Jezik'),
    'de': ('Deutsch', 'de-DE', 'Sprache'),
    'cs': ('Čeština', 'cs-CZ', 'Jazyk'),
    'sk': ('Slovenčina', 'sk-SK', 'Jazyk'),
    'hu': ('Magyar', 'hu-HU', 'Nyelv'),
}
PAGES = ('', 'kun', 'tkon')
SCRIPTS = ('script.js', 'availability.js', 'pricing.js')
UNTRANSLATED = {
    'Apartmani Sekula', 'Sekula', 'KUN', 'TKON', 'WhatsApp',
    'alen.sekula@gmail.com', '✉️ alen.sekula@gmail.com',
    'WhatsApp · +385 95 251 2033',
}

# The calendar, gallery and calculator use the original scripts from both apartments.
# These are their guest-facing messages. The expressions in templates remain executable.
SCRIPT_MESSAGES = (
    'prošli datum', 'rezervacije nisu otvorene', 'nedostupno',
    'slobodno prema zadnjem osvježavanju', 'raspoloživost nije potvrđena',
    'Crveno: nedostupno. Bijelo: slobodno prema zadnjem osvježavanju Bookinga i Airbnba. Termin potvrđuje domaćin.',
    'Raspoloživost trenutačno nije potvrđena. Za provjeru termina pošalji upit domaćinu.',
    'Odaberi datum dolaska i kasniji datum odlaska.',
    'Datum dolaska ne može biti u prošlosti.',
    'Dolazak je moguć najranije tri dana unaprijed. Odaberi kasniji datum.',
    'Apartman prima najviše ${maxGuests} osoba.',
    'Odabrano razdoblje nije u cjeniku.',
    'Za odabrano razdoblje cijena još nije objavljena. Pošalji upit domaćinu.',
    'Odabrani termin sadrži nedostupna noćenja. Odaberi drugi termin ili pošalji upit.',
    'Za odabrano razdoblje minimalni boravak je ${minimum} noćenja.',
    'Odaberi datume za izračun ukupne cijene apartmana.',
    'Cjenik trenutačno nije dostupan. Pošalji upit za cijenu i termin.',
    'Za odabrane datume pritisni Izračunaj cijenu.',
    'Ukupno: ${money} za ${quote.nights} noćenja i cijeli apartman. Čišćenje je uključeno.',
    'Termin je slobodan prema zadnjem osvježavanju kalendara.',
    'Raspoloživost treba provjeriti s domaćinom.',
    'Ovo je izračun za upit. Domaćin mora potvrditi rezervaciju.',
    'Pozdrav, zanima me ${form.dataset.apartmentName} od ${date(arrival.value)} do ${date(departure.value)} za ${guests.value} osoba (${quote.nights} noćenja). Izračunata cijena za cijeli boravak: ${money}. Molim potvrdu termina, cijene i uvjeta rezervacije.',
    'Upit za ${form.dataset.apartmentName}',
    'Dnevni boravak i kuhinja', 'Blagovaonica', 'Dnevni boravak', 'Spavaća soba',
    'Kupaona', 'Hodnik', 'Terasa s pogledom na more', 'Kuhinja', 'Dvokrevetna soba',
    'Soba s krevetima', 'WC', 'Tuš',
)
JS_MESSAGE = re.compile(
    r"(?P<quote>['`])(?P<message>" + '|'.join(map(re.escape, SCRIPT_MESSAGES))
    + r")(?P<space> ?)(?P=quote)"
)


def page_path(language, page):
    components = [part for part in (language if language != 'hr' else '', page) if part]
    return '/' + '/'.join(components) + ('/' if components else '')


def translate_path(current, target):
    if current == target:
        return './'
    return relpath(target, current) + ('/' if target.endswith('/') else '')


def language_menu(language, page):
    name, _, label = LANGUAGES[language]
    links = []
    for code, (native, _, _) in LANGUAGES.items():
        href = translate_path(page_path(language, page), page_path(code, page))
        current = ' aria-current="page"' if code == language else ''
        links.append(
            f'<li><a href="{href}" lang="{code}" hreflang="{code}"{current}>{native}</a></li>'
        )
    return (
        f'<details class="language-picker"><summary aria-label="{label}: {name}">{name}</summary>'
        f'<ul>{"".join(links)}</ul></details>'
    )


def add_navigation(html, language, page):
    language_links = ''.join(
        f'  <link rel="alternate" hreflang="{code}" href="{ORIGIN}{page_path(code, page)}">\n'
        for code in LANGUAGES
    )
    language_links += f'  <link rel="alternate" hreflang="x-default" href="{ORIGIN}{page_path("hr", page)}">\n'
    html = html.replace(
        '</head>',
        '  <link rel="stylesheet" href="'
        + translate_path(page_path(language, page), '/languages.css')
        + '?v=20261129-2">\n' + language_links + '</head>',
        1,
    )
    end = '</nav>\n<!-- SEKULA NAV END -->' if page else '</header>'
    menu = language_menu(language, page)
    if page:
        return html.replace(end, menu + '\n' + end, 1)
    return html.replace(end, menu + end, 1)


class Translation:
    def __init__(self, catalog, language, missing):
        self.catalog = catalog
        self.language = language
        self.missing = missing

    def __call__(self, source):
        key = ' '.join(source.split())
        if not re.search(r'[^\W\d_]', key) or key in UNTRANSLATED:
            return source
        if key not in self.catalog:
            self.missing.add(key)
            return source
        leading = source[:len(source) - len(source.lstrip())]
        trailing = source[len(source.rstrip()):]
        return leading + self.catalog[key][self.language] + trailing


class LocalizedPage(HTMLParser):
    def __init__(self, language, page, translate):
        super().__init__()
        self.language = language
        self.page = page
        self.translate = translate
        self.path = page_path(language, page)
        self.parts = []
        self.raw = False
        self.structured_data = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        self.raw = tag in ('script', 'style')
        self.structured_data = tag == 'script' and attributes.get('type') == 'application/ld+json'
        if tag == 'html':
            attributes['lang'] = self.language
        if tag == 'meta':
            if attributes.get('property') == 'og:url':
                attributes['content'] = ORIGIN + self.path
            if attributes.get('name') == 'description' or attributes.get('property') in ('og:title', 'og:description'):
                attributes['content'] = self.translate(attributes['content'])
        for key in ('alt', 'title', 'aria-label', 'placeholder', 'data-apartment-name'):
            if key in attributes:
                attributes[key] = self.translate(attributes[key])
        for key in ('href', 'src'):
            if key in attributes:
                attributes[key] = self.local_url(attributes[key], tag, attributes.get('rel'))
        rendered = ''.join(
            f' {name}="{escape(value, quote=True)}"' if value is not None else f' {name}'
            for name, value in attributes.items()
        )
        self.parts.append(f'<{tag}{rendered}>')

    def local_url(self, value, tag, rel):
        if rel == 'canonical':
            return ORIGIN + self.path
        url = urlsplit(value)
        if url.netloc == 'wa.me' or url.scheme == 'mailto':
            if url.query:
                translated = [
                    (key, self.translate(text) if key in ('text', 'body', 'subject') else text)
                    for key, text in parse_qsl(url.query, keep_blank_values=True)
                ]
                return urlunsplit(url._replace(query=urlencode(translated, quote_via=quote)))
            return value
        if url.netloc or url.scheme or not url.path:
            return value
        if tag == 'script' and url.path in SCRIPTS:
            return value
        if tag == 'img' and url.path == f'qr_apartman_{self.page}.png':
            return value
        original_path = urljoin(page_path('hr', self.page), url.path)
        target = next((page for page in PAGES if original_path == page_path('hr', page)), None)
        next_path = page_path(self.language, target) if target is not None else original_path
        return urlunsplit(url._replace(path=translate_path(self.path, next_path)))

    def handle_endtag(self, tag):
        self.parts.append(f'</{tag}>')
        if tag in ('script', 'style'):
            self.raw = False
            self.structured_data = False

    def handle_data(self, data):
        if self.structured_data:
            schema = json.loads(data)
            for item in schema['@graph']:
                if item['@type'] == 'WebSite':
                    item['inLanguage'] = self.language
                elif 'description' in item:
                    item['description'] = self.translate(item['description'])
            self.parts.append('\n' + json.dumps(schema, indent=2, ensure_ascii=False) + '\n')
        elif self.raw:
            self.parts.append(data)
        else:
            self.parts.append(escape(self.translate(data), quote=False))

    def handle_comment(self, data):
        self.parts.append(f'<!--{data}-->')

    def handle_decl(self, decl):
        self.parts.append(f'<!{decl}>')


def translate_script(source, language, page, translate):
    def replace_message(match):
        message = translate(match['message']) + match['space']
        if match['quote'] == '`':
            return '`' + message.replace('\\', '\\\\').replace('`', '\\`') + '`'
        return json.dumps(message, ensure_ascii=False)

    localized = JS_MESSAGE.sub(replace_message, source)
    localized = localized.replace('Zadnje osvježavanje:', translate('Zadnje osvježavanje:'))
    localized = localized.replace("'hr-HR'", repr(LANGUAGES[language][1]))
    # Data and photos continue to come from the exact same files as the Croatian pages.
    for file in ('busy-dates.json', 'direct-prices.json'):
        path = translate_path(page_path(language, page), f'/{page}/{file}')
        localized = localized.replace(f"fetch('{file}", f"fetch('{path}")
    photo_path = translate_path(page_path(language, page), f'/{page}/photo_')
    return re.sub(r"(src:\s*')photo_", lambda match: match[1] + photo_path, localized)


def build_languages(root, output):
    with (root / 'translations.tsv').open(encoding='utf-8', newline='') as file:
        catalog = {}
        for row in csv.DictReader(file, delimiter='\t'):
            key = row.pop('hr')
            if key in catalog or set(row) != set(LANGUAGES) - {'hr'} or not all(row.values()):
                raise ValueError(f'Invalid translation row: {key}')
            templates = re.findall(r'\$\{[^{}]+\}', key)
            if any(sorted(re.findall(r'\$\{[^{}]+\}', value)) != sorted(templates) for value in row.values()):
                raise ValueError(f'Placeholder mismatch: {key}')
            catalog[key] = row
    with ZipFile(root / 'language-qr.zip') as archive:
        qr_codes = {
            (language, page): archive.read(f'{language}/{page}.png')
            for language in LANGUAGES for page in PAGES if page
        }
    (output / 'languages.css').write_bytes((root / 'languages.css').read_bytes())
    urls = []
    missing = set()
    for page in PAGES:
        source_path = output / page
        original = (source_path / 'index.html').read_text(encoding='utf-8')
        for language in LANGUAGES:
            path = page_path(language, page)
            target = output / PurePosixPath(path.lstrip('/'))
            target.mkdir(parents=True, exist_ok=True)
            if page:
                (target / f'qr_apartman_{page}.png').write_bytes(qr_codes[language, page])
            html = original
            if language != 'hr':
                translate = Translation(catalog, language, missing)
                parser = LocalizedPage(language, page, translate)
                parser.feed(original)
                parser.close()
                html = ''.join(parser.parts)
                if page:
                    for script in SCRIPTS:
                        script_source = (source_path / script).read_text(encoding='utf-8')
                        (target / script).write_text(
                            translate_script(script_source, language, page, translate),
                            encoding='utf-8',
                        )
            (target / 'index.html').write_text(add_navigation(html, language, page), encoding='utf-8')
            urls.append(ORIGIN + path)
    (output / 'sitemap.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + ''.join(f'  <url><loc>{url}</loc></url>\n' for url in urls)
        + '</urlset>\n',
        encoding='utf-8',
    )
    # Future content edits in either source apartment must not block calendar publication.
    for key in sorted(missing):
        print(f'Missing translation: {key}')
