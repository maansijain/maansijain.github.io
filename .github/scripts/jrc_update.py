"""Keeps maansijain.com/jresearchcenter/ in step with the J Research Center YouTube channel.

Reads the channel's public feed. When a new full session (not a Short) is public and its
description says "Protocol 005, The Inheritance of Scarcity, is a ...", the script
  - saves the video's own YouTube thumbnail to jresearchcenter/covers/
  - adds a card with the hook, title and protocol name, in protocol order
  - removes that protocol from "future transmissions"
New Shorts go to the front of the carousel with their real YouTube cover. A Short titled
"LINE | EFT Tapping ..." also becomes a card in the swipe game, if its description links to a
full session that is on the page.
Only Season 01 (protocols 001 to 030) is handled. Existing cards are never changed.
Run by .github/workflows/jresearchcenter.yml. Standard library only.
"""
import html, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET

CHANNEL = 'UC-AAsjaGpmL6saw4FefYYyg'
FEED = os.environ.get('JRC_FEED') or f'https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}'
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'jresearchcenter'))
PAGE = os.path.join(ROOT, 'index.html')
STATE = os.path.join(ROOT, 'videos.json')
NS = {'a': 'http://www.w3.org/2005/Atom', 'y': 'http://www.youtube.com/xml/schemas/2015', 'm': 'http://search.yahoo.com/mrss/'}


