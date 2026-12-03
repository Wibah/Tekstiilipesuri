"""Tulostaa hintamuutokset verrattuna main-haaraan viikoittaisen hintapäivityksen pull requestia varten.

Käyttö: python3 scripts/hintamuutokset.py [vertailuhaara]   (oletus origin/main)

Vertaa tuotteiden hintaa, ostopaikkaa ja myynnissä-tilaa (merkkidata, kumppanihinnat, kauppahinnat ja Kärcherin
affiliate-tiedot) sekä vuokrahintoja.
"""

import json
import pathlib
import subprocess
import sys

JUURI = pathlib.Path(__file__).resolve().parent.parent
VERTAILU = sys.argv[1] if len(sys.argv) > 1 else 'origin/main'
MERKIT = ['karcher', 'karcher-lisamallit', 'bissell', 'tefal', 'ryobi', 'strome', 'shark']


def lue(polku, vanha):
    try:
        if vanha:
            return json.loads(subprocess.check_output(['git', 'show', f'{VERTAILU}:{polku}'], cwd=JUURI, stderr=subprocess.DEVNULL))
        return json.loads((JUURI / polku).read_text(encoding='utf-8'))
    except (subprocess.CalledProcessError, FileNotFoundError, ValueError):
        return None


def tuotteet(vanha):
    """id → (nimi, hinta, ostopaikan nimi, myynnissä) samassa järjestyksessä kuin content.config.ts yhdistää."""
    tulos = {}
    for m in MERKIT:
        for t in lue(f'src/data/tuotteet/{m}.json', vanha) or []:
            tulos[t['id']] = [f"{t['merkki']} {t['nimi']}", t.get('hinta'), t['ostopaikka']['nimi'], t.get('myynnissa')]
    for i, k in ((lue('src/data/kauppahinnat.json', vanha) or {}).get('tuotteet') or {}).items():
        if i in tulos:
            tulos[i][1], tulos[i][3] = k['hinta'], True
    for i, k in ((lue('src/data/kumppanihinnat.json', vanha) or {}).get('tuotteet') or {}).items():
        if i in tulos and not tulos[i][3]:
            tulos[i][1:] = [k['hinta'], k['ostopaikka']['nimi'], True]
    for i, a in ((lue('src/data/affiliate.json', vanha) or {}).get('tuotteet') or {}).items():
        if i in tulos:
            tulos[i][1:] = [a['hinta'], a['ostopaikka']['nimi'] + ' (affiliate)', True]
    return tulos


def main():
    vanhat, uudet = tuotteet(True), tuotteet(False)
    rivit = []
    for i, (nimi, hinta, kauppa, myynnissa) in uudet.items():
        v = vanhat.get(i)
        if not v:
            rivit.append(f'- UUSI: {nimi} {hinta} € ({kauppa})')
            continue
        muut = []
        if v[1] != hinta:
            muut.append(f'{v[1]} € → {hinta} €')
        if v[2] != kauppa:
            muut.append(f'{v[2]} → {kauppa}')
        if v[3] != myynnissa:
            muut.append('myynnissä' if myynnissa else 'ei myynnissä')
        if muut:
            rivit.append(f'- {nimi}: ' + ', '.join(muut))
    vanhat_vuokrat = {v['vuokraamo']: v for v in lue('src/data/vuokrahinnat.json', True) or []}
    for v in lue('src/data/vuokrahinnat.json', False) or []:
        ennen = vanhat_vuokrat.get(v['vuokraamo'])
        if ennen and ennen['hinnat'] != v['hinnat']:
            rivit.append(f"- Vuokra {v['vuokraamo']}: {ennen['hinnat']} → {v['hinnat']}")
    print('\n'.join(rivit) if rivit else 'Ei hinta-, kauppa- tai saatavuusmuutoksia.')


if __name__ == '__main__':
    main()
