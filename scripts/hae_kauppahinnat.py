"""Hinnat kaupoista ja vuokraamoista, joilla ei ole kumppanifeediä (Villen päätös 2026-12-03: kaikki hinnat
päivitetään kerran viikossa, eikä sivuilla saa näkyä vanhoja tarkistuspäiviä).

Käyttö: python3 scripts/hae_kauppahinnat.py   (npm run hae:kauppahinnat; ajetaan viikoittain GitHub Actionsissa)

1. Tuotteet, joiden ostopaikka on muu kuin kumppanikauppa: Ryobi (Prisma), Ströme (Verkkokauppa.com) ja Tefal Clean It
   Hot & Cold (OBH Nordica). Hinta luetaan kaupan tuotesivulta, ja tulos kirjoitetaan tiedostoon
   src/data/kauppahinnat.json, jonka content.config.ts yhdistää tuotteisiin (hinta, hinta ennen alennusta ja
   tarkistuspäivä). Ostosivun osoite luetaan merkkikohtaisesta datasta, joten uusi tuote tarvitsee vain rivin TUOTTEET-listaan.
2. Vuokrahinnat (src/data/vuokrahinnat.json): Pesurivuokraus.fi ja Vuokraamo 24/7 luetaan sivun tekstistä. Kärcher
   Center Vantaan Rentle-kauppa toimii vain selaimessa, joten se luetaan Playwrightilla, jos se on asennettu
   (GitHub Actionsissa on). Vuokraamon tarkistuspäivä päivittyy vain, jos hinta löytyi sivulta.

Jos hintaa ei löydy, edellinen arvo säilyy ja skripti tulostaa rivin "EI HINTAA", jonka pull request näyttää.
"""

import datetime
import html
import json
import pathlib
import re
import sys
import urllib.request

JUURI = pathlib.Path(__file__).resolve().parent.parent
ULOS = JUURI / 'src/data/kauppahinnat.json'
VUOKRAT = JUURI / 'src/data/vuokrahinnat.json'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
TANAAN = datetime.date.today().isoformat()

# Tuotteen id → (merkkitiedosto, kauppa).
TUOTTEET = {
    'ryobi-rdc18-1c20g': ('ryobi', 'prisma'),
    'ryobi-rdc18bl-0': ('ryobi', 'prisma'),
    'strome-powerclean-56a': ('strome', 'verkkokauppa'),
    'tefal-clean-it-hot-cold-iz7021f0': ('tefal', 'obh'),
}


def hae(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as v:
        return v.read().decode('utf-8', errors='replace')


def teksti(sivu):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', sivu)))


def prisma(sivu, _url):
    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', sivu, re.S):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        for x in d if isinstance(d, list) else [d]:
            if x.get('@type') == 'Product':
                tarjous = x.get('offers') or {}
                tarjous = tarjous[0] if isinstance(tarjous, list) else tarjous
                if tarjous.get('price') is not None:
                    return float(tarjous['price']), None
    return None


def verkkokauppa(sivu, url):
    pid = re.search(r'/product/(\d+)/', url).group(1)
    m = re.search(r'"pid":' + pid + r'[^{}]*?"price":\{"current":([\d.]+)[^}]*?"original":([\d.]+)', sivu)
    if not m:
        return None
    nyt, normaali = float(m.group(1)), float(m.group(2))
    return nyt, normaali if normaali > nyt else None


def obh(sivu, _url):
    m = re.search(r'class="product-detail__price">(.*?)</div>', sivu, re.S)
    luvut = [float(x.replace(',', '.')) for x in re.findall(r'(\d+(?:,\d{2})?)\s*EUR', m.group(1))] if m else []
    if not luvut:
        return None
    return min(luvut), max(luvut) if max(luvut) > min(luvut) else None


LUKIJAT = {'prisma': prisma, 'verkkokauppa': verkkokauppa, 'obh': obh}


def kauppahinnat():
    vanha = json.loads(ULOS.read_text(encoding='utf-8')) if ULOS.exists() else {'tuotteet': {}}
    tulos = dict(vanha['tuotteet'])
    for tid, (merkki, kauppa) in TUOTTEET.items():
        t = next(x for x in json.loads((JUURI / f'src/data/tuotteet/{merkki}.json').read_text(encoding='utf-8')) if x['id'] == tid)
        url = t['ostopaikka']['url']
        try:
            hinta = LUKIJAT[kauppa](hae(url), url)
        except Exception as virhe:  # noqa: BLE001
            hinta = None
            print(f'  {tid}: {virhe}', file=sys.stderr)
        if hinta is None:
            print(f'EI HINTAA: {t["nimi"]} ({url}); edellinen hinta säilyy', file=sys.stderr)
            continue
        tulos[tid] = {'hinta': hinta[0], 'hintaEnnenAlennusta': hinta[1], 'haettu': TANAAN}
        print(f'  {t["merkki"]} {t["nimi"]:32} {hinta[0]} €' + (f' (ennen {hinta[1]} €)' if hinta[1] else ''), file=sys.stderr)
    ULOS.write_text(json.dumps({'tuotteet': tulos}, ensure_ascii=False, indent='\t') + '\n', encoding='utf-8')


def vantaa():
    """Kärcher Center Vantaan Puzzi 8/1 -tuotesivu (Rentle). Palauttaa alkaen-hinnan tai None."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('  Playwright puuttuu, Kärcher Center Vantaata ei tarkistettu', file=sys.stderr)
        return None
    with sync_playwright() as p:
        selain = p.chromium.launch()
        sivu = selain.new_page()
        sivu.goto('https://rentle.store/karchersuomi/l/centervantaa/product/OyH1rG2DOsNppxH4hc8i', timeout=60000)
        sivu.wait_for_selector('text=Varaa alk.', timeout=30000)
        m = re.search(r'Varaa alk\.\s*(\d+)\s*EUR', sivu.inner_text('body'))
        selain.close()
    return int(m.group(1)) if m else None


def vuokrat():
    data = json.loads(VUOKRAT.read_text(encoding='utf-8'))
    for v in data:
        hinta = None
        try:
            if v['vuokraamo'] == 'Pesurivuokraus.fi':
                m = re.search(r'Vuokraa tekstiilipesuri\s*(\d+)\s*€\s*/\s*vrk', teksti(hae(v['lahde'])))
                hinta = int(m.group(1)) if m else None
            elif v['vuokraamo'] == 'Vuokraamo 24/7':
                m = re.search(r'Puzzi 8/1\s*Vuokrahinta alkaen\s*(\d+)\s*€\s*/\s*(\d+)\s*h', teksti(hae(v['lahde'])))
                if m:
                    hinta = int(m.group(1))
                    v['hinnat'][0]['kesto'] = f'{m.group(2)} tuntia'
            elif v['vuokraamo'] == 'Kärcher Center Vantaa':
                hinta = vantaa()
        except Exception as virhe:  # noqa: BLE001
            print(f'  {v["vuokraamo"]}: {virhe}', file=sys.stderr)
        if hinta is None:
            print(f'EI HINTAA: {v["vuokraamo"]} ({v["lahde"]}); edellinen hinta ja tarkistuspäivä säilyvät', file=sys.stderr)
            continue
        v['hinnat'][0]['hinta'] = hinta
        v['tarkistettu'] = TANAAN
        print(f'  {v["vuokraamo"]:24} {hinta} € / {v["hinnat"][0]["kesto"]}', file=sys.stderr)
    VUOKRAT.write_text(json.dumps(data, ensure_ascii=False, indent='\t') + '\n', encoding='utf-8')


if __name__ == '__main__':
    kauppahinnat()
    vuokrat()