def get(url, tries=4, wait=5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (maansijain.com page updater)', 'Accept-Language': 'en'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:
            print(f'try {i + 1} failed for {url}: {e}')
            if i == tries - 1:
                raise
            time.sleep(wait * (i + 1))


def first_lower(s):
    """page style is lowercase: lower the first letter of each sentence, but never the word I."""
    return re.sub(r"(^|[.?!]\s+)([A-Z])(?=[a-z])", lambda m: m[1] + m[2].lower(), s)


def sessions(feed):
    """every public full session in the feed that names its protocol."""
    for e in ET.fromstring(feed).findall('a:entry', NS):
        vid = e.findtext('y:videoId', '', NS)
        title = e.findtext('a:title', '', NS).strip()
        link = e.find('a:link', NS)
        text = ' '.join((e.findtext('m:group/m:description', '', NS) or '').split())
        if not re.fullmatch(r'[\w-]{11}', vid) or (link is not None and '/shorts/' in link.get('href', '')):
            continue
        m = re.search(r'\bProtocol (\d{3}), ([^,]{3,80}), is an? ', text)
        if not m or not 1 <= int(m[1]) <= 30:
            print(f'skipped (no season 01 protocol in its description): {title}')
            continue
        # "A guided EFT tapping session for ... . HOOK. Protocol 005, ..."
        before = text[:m.start()].strip()
        hook = re.sub(r'^A guided EFT tapping session[^.?!]*[.?!]\s*', '', before)
        if hook == before or len(hook) > 200:
            hook = ''
        yield {'n': m[1], 'id': vid, 'title': title.split(' | ')[0].strip(), 'name': m[2].strip(), 'hook': first_lower(hook)}


def length(vid):
    try:
        m = re.search(rb'"lengthSeconds":"(\d+)"', get(f'https://www.youtube.com/watch?v={vid}', 1))
        return f'{int(m[1]) // 60}:{int(m[1]) % 60:02d}' if m else ''
    except Exception:
        return ''


def cover(vid, n):
    for size in ('maxresdefault', 'hqdefault'):
        try:
            data = get(f'https://i.ytimg.com/vi/{vid}/{size}.jpg', 2)
        except Exception:
            continue
        if data[:2] == b'\xff\xd8' and len(data) > 3000:
            os.makedirs(os.path.join(ROOT, 'covers'), exist_ok=True)
            with open(os.path.join(ROOT, 'covers', f'{n}.jpg'), 'wb') as f:
                f.write(data)
            return True
    return False


def card(v, time_):
    t = html.escape(re.sub(r'\b(?!(?:EFT|I)\b)\w+', lambda m: m[0].lower(), v['title']))
    name = html.escape(v['name']) + (f', {time_}' if time_ else '')
    lead = html.escape(v['hook'], quote=False) or t
    meta = f'{t}<br>{name}' if v['hook'] else name
    return (f'<li><a href="https://www.youtube.com/watch?v={v["id"]}" target="_blank" rel="noopener" data-goatcounter-click="jrc-youtube-{v["n"]}">'
            f'<span class="cover"><img src="covers/{v["n"]}.jpg" alt="" loading="lazy"></span>\n'
            f'<span class="hook">{lead}</span>\n<span class="meta">{meta}</span></a></li>')


SCENES = ['crowd', 'paddle', 'run', 'sofa', 'easel', 'viewer', 'sold', 'crates']  # drawings already in the page
GAME_MAX = 24


def shorts(feed):
    """every public Short in the feed, oldest first."""
    out = []
    for e in ET.fromstring(feed).findall('a:entry', NS):
        vid, link = e.findtext('y:videoId', '', NS), e.find('a:link', NS)
        if re.fullmatch(r'[\w-]{11}', vid) and link is not None and '/shorts/' in link.get('href', ''):
            out.append({'id': vid, 'title': e.findtext('a:title', '', NS).strip(), 'text': e.findtext('m:group/m:description', '', NS) or ''})
    return out[::-1]


def short_cover(vid):
    for size in ('oardefault', 'oar2', 'maxresdefault', 'hqdefault'):
        try:
            data = get(f'https://i.ytimg.com/vi/{vid}/{size}.jpg', 1)
        except Exception:
            continue
        if data[:2] == b'\xff\xd8' and len(data) > 3000:
            os.makedirs(os.path.join(ROOT, 'shorts'), exist_ok=True)
            with open(os.path.join(ROOT, 'shorts', f'{vid}.jpg'), 'wb') as f:
                f.write(data)
            print(f'cover for {vid}: {size}')
            return True
    return False


def add_shorts(page, feed, state):
    reel = re.search(r'(<section class="reel".*?<ul[^>]*>)', page, re.S)
    deck = re.search(r'(<ul class="deck"[^>]*>)(.*?)(</ul>)', page, re.S)
    if not reel or not deck:
        print('no shorts sections in the page')
        return page
    known = set(re.findall(r'youtube\.com/shorts/([\w-]{11})', page))
    new_reel, game = '', re.findall(r'<li .*?</li>', deck[2], re.S)
    for v in shorts(feed):
        if v['id'] in known:
            continue
        if not short_cover(v['id']):
            print(f'{v["id"]}: no cover yet, trying again next time')
            continue
        new_reel = (f'<li><a href="https://www.youtube.com/shorts/{v["id"]}" target="_blank" rel="noopener" data-v="{v["id"]}" '
                    f'aria-label="{html.escape(v["title"])}"><img src="shorts/{v["id"]}.jpg" alt="" loading="lazy"></a></li>') + new_reel
        print(f'added short: {v["title"]}')
        line, _, rest = v['title'].partition(' | ')
        n = next((n for n, full in state.items() if full in v['text']), None)
        if rest.startswith('EFT Tapping') and n:
            line = re.sub(r"\b(?!(?:EFT|I)\b)\w+", lambda m: m[0].lower(), line)
            line += '' if line[-1] in '.?!' else '.'
            m = re.search(rf'jrc-youtube-{n}".*?<span class="meta">[^<]*<br>[^<]*?, (\d+):\d\d</span>', page, re.S)
            game.insert(0, f'<li data-v="{v["id"]}" data-full="{state[n]}" data-len="{m[1] + " minutes" if m else ""}">'
                        f'<span class="g-bar"><span>J Research Center</span><span>{n}</span></span><p>{html.escape(line, quote=False)}</p>'
                        f'<svg viewBox="0 88 181 130" aria-hidden="true"><use href="#s-{SCENES[len(game) % len(SCENES)]}" width="181" height="272"/></svg></li>')
    page = page.replace(reel[1], reel[1] + new_reel, 1)
    return page.replace(deck[0], deck[1] + ''.join(game[:GAME_MAX]) + deck[3], 1)


# feed of the channel's full sessions only, so dates of older ones can be read too
LONG_FEED = f'https://www.youtube.com/feeds/videos.xml?playlist_id=UULF{CHANNEL[2:]}'
DATES = os.path.join(ROOT, 'dates.json')
URL = 'https://maansijain.com/jresearchcenter/'


def plain(s):
    return html.unescape(re.sub(r'<[^>]+>', ' ', s)).strip()


def add_schema(page, feed):
    """hidden structured data: what J Research Center is, and its full sessions as videos."""
    dates = json.load(open(DATES, encoding='utf-8')) if os.path.exists(DATES) else {}
    feeds = [feed]
    try:
        feeds.append(get(LONG_FEED, 2))
    except Exception as e:
        print(f'no feed of full sessions today: {e}')
    for f in feeds:
        for e in ET.fromstring(f).findall('a:entry', NS):
            vid, day = e.findtext('y:videoId', '', NS), e.findtext('a:published', '', NS)
            if day and '/shorts/' not in (e.find('a:link', NS).get('href', '') if e.find('a:link', NS) is not None else ''):
                dates.setdefault(vid, day)
    videos = [('SbCXHaPsqZo', "What Is EFT Tapping? A Complete Beginner's Guide", 'an introduction to EFT tapping and the nine tapping points. no prior experience is required.', '6:08')]
    block = re.search(r'<ul class="eps">\n(.*?)\n\s*</ul>', page, re.S)
    for li in re.findall(r'<li>.*?</li>', block[1], re.S):
        vid = re.search(r'watch\?v=([\w-]{11})', li)[1]
        hook = plain(re.search(r'<span class="hook">(.*?)</span>', li, re.S)[1])
        meta = re.search(r'<span class="meta">(.*?)</span>', li, re.S)[1].split('<br>')
        t = re.search(r', (\d+:\d\d)$', meta[-1])
        name = plain(meta[0]) if len(meta) > 1 else hook
        videos.append((vid, name, f'{hook} a free guided session by J Research Center, a fictional research institute.' if len(meta) > 1 else name, t[1] if t else ''))
    items = []
    for vid, name, text, t in videos:
        if vid not in dates:
            print(f'no date known yet for {vid}, left out of the search data')
            continue
        v = {'@type': 'VideoObject', 'name': name, 'description': text, 'uploadDate': dates[vid],
             'thumbnailUrl': f'https://i.ytimg.com/vi/{vid}/hqdefault.jpg', 'url': f'https://www.youtube.com/watch?v={vid}',
             'embedUrl': f'https://www.youtube.com/embed/{vid}', 'inLanguage': 'en', 'isPartOf': {'@id': URL + '#center'}}
        if t:
            v['duration'] = 'PT{}M{}S'.format(*map(int, t.split(':')))
        items.append(v)
    graph = [
        {'@type': 'CreativeWorkSeries', '@id': URL + '#center', 'name': 'J Research Center', 'url': URL, 'inLanguage': 'en',
         'description': 'a fictional, artist led research institute with free guided EFT tapping sessions. the institution and its personnel are fictional. the practice is real.',
         'about': ['EFT tapping', 'Emotional Freedom Techniques', 'money anxiety', 'scarcity mindset', 'receiving money'],
         'sameAs': ['https://www.youtube.com/@jresearchcenter']},
        {'@type': 'WebPage', '@id': URL, 'url': URL, 'name': plain(re.search(r'<title>(.*?)</title>', page)[1]), 'inLanguage': 'en',
         'mainEntity': {'@id': URL + '#center'}, 'isPartOf': {'@type': 'WebSite', 'url': 'https://maansijain.com/'}}] + items
    data = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    with open(DATES, 'w', encoding='utf-8') as f:
        json.dump(dict(sorted(dates.items())), f, indent=1)
        f.write('\n')
    print(f'search data: {len(items)} sessions')
    return re.sub(r'(<script type="application/ld\+json" id="jrc-schema">).*?(</script>)', lambda m: m[1] + data + m[2], page, count=1, flags=re.S)


def main():
    page = open(PAGE, encoding='utf-8').read()
    block = re.search(r'(<ul class="eps">\n)(.*?)(\n\s*</ul>)', page, re.S)
    if not block:
        sys.exit('the list of protocols was not found in the page')
    cards = {re.search(r'jrc-youtube-(\d{3})', li)[1]: li for li in re.findall(r'<li>.*?</li>', block[2], re.S)}
    state = json.load(open(STATE, encoding='utf-8')) if os.path.exists(STATE) else {}
    feed = get(FEED, 6, 60)
    found = sorted(sessions(feed), key=lambda v: v['n'])
    print('on youtube:', ', '.join(v['n'] for v in found) or 'none in the latest feed')
    for v in found:
        if v['n'] in cards:
            state.setdefault(v['n'], v['id'])
            continue
        if not cover(v['id'], v['n']):
            print(f'{v["n"]}: no thumbnail yet, trying again next time')
            continue
        cards[v['n']] = card(v, length(v['id']))
        state[v['n']] = v['id']
        print(f'added {v["n"]}: {v["title"]}')
        page = re.sub(rf'<li><b>{v["n"]}</b>.*?</li>', '', page, flags=re.S)
    new = '\n'.join(cards[n] for n in sorted(cards))
    page = re.sub(r'(<ul class="eps">\n).*?(\n\s*</ul>)', lambda m: m[1] + new + m[2], page, count=1, flags=re.S)
    page = re.sub(r'\s*<p class="label">Future transmissions</p>\s*<ul>\s*</ul>', '', page)
    page = add_shorts(page, feed, state)
    page = add_schema(page, feed)
    with open(PAGE, 'w', encoding='utf-8') as f:
        f.write(page)
    with open(STATE, 'w', encoding='utf-8') as f:
        json.dump(dict(sorted(state.items())), f, indent=1)
        f.write('\n')


if __name__ == '__main__':
    main()
