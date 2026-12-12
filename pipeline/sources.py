"""Fuentes de datos.

- Historia: openfootball (2019-20) + CSV de football-data.co.uk con xG de Understat y cuotas
  de cierre (2020-21 en adelante), del repositorio público anthonyliao77/Football-Match-Prediction.
- Temporada actual: resultados y estado en directo de football-data.org (competición "PD"),
  con comprobación contra su clasificación oficial; xG de la misma fuente pública cuando lo hay.
  Modo "local" para pruebas.
"""
from __future__ import annotations
import csv, json, os, unicodedata, urllib.request
from engine import ALIASES, load_history

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
OPENFOOTBALL = 'https://raw.githubusercontent.com/openfootball/football.json/master/{season}/es.1.json'
XG_CSV = 'https://raw.githubusercontent.com/anthonyliao77/Football-Match-Prediction/main/football_data/LaLiga/{file}'
# football-data.co.uk publica desde 2026-27 sus propios xG (HxG/AxG) y actualiza el CSV dos veces por semana.
# El de arriba (xG de Understat) dejó de actualizarse el 1 de noviembre de 2026, así que este rellena el hueco.
FD_CSV = 'https://www.football-data.co.uk/mmz4281/{code}/SP1.csv'
# Sus xG salen algo más bajos que los de Understat: en los 69 partidos con los dos, Understat suma un 11 % más.
# Se reescalan para que la temporada actual no parezca de menos goles que la historia (que es toda de Understat).
FD_XG_SCALE = 1.11
API = 'https://api.football-data.org/v4'

# Palabras clave -> nombre canónico (el que usa engine.py). Si sube un equipo nuevo
# y no está aquí, build.py se para y te dice qué nombre añadir.
KEYWORDS = [
    ('ath madrid', 'Atlético Madrid'), ('ath bilbao', 'Athletic'),
    ('espanyol', 'Espanyol'), ('real madrid', 'Real Madrid'), ('atletico', 'Atlético Madrid'),
    ('barcelona', 'Barcelona'), ('betis', 'Betis'), ('sevilla', 'Sevilla'), ('sociedad', 'Real Sociedad'),
    ('villarreal', 'Villarreal'), ('athletic', 'Athletic'), ('alaves', 'Alavés'), ('racing', 'Racing'),
    ('osasuna', 'Osasuna'), ('deportivo la coruna', 'Deportivo'), ('coruna', 'Deportivo'), ('rayo', 'Rayo Vallecano'),
    ('valencia', 'Valencia'), ('celta', 'Celta'), ('getafe', 'Getafe'), ('levante', 'Levante'), ('elche', 'Elche'),
    ('malaga', 'Málaga'), ('girona', 'Girona'), ('mallorca', 'Mallorca'), ('oviedo', 'Oviedo'), ('valladolid', 'Valladolid'),
    ('las palmas', 'Las Palmas'), ('leganes', 'Leganés'), ('almeria', 'Almería'), ('cadiz', 'Cádiz'), ('granada', 'Granada'),
    ('eibar', 'Eibar'), ('huesca', 'Huesca'), ('sporting', 'Sporting Gijón'), ('zaragoza', 'Zaragoza'),
    ('ath bilbao', 'Athletic'), ('ath madrid', 'Atlético Madrid'), ('espanol', 'Espanyol'), ('santander', 'Racing'), ('vallecano', 'Rayo Vallecano'),
]


