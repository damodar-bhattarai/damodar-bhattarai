"""Update the marked profile sections from public portfolio discovery feeds."""
import argparse
import datetime as dt
import html
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ORIGIN = 'https://damodar.dev'
ROOT = Path(__file__).resolve().parents[2]


def fetch(path):
    request = urllib.request.Request(ORIGIN + path, headers={'User-Agent': 'DamodarProfileSync/1.0'})
    with urllib.request.urlopen(request, timeout=30) as response:
        if urllib.parse.urlsplit(response.url).netloc != 'damodar.dev':
            raise ValueError('Feed redirected away from the portfolio')
        data = response.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError('Feed exceeds size limit')
    return data.decode('utf-8')


def safe_url(url, prefix):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != 'https' or parts.netloc != 'damodar.dev' or not parts.path.startswith(prefix) or parts.query or parts.fragment or any(c in url for c in '\r\n<>"()\\ '):
        raise ValueError('Unexpected public page URL')
    return url


def plain(text):
    text = ' '.join(html.unescape(text).split())
    return re.sub(r'([\\`*_{}\[\]()<>#!|])', r'\\\1', text)


def catalogue(document):
    result = {}
    for heading, prefix in [('Services', '/services/'), ('Projects', '/portfolio/')]:
        section = re.search(r'^## ' + heading + r'\s*\n(.*?)(?=^## |\Z)', document, re.M | re.S)
        if not section:
            raise ValueError('Missing catalogue section: ' + heading)
        entries = re.findall(r'^- \[(.+?)\]\((https://[^\s]+?)\): (.*?) \[Markdown\]\([^\n]+\)\s*$', section[1], re.M)
        if not entries or len(entries) != len(re.findall(r'^- \[', section[1], re.M)):
            raise ValueError('Empty or malformed catalogue section: ' + heading)
        result[heading.lower()] = '\n'.join('- [{}]({}): {}'.format(plain(title), safe_url(url, prefix), plain(description)) for title, url, description in entries)
    return result


def blogs(document):
    channel = ET.fromstring(document).find('channel')
    if channel is None:
        raise ValueError('Missing RSS channel')
    entries = []
    for item in channel.findall('item')[:5]:
        title, url = item.findtext('title'), item.findtext('link')
        if not title or not url:
            raise ValueError('Incomplete RSS item')
        entries.append('- [{}]({})'.format(plain(title), safe_url(url, '/blogs/')))
    if not entries:
        raise ValueError('Empty RSS feed')
    return '\n'.join(entries)


def replace_section(document, section, content):
    start, end = '<!-- portfolio:' + section + ':start -->', '<!-- portfolio:' + section + ':end -->'
    if document.count(start) != 1 or document.count(end) != 1:
        raise ValueError('Missing or repeated README markers: ' + section)
    before, rest = document.split(start)
    _, after = rest.split(end)
    return before + start + '\n' + content + '\n' + end + after


def due(state, now):
    previous = state.get('blogs')
    return not previous or now.date() - dt.datetime.fromisoformat(previous).date() >= dt.timedelta(days=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--section', choices=['all', 'catalogue', 'blogs'], default='all')
    parser.add_argument('--respect-cadence', action='store_true')
    args = parser.parse_args()
    readme = ROOT / 'README.md'
    state_file = ROOT / '.github/profile-sync-state.json'
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    now = dt.datetime.now(dt.timezone.utc)
    sections = {}
    if args.section in ('all', 'catalogue'):
        sections.update(catalogue(fetch('/llms.txt')))
    if args.section in ('all', 'blogs') and (not args.respect_cadence or due(state, now)):
        sections['blogs'] = blogs(fetch('/feed.xml'))
        state['blogs'] = now.isoformat()
    document = readme.read_text()
    for section, content in sections.items():
        document = replace_section(document, section, content)
    # Validate every requested source and marker before changing either file.
    readme.write_text(document)
    state_file.write_text(json.dumps(state, indent=2) + '\n')
    print('Updated sections: ' + (', '.join(sections) or 'none; next blog refresh is not due'))


if __name__ == '__main__':
    main()
