"""Vigilante del directo: sustituye a los horarios de GitHub, que en repositorios nuevos llegan
con horas de retraso o no llegan.

Corre dentro de GitHub Actions hasta ~5,5 horas y, al acabar, el flujo se relanza a sí mismo.
- Fuera de los partidos duerme, y se despierta cada hora para mirar el calendario.
- Desde 10 minutos antes de cada partido hasta que acaba, mira la API cada 3 minutos.
- Si cambia algo (empieza un partido, hay gol, acaba), lanza «Simuliga en directo», que
  recalcula si hace falta y publica la web. Durante el partido, como mucho cada 5 minutos.
- Una vez al día (05:30 UTC) lanza el repaso completo.
Coste: 1 llamada a la API por consulta (el plan gratuito admite 10 por minuto).

Uso: python pipeline/vigilante.py [--max-minutes 330] [--once]
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sources  # noqa: E402
from live import summarize  # noqa: E402
from build import SITE  # noqa: E402

LIVE_STATES = ('IN_PLAY', 'PAUSED')
DONE_STATES = ('FINISHED', 'AWARDED')
POLL_LIVE = 180        # segundos entre consultas durante los partidos
MIN_GAP_LIVE = 300     # como mucho, una publicación cada 5 minutos solo por el minuto de juego
BEFORE, AFTER = 10, 150  # ventana de partido: de 10 min antes a 150 min después del inicio
DAILY = dt.time(5, 30)   # repaso diario (UTC)


def kickoff(m):
    return dt.datetime.fromisoformat(m['utc'].replace('Z', '+00:00')) if m.get('utc') else None


def in_window(matches, now):
    for m in matches:
        k = kickoff(m)
        if m['status'] in LIVE_STATES or (k and k - dt.timedelta(minutes=BEFORE) <= now <= k + dt.timedelta(minutes=AFTER)
                                          and m['status'] not in DONE_STATES + ('POSTPONED', 'CANCELLED', 'SUSPENDED')):
            return True
    return False


def next_window(matches, now):
    ks = [kickoff(m) - dt.timedelta(minutes=BEFORE) for m in matches
          if m['status'] in ('SCHEDULED', 'TIMED') and kickoff(m) and kickoff(m) - dt.timedelta(minutes=BEFORE) > now]
    return min(ks) if ks else None


def signature(matches):
    """Lo que, si cambia, merece publicar: estado y marcador (el minuto va aparte)."""
    return sorted((m['h'], m['a'], m['status'], tuple(m['score'] or ())) for m in matches)


def decide(matches, now, prev_sig, last_dispatch, done_pairs, started, daily_done):
    """daily_done: fecha del último repaso diario lanzado (o None)."""
    """Devuelve (lanzar_directo, motivo, segundos_hasta_la_próxima_consulta)."""
    sig = signature(matches)
    live = any(m['status'] in LIVE_STATES for m in matches)
    pending = [m for m in matches if m['status'] in DONE_STATES and (m['h'], m['a']) not in done_pairs]
    reason = None
    if prev_sig is None and pending:
        reason = 'resultados sin simular: ' + ', '.join(f"{m['h']}-{m['a']}" for m in pending)
    elif prev_sig is not None and sig != prev_sig:
        reason = 'cambio de estado o marcador'
    elif live and (last_dispatch is None or (now - last_dispatch).total_seconds() >= MIN_GAP_LIVE):
        reason = 'partido en juego (minuto)'
    elif daily_done != now.date():
        t = dt.datetime.combine(now.date(), DAILY, tzinfo=dt.timezone.utc)
        if started < t <= now:
            reason = 'repaso diario'
    if in_window(matches, now):
        wait = POLL_LIVE
    else:
        nw = next_window(matches, now)
        wait = 3600 if nw is None else max(60, min(3600, (nw - now).total_seconds()))
        t = dt.datetime.combine(now.date(), DAILY, tzinfo=dt.timezone.utc)
        if daily_done != now.date() and started < t and now < t:
            wait = max(60, min(wait, (t - now).total_seconds() + 30))
    return reason, sig, wait


def fetch(token, now):
    d0, d1 = (now - dt.timedelta(days=1)).date(), (now + dt.timedelta(days=7)).date()
    return summarize(sources._get(f'/competitions/PD/matches?dateFrom={d0}&dateTo={d1}', token))


def dispatch(reason):
    repo = os.environ.get('GITHUB_REPOSITORY')
    print(f'{dt.datetime.now(dt.timezone.utc):%H:%M} · lanzo «Simuliga en directo»: {reason}', flush=True)
    if repo:
        subprocess.run(['gh', 'workflow', 'run', 'directo.yml', '--repo', repo], check=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-minutes', type=float, default=330)
    ap.add_argument('--once', action='store_true')
    a = ap.parse_args()
    token = os.environ.get('FOOTBALL_DATA_TOKEN') or sys.exit('Falta FOOTBALL_DATA_TOKEN')
    data = json.load(open(os.path.join(SITE, 'data.json')))
    done = {(p['h'], p['a']) for p in data['played']}
    start = dt.datetime.now(dt.timezone.utc)
    end = start + dt.timedelta(minutes=a.max_minutes)
    prev, last, daily_done = None, None, None
    while True:
        now = dt.datetime.now(dt.timezone.utc)
        try:
            matches = fetch(token, now)
        except Exception as e:  # la API falla a veces: se reintenta en unos minutos
            print(f'{now:%H:%M} · la API no responde ({e}); reintento en 3 minutos', flush=True)
            matches, wait = None, 180
        if matches is not None:
            near = [m for m in matches if kickoff(m) and abs((kickoff(m) - now).total_seconds()) < 2 * 86400]
            reason, sig, wait = decide(near, now, prev, last, done, start, daily_done)
            if reason:
                dispatch(reason)
                last = now
                if now.time() >= DAILY:  # cualquier lanzamiento vuelve a simular: cuenta como repaso del día
                    daily_done = now.date()
                done |= {(m['h'], m['a']) for m in near if m['status'] in DONE_STATES}
            prev = sig
            nw = next_window(matches, now)
            estado = 'partido en curso o a punto' if in_window(near, now) else 'sin partidos ahora'
            print(f"{now:%H:%M} · {estado}" + (f" · próxima ventana: {nw:%d/%m %H:%M} UTC" if nw else ''), flush=True)
        if a.once:
            return
        left = (end - dt.datetime.now(dt.timezone.utc)).total_seconds()
        if left <= 0:
            print('Fin del turno: el flujo relanza el vigilante.', flush=True)
            return
        time.sleep(max(1, min(wait, left)))


if __name__ == '__main__':
    main()
