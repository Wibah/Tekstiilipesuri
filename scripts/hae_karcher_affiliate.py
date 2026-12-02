"""Kärcherin affiliate-linkit tekstiilipesuri.comin omalta Adtraction-kanavalta (Kärcher hyväksyi kanavan 2026-12-02).

Käyttö: python3 scripts/hae_karcher_affiliate.py   (npm run hae:karcher-affiliate, aja npm run hae:karcherin jälkeen)

Lataa Kärcherin tuotefeedin kanavalla 2137691255 ja kirjoittaa tiedoston src/data/affiliate.json:
- tuotteet: Kärcherin tekstiilipesurit (src/data/tuotteet/karcher.json), joita Kärcher.com myy (hinta-API:ssa hinta)
  ja jotka ovat feedissä varastossa. Ostolinkki on feedin seurantalinkki, hinta pysyy Kärcher.comin hinta-API:n
  hintana (sama kauppa, tuoreempi kuin feed). content.config.ts yhdistää nämä tuotteisiin (affiliate: true).
- karcherLinkit: Kärcher.comin 8-numeroinen tuotekoodi → seurantalinkki kaikille feedin varastossa oleville
  tuotteille. Pesuaineet ja varaosasivun lisävarusteet hakevat linkkinsä tästä (karcherAffiliate() tiedostossa
  src/lib/tuotteet.ts).

Tuotteet yhdistetään feedin riveihin Kärcher.comin tuotesivun osoitteen 8-numeroisella koodilla (esim.
se-3-compact-10815300.html → 10815300), joka on feedin linkissä parametrina cupa_sku. Kärcherin feed on joskus
vanhentunut (SE 4 Plus oli feedissä varastossa, vaikka Kärcher.com ei myynyt sitä 2026-12-01), joten tuote saa
affiliate-linkin vain, jos Kärcher.comin hinta-API:ssa on sille hinta.
"""

import csv
import datetime
import io
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

JUURI = pathlib.Path(__file__).resolve().parent.parent
ULOS = JUURI / 'src/data/affiliate.json'
KARCHER = JUURI / 'src/data/tuotteet/karcher.json'
KANAVA = '2137691255'  # tekstiilipesuri.comin oma kanava; ei painepesurit.fi:n eikä ikkunanpesurobotti.fi:n kanavaa
FEED = (
    'https://secure.adtraction.com/productfeed.htm?type=feed&format=CSV&encoding=UTF8&epi=0&zip=0'
    '&cdelim=tab&tdelim=singlequote&sd=0&sn=0&flat=0&apid=1855383366&asid=' + KANAVA + '&gsh=1&pfid=2231&gt=0'
)


def koodi(url):
    m = re.search(r'-(\d{8})\.html', url or '')
    return m.group(1) if m else None


def main():
    csv.field_size_limit(10**9)
    with urllib.request.urlopen(FEED, timeout=300) as vastaus:
        rivit = list(csv.DictReader(io.TextIOWrapper(vastaus, encoding='utf-8'), delimiter='\t', quotechar="'"))
    linkit = {}
    for r in rivit:
        if r.get('availability') != 'in_stock':
            continue
        q = urllib.parse.parse_qs(urllib.parse.urlparse(r['link']).query)
        sku = (q.get('cupa_sku') or [None])[0]
        if sku and f'as={KANAVA}' in r['link']:
            linkit[sku] = r['link']
    if not linkit:
        sys.exit('Feedissä ei ollut yhtään varastossa olevaa tuotetta tällä kanavalla; affiliate.jsonia ei muutettu.')

    tuotteet = {}
    for t in json.loads(KARCHER.read_text(encoding='utf-8')):
        linkki = linkit.get(koodi(t['lahde']))
        if t['myynnissa'] and t['hinta'] is not None and linkki:
            tuotteet[t['id']] = {
                'ostopaikka': {'nimi': 'Kärcher.com', 'url': linkki, 'napinTeksti': 'Siirry kauppaan'},
                'hinta': t['hinta'],
                'hintaEnnenAlennusta': t['hintaEnnenAlennusta'],
                'kuva': None,
            }
            print(f"  {t['nimi']:<34} {t['hinta']} €  affiliate", file=sys.stderr)
        elif t['myynnissa']:
            print(f"  {t['nimi']:<34} EI FEEDISSÄ VARASTOSSA (linkki jää Kärcher.comiin ilman provisiota)", file=sys.stderr)

    tulos = {'haettu': datetime.date.today().isoformat(), 'kanava': KANAVA, 'tuotteet': tuotteet, 'karcherLinkit': linkit}
    ULOS.write_text(json.dumps(tulos, ensure_ascii=False, indent='\t') + '\n', encoding='utf-8')
    print(f'{len(tuotteet)} tekstiilipesuria ja {len(linkit)} Kärcherin feedin tuotetta → {ULOS.relative_to(JUURI)}', file=sys.stderr)


if __name__ == '__main__':
    main()
