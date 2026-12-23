"""Datos de «Tu temporada» (site/tu-temporada/): LaLiga desde la jornada 1, sin ningún resultado -> site/temporada.json

Las 38 jornadas con los goles que el modelo espera de cada equipo en cada partido, ajustado solo con lo que se sabía
antes del primer partido de la temporada. No cambia con los resultados reales: así una temporada a medias en el
navegador de alguien sigue siendo la misma al día siguiente. Lo llama build.py en cada actualización, pero solo
vuelve a escribir el archivo si cambia de temporada o de calendario.

Uso a mano (con el calendario de data/, sin clave):  python pipeline/temporada.py
"""
from __future__ import annotations
import json, os
from engine import DixonColes, ABBR, NAME


def _tid(c):
    return ABBR.get(c) or ''.join(ch for ch in c.upper() if ch.isalpha())[:3]


def jornadas(partidos):
    """[(jornada, local, visitante)] -> 38 listas de 10 partidos, o None si el calendario no está completo."""
    R = {}
    for r, h, a in partidos:
        R.setdefault(r, []).append((h, a))
    if sorted(R, key=lambda r: r or 0) != list(range(1, 39)):
        return None
    out = [sorted(R[r]) for r in range(1, 39)]
    ok = all(len(j) == 10 and len({t for m in j for t in m}) == 20 for j in out) and len({m for j in out for m in j}) == 380
    return out if ok else None


def datos(partidos, hist, temporada, inicio, half_life=365, ridge=3.0, xg_weight=0.5):
    """`hist`: partidos de temporadas anteriores; `inicio`: fecha del primer partido (el modelo solo ve lo anterior)."""
    J = jornadas(partidos)
    if J is None:
        return None
    equipos = sorted({t for m in J[0] for t in m})
    model = DixonColes(half_life, ridge, xg_weight=xg_weight).fit(hist, inicio, inicio, season_teams=equipos)

    def fila(h, a):
        lam, nu = model.rate(h, a)
        return [_tid(h), _tid(a), round(lam, 4), round(nu, 4)]
    return dict(season=temporada, start=inicio, rho=round(float(model.rho), 4), promoted=sorted(_tid(c) for c in model.promoted),
                teams=[dict(id=_tid(c), name=NAME.get(_tid(c), c)) for c in equipos], rounds=[[fila(*m) for m in j] for j in J])


def generate(partidos, hist, temporada, inicio, site_dir, **params):
    """Escribe temporada.json si falta, si es de otra temporada o si ha cambiado el calendario. Devuelve True si lo escribe."""
    path = os.path.join(site_dir, 'temporada.json')
    J = jornadas(partidos)
    if J is None:
        print('Tu temporada: calendario sin las 38 jornadas completas; dejo el archivo como estaba'); return False
    try:
        old = json.load(open(path, encoding='utf-8'))
        if old['season'] == temporada and [sorted((m[0], m[1]) for m in j) for j in old['rounds']] == [sorted((_tid(h), _tid(a)) for h, a in j) for j in J]:
            return False
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        pass
    d = datos(partidos, hist, temporada, inicio, **params)
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    return True


if __name__ == '__main__':
    import build, sources
    cal = json.load(open(os.path.join(sources.DATA, f'es1_{build.SEASON}.json'), encoding='utf-8'))['matches']
    ms = [(int(x['round'].split()[-1]), sources.canon(x['team1']), sources.canon(x['team2'])) for x in cal]
    print(generate(ms, sources.history_xg(build.PAST), build.SEASON, min(x['date'] for x in cal), build.SITE,
                   half_life=build.HALF_LIFE, ridge=build.RIDGE, xg_weight=build.XG_WEIGHT))