def _plain(s: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn')


def canon(name: str) -> str:
    if name in ALIASES:
        return ALIASES[name]
    p = _plain(name)
    for kw, c in KEYWORDS:
        if kw in p:
            return c
    raise KeyError(f'Equipo sin mapear: "{name}". Añádelo a KEYWORDS en pipeline/sources.py')


def history(seasons: list[str], refresh: bool = False) -> list[dict]:
    """Descarga (o usa la caché de data/) las temporadas pasadas de openfootball."""
    os.makedirs(DATA, exist_ok=True)
    for s in seasons:
        f = os.path.join(DATA, f'es1_{s}.json')
        if refresh or not os.path.exists(f):
            urllib.request.urlretrieve(OPENFOOTBALL.format(season=s), f)
    return [m for m in load_history(DATA) if m['season'] in seasons]


def _get(path: str, token: str) -> dict:
    req = urllib.request.Request(API + path, headers={'X-Auth-Token': token})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def current_season_api(season_year: int, token: str):
    """Devuelve (jugados, pendientes, clasificación_oficial) de LaLiga vía football-data.org."""
    data = _get(f'/competitions/PD/matches?season={season_year}', token)
    played, pending = [], []
    for m in data['matches']:
        h, a = canon(m['homeTeam']['name']), canon(m['awayTeam']['name'])
        ft = (m.get('score') or {}).get('fullTime') or {}
        row = dict(date=m['utcDate'][:10], utc=m['utcDate'], home=h, away=a, matchday=m.get('matchday'), status=m['status'],
                   fd=(m['homeTeam'].get('id'), m['awayTeam'].get('id')))  # ids de football-data, para el directo al minuto
        if m['status'] in ('FINISHED', 'AWARDED') and ft.get('home') is not None:
            played.append({**row, 'hg': int(ft['home']), 'ag': int(ft['away'])})
        elif m['status'] != 'CANCELLED':
            pending.append(row)  # SCHEDULED, TIMED, POSTPONED, SUSPENDED, IN_PLAY, PAUSED
    st = _get(f'/competitions/PD/standings?season={season_year}', token)
    total = next(s for s in st['standings'] if s.get('type') == 'TOTAL')
    official = {canon(r['team']['name']): (r['won'], r['draw'], r['lost']) for r in total['table']}
    return played, pending, official


def current_season_local():
    """Modo de prueba: resultados verificados a 8-dic-2026 + calendario de openfootball."""
    from engine import ABBR
    inv = {v: k for k, v in ABBR.items()}
    cur = json.load(open(os.path.join(DATA, 'played_2627.json')))
    played = [dict(date=m['date'], utc=m['date'] + 'T20:00:00Z', home=inv[m['home']], away=inv[m['away']],
                   hg=m['hg'], ag=m['ag'], matchday=None, status='FINISHED') for m in cur]
    done = {(m['home'], m['away']) for m in played}
    cal = json.load(open(os.path.join(DATA, 'es1_2026-27.json')))['matches'] if os.path.exists(os.path.join(DATA, 'es1_2026-27.json')) else []
    caldict = {(canon(x['team1']), canon(x['team2'])): x for x in cal}
    teams = sorted({m['home'] for m in played} | {m['away'] for m in played})
    ko_path = os.path.join(DATA, 'kickoffs_local.json')  # horarios confirmados de la próxima jornada
    ko = json.load(open(ko_path)) if os.path.exists(ko_path) else {}
    pending = []
    for h in teams:
        for a in teams:
            if h != a and (h, a) not in done:
                x = caldict.get((h, a), {})
                key = f"{ABBR[h]}-{ABBR[a]}"
                utc = ko.get(key) or ((x['date'] + 'T' + x.get('time', '20:00') + ':00Z') if x.get('date') else None)
                pending.append(dict(date=utc[:10] if utc else None, utc=utc, home=h, away=a,
                                    matchday=17 if key in ko else (int(x['round'].split()[-1]) if x.get('round') else None),
                                    status='TIMED'))
    return played, pending, None


class Mismatch(Exception):
    pass


def check_against_official(played, official):
    """Seguridad: si nuestra tabla no cuadra con la oficial, no se publica nada."""
    if official is None:
        return
    tab = {}
    for m in played:
        for t, f, c in ((m['home'], m['hg'], m['ag']), (m['away'], m['ag'], m['hg'])):
            w, d, l = tab.get(t, (0, 0, 0))
            tab[t] = (w + (f > c), d + (f == c), l + (f < c))
    bad = {t: (tab.get(t), official[t]) for t in official if tab.get(t) != official[t]}
    if bad:
        raise Mismatch(f'la tabla calculada no coincide con la oficial: {bad}')


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_fd_csv(path: str, season: str, xg_cols=('home_xg', 'away_xg'), xg_scale: float = 1.0) -> list[dict]:
    """CSV estilo football-data.co.uk con columnas de xG (por defecto home_xg/away_xg, de Understat) y cuotas."""
    out = []
    for r in csv.DictReader(open(path, encoding='utf-8-sig')):
        if r.get('FTHG', '') == '':
            continue
        d, m, y = r['Date'].split('/'); y = ('20' + y) if len(y) == 2 else y
        odds = None
        for keys in (('PSCH', 'PSCD', 'PSCA'), ('AvgCH', 'AvgCD', 'AvgCA'), ('PSH', 'PSD', 'PSA'), ('AvgH', 'AvgD', 'AvgA')):
            v = [_num(r.get(k)) for k in keys]
            if all(v):
                odds = v; break
        out.append(dict(season=season, date=f'{y}-{m}-{d}', home=canon(r['HomeTeam']), away=canon(r['AwayTeam']),
                        hg=int(float(r['FTHG'])), ag=int(float(r['FTAG'])),
                        hxg=_scale(_num(r.get(xg_cols[0])), xg_scale), axg=_scale(_num(r.get(xg_cols[1])), xg_scale), odds=odds))
    return out


def _scale(x, k):
    return None if x is None else round(x * k, 3)


def _xg_file(season: str, refresh: bool) -> str:
    a, b = season.split('-'); name = f'{a}-20{b}.csv'
    f = os.path.join(DATA, 'xg', name)
    if refresh or not os.path.exists(f):
        os.makedirs(os.path.dirname(f), exist_ok=True)
        try:  # se descarga a un archivo aparte: si falla, sigue valiendo la copia anterior
            urllib.request.urlretrieve(XG_CSV.format(file=name), f + '.tmp')
            os.replace(f + '.tmp', f)
        except Exception:
            if not os.path.exists(f):
                raise
            print(f'Aviso: no pude actualizar el xG de {season}; uso la copia guardada')
    return f


def history_xg(seasons: list[str], refresh: bool = False) -> list[dict]:
    """Historia con xG: openfootball para 2019-20 y CSV con xG para el resto."""
    out = []
    for s in seasons:
        if s < '2020-21':
            out += history([s])
            continue
        try:
            out += load_fd_csv(_xg_file(s, refresh), s)
        except Exception as e:  # sin CSV con xG para esa temporada: resultados de openfootball
            print(f'Aviso: sin xG para {s} ({e}); uso solo goles')
            out += history([s])
    return out


def _fd_file(season: str, refresh: bool) -> str:
    a, b = season.split('-'); code = a[2:] + b
    f = os.path.join(DATA, 'xg', f'fd-{a}-20{b}.csv')
    if refresh or not os.path.exists(f):
        os.makedirs(os.path.dirname(f), exist_ok=True)
        try:
            req = urllib.request.Request(FD_CSV.format(code=code), headers={'User-Agent': 'simuliga (+https://simuliga.es)'})
            with urllib.request.urlopen(req, timeout=30) as r, open(f + '.tmp', 'wb') as out:
                out.write(r.read())
            os.replace(f + '.tmp', f)
        except Exception:
            if not os.path.exists(f):
                raise
            print(f'Aviso: no pude actualizar el CSV de football-data.co.uk de {season}; uso la copia guardada')
    return f


def current_xg(season: str, refresh: bool = True) -> dict:
    """xG de la temporada en curso: {(local, visitante): (xg_local, xg_visitante)}.
    Primero los de Understat (los mismos que la historia); donde falten, los de football-data.co.uk reescalados."""
    us, fd = {}, {}
    try:
        us = {(m['home'], m['away']): (m['hxg'], m['axg']) for m in load_fd_csv(_xg_file(season, refresh), season) if m['hxg'] is not None}
    except Exception as e:
        print('Aviso: sin xG de Understat de la temporada actual:', e)
    try:
        fd = {(m['home'], m['away']): (m['hxg'], m['axg'])
              for m in load_fd_csv(_fd_file(season, refresh), season, ('HxG', 'AxG'), FD_XG_SCALE) if m['hxg'] is not None}
    except Exception as e:
        print('Aviso: sin xG de football-data.co.uk de la temporada actual:', e)
    print(f'xG de la temporada actual: {len(us)} partidos de Understat, {len(set(fd) - set(us))} más de football-data.co.uk')
    return {**fd, **us}
