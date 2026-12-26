"""Check the published Greenline site from a checkout, without TF2 or the QA runs."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / 'site'
BASE = 'https://volty13.github.io/greenline/'
REPO = 'https://github.com/volty13/greenline'


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.urls = []
        self.labels = []

    def handle_starttag(self, name, attrs):
        for key, value in attrs:
            if key == 'id':
                assert value not in self.ids, f'Duplicate ID {value}'
                self.ids.add(value)
            if key in ('href', 'src'):
                self.urls.append(value)
            if key in ('aria-labelledby', 'aria-controls'):
                self.labels.extend(value.split())


def verify():
    manifest = (SITE / 'photos.js').read_text(encoding='utf8')
    match = re.fullmatch(r'const PHOTOS = (\[.*\]);\s*', manifest, re.S)
    assert match, 'Invalid photo manifest'
    rows = json.loads(match[1])
    ids = {row['id'] for row in rows}
    assert ids and len(ids) == len(rows)
    assert {'mid', 'glasshouse', 'stairgarden', 'brookblu', 'lobbywide', 'lastcheck',
            'terracered', 'terraceblu', 'spireupper', 'spirechoke', 'courtred', 'fitexitred'} <= ids
    # The website restores dynamic models in copied cameras for exactly these keys.
    assert {key for key in ids if key.startswith('pad')} == {
        'padredlast', 'padredsecond', 'padmid', 'padblusecond', 'padblulast'
    }
    expected = set()
    previous = 0
    for row in rows:
        key = row['id']
        assert set(row) == {'id', 'title', 'area', 'camera', 'previous'}
        assert re.fullmatch('[a-z0-9]+', key) and row['title'].strip() and row['area'].strip()
        assert isinstance(row['previous'], bool)
        number = r' -?(?:[0-9]*\.)?[0-9]+'
        assert re.fullmatch('setpos_exact' + number * 3 + '; setang' + number * 3, row['camera']), key
        frames = [f'thumbs/{key}', f'shots/{key}', f'shots/{key}-stock']
        if row['previous']:
            frames.append(f'shots/{key}-previous')
            previous += 1
        for frame in frames:
            file = SITE / (frame + '.webp')
            expected.add(file)
            with Image.open(file) as image:
                assert image.format == 'WEBP' and not image.is_animated, file
                if frame.startswith('thumbs/'):
                    assert image.size == (768, 432), file
                else:
                    assert image.size == (2560, 1440), file
                assert not {'exif', 'xmp'} & image.info.keys(), file
                image.load()
    assert expected == set(SITE.rglob('*.webp')), 'Unexpected image in site'
    page = Links()
    html = (SITE / 'index.html').read_text(encoding='utf8')
    page.feed(html)
    assert set(page.labels) <= page.ids
    for url in page.urls:
        if url.startswith('#'):
            assert url[1:] in page.ids, url
        elif not url.startswith('https://'):
            file = SITE / urlsplit(url).path
            assert file.is_file() and file.resolve().is_relative_to(SITE), url
    assets = [url for url in page.urls if url.endswith('.bsp')]
    assert len(assets) == 2 and len(set(assets)) == 1
    assert re.fullmatch(re.escape(REPO) + r'/releases/download/v\d+\.\d+\.\d+/cp_process_f12\.bsp', assets[0])
    for guide in (ROOT / 'README.md', ROOT / 'Greenline/README.md'):
        assert assets[0] in guide.read_text(encoding='utf8'), guide
    version = assets[0].split('/')[-2]
    assert f'data-release="{version}"' in html
    lead = re.search(r'<p class="lead">(.*?)</p>', html, re.S)
    assert lead and version in lead[1] and str(len(ids)) in lead[1]
    assert f'id="labelAfter">Greenline {version}<' in html
    for url in page.urls:
        if url.startswith(('shots/', 'thumbs/', 'app.js', 'photos.js')):
            assert urlsplit(url).query == 'v=' + version[1:], url
    assert REPO + '/releases/tag/' + version in page.urls
    assert REPO + '/blob/main/RESKINNING.md' in page.urls
    profile = (ROOT / 'Greenline/profile_build.py').read_text(encoding='utf8')
    assert re.search(r"'[0-9a-f]{64}':\s*'" + re.escape(version) + "'", profile)
    app = (SITE / 'app.js').read_text(encoding='utf8')
    assert set(re.findall(r"byId\('([^']+)'\)", app)) <= page.ids
    for name in ('features', 'first', 'areas'):
        group = re.search(r'const ' + name + r' = \[(.*?)\];', app, re.S)
        assert group, name
        values = re.findall(r"'([^']+)'", group[1])
        assert values and len(set(values)) == len(values), name
        if name == 'areas':
            assert set(values) == {'All'} | {row['area'] for row in rows}
        else:
            assert set(values) <= ids, name
    for file in [ROOT / 'README.md', ROOT / 'RESKINNING.md', SITE / 'README.md', *sorted((ROOT / 'Greenline').glob('*/README.md')),
                 ROOT / 'Greenline/mid/Quick start.md']:
        for key in re.findall(re.escape(BASE) + r'#view/([a-z0-9]+)', file.read_text(encoding='utf8')):
            assert key in ids, (file, key)
    print(f'{len(ids)} matched 1440p cameras, {previous} previous views, '
          f'{len(expected)} decoded WebPs. All local links and camera commands passed.')


if __name__ == '__main__':
    verify()
