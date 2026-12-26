"""Pobiera nagłówki z WP i VnExpress, tłumaczy wietnamskie na polski
i zapisuje wiadomosci.json. Uruchamiane co godzinę przez GitHub Actions."""
import html, json, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import timezone
from email.utils import parsedate_to_datetime

ILE = 3
PLIK = 'wiadomosci.json'
WP = ['https://wiadomosci.wp.pl/rss.xml', 'https://wiadomosci.wp.pl/ver,rss,rss.xml']
VN = ['https://vnexpress.net/rss/tin-moi-nhat.rss']


def pobierz(adres):
    r = urllib.request.Request(adres, headers={'User-Agent': 'zegar-rss/1.0 (+https://github.com/manhtu1-maker/zegar)'})
    with urllib.request.urlopen(r, timeout=30) as o:
        return o.read()


def czysty(t):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', t or ''))).strip()


def kanal(adresy):
    for a in adresy:
        try:
            wpisy = []
            for i in ET.fromstring(pobierz(a).strip()).iter('item'):
                tytul, link = czysty(i.findtext('title')), (i.findtext('link') or '').strip()
                try:
                    kiedy = int(parsedate_to_datetime(i.findtext('pubDate')).astimezone(timezone.utc).timestamp())
                except Exception:
                    kiedy = 0
                if tytul and link.startswith('https://'):
                    wpisy.append({'tytul': tytul, 'link': link, 'kiedy': kiedy})
            wpisy.sort(key=lambda w: -w['kiedy'])
            print(a, '->', len(wpisy), 'wpisów')
            if wpisy:
                return wpisy
        except Exception as e:
            print(a, '-> błąd:', e)
    return []


def tlumacz(t):
    q = urllib.parse.urlencode({'q': t[:450], 'langpair': 'vi|pl'})
    d = json.loads(pobierz('https://api.mymemory.translated.net/get?' + q))
    w = czysty(d['responseData']['translatedText'])
    if str(d.get('responseStatus')) != '200' or not w or 'MYMEMORY WARNING' in w.upper():
        raise RuntimeError(w or 'brak tłumaczenia')
    return w


def main():
    try:
        with open(PLIK, encoding='utf-8') as f:
            stare = json.load(f)
    except Exception:
        stare = {'wp': [], 'vn': []}
    pamiec = {w['link']: w['tytul'] for w in stare['vn']}
    vn = []
    for w in kanal(VN)[:ILE]:
        try:
            if w['link'] not in pamiec:
                pamiec[w['link']] = tlumacz(w['tytul'])
                print(w['tytul'], '=>', pamiec[w['link']])
                time.sleep(1)
            vn.append(dict(w, tytul=pamiec[w['link']]))
        except Exception as e:
            print('Tłumaczenie nie wyszło:', e)
    # Gdy brakuje nowych, zostają starsze, już przetłumaczone
    jest = {w['link'] for w in vn}
    vn = (vn + [w for w in stare['vn'] if w['link'] not in jest])[:ILE]
    nowe = {'wp': kanal(WP)[:ILE] or stare['wp'], 'vn': vn}
    with open(PLIK, 'w', encoding='utf-8') as f:
        json.dump(nowe, f, ensure_ascii=False, indent=1)
    print('WP:', len(nowe['wp']), 'VnExpress:', len(nowe['vn']))


if __name__ == '__main__':
    main()
