"""Build the shared home and mirror both apartment sites from their source ZIPs."""
from pathlib import Path, PurePosixPath
import shutil
import sys
import urllib.request
import json
import zipfile
from sekula_links import update_html, CSS

root = Path(__file__).resolve().parent
output = root / 'site'
if output.exists():
    shutil.rmtree(output)
output.mkdir()
for name in ('index.html', 'home.css'):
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
    index.write_text(update_html(index.read_text(), unit, portal='../', peer_url=f'../{other}/', peer_image=f'../{other}/photo_01.jpg'))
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
(output / '.nojekyll').touch()
