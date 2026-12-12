"""Directo: consulta el estado de los partidos de LaLiga de hoy y escribe site/live.json.

Pensado para ejecutarse cada pocos minutos (GitHub Actions). Es barato: 1 llamada a la API.
Escribe en $GITHUB_OUTPUT:
  changed=true      si live.json ha cambiado (hay que volver a publicar la web)
  new_results=true  si ha terminado algún partido que aún no está en data.json (hay que simular)
Uso: python pipeline/live.py            (necesita FOOTBALL_DATA_TOKEN)
     python pipeline/live.py --sample archivo.json   (prueba con una respuesta guardada de la API)
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sources
from build import tid, SITE

LIVE = os.path.join(SITE, 'live.json')


def summarize(api: dict) -> list[dict]:
    out = []
    for m in api.get('matches', []):
        ft = (m.get('score') or {}).get('fullTime') or {}
        sc = [ft.get('home'), ft.get('away')]
        row = dict(h=tid(sources.canon(m['homeTeam']['name'])), a=tid(sources.canon(m['awayTeam']['name'])),
                   status=m['status'], utc=m.get('utcDate'), score=sc if None not in sc else None)
        if m.get('minute') is not None:
            row['minute'] = m['minute']
        out.append(row)
    return out


RANK = {'SCHEDULED': 0, 'TIMED': 0, 'IN_PLAY': 1, 'PAUSED': 1, 'FINISHED': 2, 'AWARDED': 2}


def sticky(new: list[dict], old: list[dict], now: dt.datetime | None = None) -> list[dict]:
    """El plan gratuito de la API a veces devuelve un partido ya empezado como TIMED (sin marcador) y a la
    llamada siguiente otra vez IN_PLAY. Para que la web no salte de «en juego» a «pendiente» y vuelta,
    un partido ya empezado nunca retrocede de estado, y si la API no trae marcador se conserva el último."""
    now = now or dt.datetime.now(dt.timezone.utc)
    prev = {(m['h'], m['a']): m for m in old}
    out = []
    for m in new:
        o = prev.get((m['h'], m['a']))
        started = m.get('utc') and dt.datetime.fromisoformat(m['utc'].replace('Z', '+00:00')) <= now
        if o and started and RANK.get(o['status'], 0) > RANK.get(m['status'], 0):
            m = dict(o)  # la API ha «retrocedido»: nos quedamos con lo último que sabíamos
        elif o and started and m.get('score') is None and o.get('score') is not None and RANK.get(m['status'], 0) >= 1:
            m = dict(m, score=o['score'])
        out.append(m)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sample')
    args = ap.parse_args()
    today = dt.datetime.now(dt.timezone.utc).date()
    if args.sample:
        api = json.load(open(args.sample))
    else:
        token = os.environ.get('FOOTBALL_DATA_TOKEN') or sys.exit('Falta FOOTBALL_DATA_TOKEN')
        # de ayer a mañana, para no perder partidos que acaban pasada la medianoche UTC
        api = sources._get(f'/competitions/PD/matches?dateFrom={today - dt.timedelta(days=1)}&dateTo={today + dt.timedelta(days=1)}', token)
    matches = summarize(api)
    data = json.load(open(os.path.join(SITE, 'data.json')))
    done = {(p['h'], p['a']) for p in data['played']}
    new_results = [m for m in matches if m['status'] in ('FINISHED', 'AWARDED') and (m['h'], m['a']) not in done]
    old = json.load(open(LIVE)) if os.path.exists(LIVE) else {}
    matches = sticky(matches, old.get('matches') or [])
    payload = dict(matches=matches)
    changed = old.get('matches') != matches
    if changed:
        payload['updated'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
        json.dump(payload, open(LIVE, 'w'), ensure_ascii=False)
    gh = os.environ.get('GITHUB_OUTPUT')
    if gh:
        with open(gh, 'a') as f:
            f.write(f"changed={'true' if changed else 'false'}\nnew_results={'true' if new_results else 'false'}\n")
    live_now = [f"{m['h']}-{m['a']} {m['score']}" for m in matches if m['status'] in ('IN_PLAY', 'PAUSED')]
    print(f"{len(matches)} partidos entre ayer y mañana · en juego: {live_now or 'ninguno'} · "
          f"terminados sin simular: {[m['h'] + '-' + m['a'] for m in new_results] or 'ninguno'} · live.json {'actualizado' if changed else 'sin cambios'}")


if __name__ == '__main__':
    main()
