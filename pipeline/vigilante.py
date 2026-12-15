"""Vigilante del directo: sustituye a los horarios de GitHub, que en repositorios nuevos llegan
con horas de retraso o no llegan.

Corre dentro de GitHub Actions hasta ~5,5 horas y, al acabar, el flujo se relanza a sí mismo.
- Fuera de los partidos duerme, y se despierta cada hora para mirar el calendario.
- Desde 10 minutos antes de cada partido hasta que acaba, mira la API cada 3 minutos.
- Si cambia algo (empieza un partido, hay gol, acaba), lanza «Simuliga en directo», que
  recalcula si hace falta y publica la web. Durante el partido, como mucho cada 5 minutos.
- Una vez al día (05:30 UTC) lanza el repaso completo.
- Martes 08:07 UTC (cómo queda la Liga; el lunes suele haber partido), martes 08:37 UTC (newsletter) y
  viernes 09:07 UTC (la jornada) lanza «Publicar en redes». A las 10:07 UTC: los días con partido (menos
  el viernes), el texto «Hoy en LaLiga»; el miércoles sin partido, una semana «¿Cuántos puntos hacen falta?»
  y la siguiente «El equipo de la semana», y el jueves sin partido, «El partido clave» (el que más se juega).
  Antes mira si ya se publicó (las semanales, en los últimos 3 días), para no repetir aunque se crucen dos turnos.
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
LATE = 6 * 60            # con el plan gratuito los datos llegan con retraso: si ya debería haber
                         # empezado y la API aún no lo dice, sigue mirando hasta 6 h después del inicio
DAILY = dt.time(5, 30)   # repaso diario (UTC)
# (día de la semana: 0 = lunes; hora UTC; publicaciones; cuándo). «cuándo»: None = siempre ese día;
# 'sin partido' = solo si ese día no hay partido. 'partido' = cualquier día con partido salvo el viernes.
POSTS = [(1, dt.time(8, 7), ['titulo', 'descenso'], None),   # martes: cómo queda la Liga (el lunes suele haber partido)
         (1, dt.time(8, 37), ['newsletter'], None),
         (2, dt.time(10, 7), ['miercoles'], 'sin partido'),   # miércoles: puntos para salvarse o equipo de la semana, alternos
         (3, dt.time(10, 7), ['clave'], 'sin partido'),       # jueves: el partido clave
         (4, dt.time(9, 7), ['jornada'], None),               # viernes: la jornada (sustituye a «Hoy en LaLiga»)
         ('partido', dt.time(10, 7), ['hoy'], None)]
POST_WINDOW = dt.timedelta(hours=3)  # si el vigilante llega tarde, aún publica dentro de este margen
SEMANAL_H = 72  # una publicación semanal no se repite si ya salió en los últimos 3 días


def kickoff(m):
    return dt.datetime.fromisoformat(m['utc'].replace('Z', '+00:00')) if m.get('utc') else None


def in_window(matches, now):
    for m in matches:
        k = kickoff(m)
        if m['status'] in LIVE_STATES or (k and k - dt.timedelta(minutes=BEFORE) <= now <= k + dt.timedelta(minutes=AFTER)
                                          and m['status'] not in DONE_STATES + ('POSTPONED', 'CANCELLED', 'SUSPENDED')):
            return True
        if k and m['status'] in ('TIMED', 'SCHEDULED') and k <= now <= k + dt.timedelta(minutes=LATE):
            return True  # debería estar en juego o acabado y la API aún no lo refleja
    return False


def next_window(matches, now):
    ks = [kickoff(m) - dt.timedelta(minutes=BEFORE) for m in matches
          if m['status'] in ('SCHEDULED', 'TIMED') and kickoff(m) and kickoff(m) - dt.timedelta(minutes=BEFORE) > now]
    return min(ks) if ks else None


def signature(matches):
    """Lo que, si cambia, merece publicar: estado y marcador de los partidos que ya han empezado,
    acabado o se han aplazado (el minuto va aparte). Los que aún no han empezado no cuentan, así que
    un partido que entra o sale del margen de fechas no lanza nada."""
    return sorted((m['h'], m['a'], m['status'], tuple(m['score'] or ())) for m in matches
                  if m['status'] not in ('TIMED', 'SCHEDULED'))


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


def matches_today(matches, now):
    """¿Hay algún partido hoy (día de Madrid) que no esté aplazado?"""
    from zoneinfo import ZoneInfo
    mad = ZoneInfo('Europe/Madrid')
    return any(kickoff(m) and kickoff(m).astimezone(mad).date() == now.astimezone(mad).date()
               and m['status'] not in ('POSTPONED', 'CANCELLED') for m in matches)


def due_posts(now, hay_partido=False):
    """Publicaciones que tocaría lanzar ahora (dentro del margen tras su hora), o [].
    hay_partido: True o False si se sabe si hoy hay partido; None si no se sabe (la API no responde):
    entonces no sale nada que dependa de ello."""
    out = []
    for wd, t, imgs, cuando in POSTS:
        at = dt.datetime.combine(now.date(), t, tzinfo=dt.timezone.utc)
        ok = (hay_partido is True and now.weekday() != 4) if wd == 'partido' else now.weekday() == wd
        if cuando == 'sin partido':
            ok = ok and hay_partido is False
        if ok and at <= now < at + POST_WINDOW:
            out += imgs
    return out


def next_post(now):
    cands = []
    for wd, t, *_ in POSTS:
        days = 0 if wd == 'partido' else (wd - now.weekday()) % 7
        at = dt.datetime.combine(now.date() + dt.timedelta(days=days), t, tzinfo=dt.timezone.utc)
        if at <= now:
            at += dt.timedelta(days=1 if wd == 'partido' else 7)
        cands.append(at)
    return min(cands)


def recently_posted(img, hours=None):
    """¿Se publicó ya esta imagen hace poco? Lo pregunta a GitHub (el nombre de cada ejecución lleva
    la imagen), así vale aunque se crucen dos turnos del vigilante. «Hoy en LaLiga» mira las últimas
    4 horas; las semanales, los últimos 3 días."""
    hours = hours or (4 if img == 'hoy' else SEMANAL_H)
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        return False
    r = subprocess.run(['gh', 'run', 'list', '--repo', repo, '--workflow', 'redes.yml', '--limit', '30', '--json', 'createdAt,displayTitle'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return True  # ante la duda, no publicar dos veces
    limit = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
    return any(dt.datetime.fromisoformat(x['createdAt'].replace('Z', '+00:00')) > limit and x.get('displayTitle', '').endswith(f': {img}')
               for x in json.loads(r.stdout or '[]'))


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
        hay = None if matches is None else matches_today(matches, now)
        imgs = [i for i in due_posts(now, hay) if not recently_posted(i)]
        if imgs:
            repo = os.environ.get('GITHUB_REPOSITORY')
            for img in imgs:
                print(f'{now:%H:%M} · lanzo «Publicar en redes»: {img}', flush=True)
                if repo:
                    subprocess.run(['gh', 'workflow', 'run', 'redes.yml', '--repo', repo, '-f', f'imagen={img}'], check=False)
                    time.sleep(20)
        np = next_post(now)
        wait = max(30, min(wait, (np - now).total_seconds() + 5))
        if a.once:
            return
        left = (end - dt.datetime.now(dt.timezone.utc)).total_seconds()
        if left <= 0:
            print('Fin del turno: el flujo relanza el vigilante.', flush=True)
            return
        time.sleep(max(1, min(wait, left)))


if __name__ == '__main__':
    main()
