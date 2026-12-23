"""Regenera site/data.json: resultados + xG -> modelo -> 100.000 temporadas -> lo que está en juego.

Uso:
  python pipeline/build.py --source api            # producción (necesita FOOTBALL_DATA_TOKEN)
  python pipeline/build.py --source local --force  # prueba con los datos incluidos
Opciones: --force (aunque no haya resultados nuevos), --as-of AAAA-MM-DD,
          --rebuild-evolution (recalcula la gráfica semanal desde el inicio de temporada),
          --changes-since AAAA-MM-DD (compara con el estado de esa fecha en vez de con el data.json anterior)
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, sys
from zoneinfo import ZoneInfo
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import DixonColes, simulate_season, score_matrix, likely_score, ABBR, NAME
import sources

SITE = os.path.join(sources.ROOT, 'site')
def season_now(today=None):
    """La temporada empieza en julio: en diciembre de 2026 -> (2026, '2026-27')."""
    t = today or dt.date.today(); y = t.year if t.month >= 7 else t.year - 1
    return y, f'{y}-{(y + 1) % 100:02d}'


SEASON_YEAR, SEASON = season_now()                 # 2026 = temporada 2026-27 en football-data.org
PAST = [f'{y}-{(y + 1) % 100:02d}' for y in range(SEASON_YEAR - 7, SEASON_YEAR)]
HALF_LIFE, RIDGE, XG_WEIGHT, N_SIMS, N_SCEN = 365, 3.0, 0.5, 100_000, 20_000
DIAS = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom']
MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
METRICS = ('title', 'top4', 'releg')


def tid(c):
    return ABBR.get(c) or ''.join(ch for ch in c.upper() if ch.isalpha())[:3]


def tname(c):
    return NAME.get(ABBR.get(c, ''), c)


def when(utc):
    t = dt.datetime.fromisoformat(utc.replace('Z', '+00:00')).astimezone(ZoneInfo('Europe/Madrid'))
    return f"{DIAS[t.weekday()]} {t.day} {MESES[t.month - 1]} · {t:%H:%M}"


def summarize(ids, r):
    d = r['pos_dist']
    return {t: dict(title=float(d[i, 0]), top4=float(d[i, :4].sum()), releg=float(d[i, 17:].sum())) for i, t in enumerate(ids)}


def keep_known_results(played, pending, prev_played, now_utc, hours=3):
    """football-data.org a veces vuelve a dar como no terminado (o sin marcador) un partido que ya habíamos
    simulado, aunque su clasificación oficial ya lo cuenta, y entonces no se publica nada. Si un partido así
    empezó hace más de `hours` horas y no está aplazado, se conserva el resultado que ya teníamos. La
    comparación con la clasificación oficial sigue decidiendo si se publica. Devuelve (jugados, pendientes, conservados)."""
    known = {(p['h'], p['a']): (p['hg'], p['ag']) for p in prev_played or []}
    have = {(tid(m['home']), tid(m['away'])) for m in played}
    keep, rest = [], []
    for m in pending:
        k = (tid(m['home']), tid(m['away']))
        old = bool(m.get('utc')) and dt.datetime.fromisoformat(m['utc'].replace('Z', '+00:00')) < now_utc - dt.timedelta(hours=hours)
        if k in known and k not in have and old and m.get('status') not in ('POSTPONED', 'SUSPENDED', 'CANCELLED'):
            keep.append({**m, 'status': 'FINISHED', 'hg': known[k][0], 'ag': known[k][1]})
        else:
            rest.append(m)
    return played + keep, rest, keep


def cambios_dia(played, now, prev, top=10):
    """«Lo que se movió» de la web: todos los partidos del último día con resultados y cuánto se han movido las
    cifras desde antes del primero de ellos, no solo con la última actualización (eso sigue en `changes.deltas`,
    que usan cronica.py y avisos.py para contar cada partido). Referencia: el estado con los partidos de los días
    anteriores, que se busca en este orden: la guardada en el data.json anterior para ese mismo día, el propio
    data.json anterior (primera actualización del día) o el punto de la evolución con esos partidos.
    Sin ninguna, devuelve None y la web enseña los cambios de la última actualización, como antes."""
    if not played:
        return None
    day = max(m['date'] for m in played)
    n0 = sum(m['date'] < day for m in played)
    prev = prev or {}
    old = (prev.get('changes') or {}).get('dia') or {}
    if old.get('fecha') == day and old.get('n0') == n0 and old.get('base'):
        base = old['base']
    elif prev.get('teams') and len(prev.get('played') or []) == n0:
        base = {t['id']: {m: t[m] for m in METRICS} for t in prev['teams']}
    else:
        e = next((e for e in reversed(prev.get('evolution') or []) if e.get('played') == n0 and all(m in e for m in METRICS)), None)
        if e is None:
            return None
        base = {t: {m: e[m][t] for m in METRICS} for t in e['title'] if all(t in e[m] for m in METRICS)}
    deltas = [dict(team=t, metric=m, before=round(base[t][m], 4), after=round(now[t][m], 4), d=round(now[t][m] - base[t][m], 4))
              for t in now if t in base for m in METRICS if abs(now[t][m] - base[t][m]) >= 0.005]
    deltas.sort(key=lambda x: -abs(x['d']))
    hoy = sorted((m for m in played if m['date'] == day), key=lambda m: (m.get('utc') or '', m['date']))
    return dict(fecha=day, n0=n0, results=[dict(h=tid(m['home']), a=tid(m['away']), hg=m['hg'], ag=m['ag'], date=m['date']) for m in hoy],
                deltas=deltas[:top], base={t: {m: round(v[m], 4) for m in METRICS} for t, v in base.items()})


def umbrales(cuts, minimo=200):
    """¿Cuántos puntos hacen falta? Para cada total de puntos finales con suficientes casos, en qué parte de
    las temporadas simuladas se salva el equipo que los saca (no acaba en los tres últimos) y en cuál entra en
    Champions (cuatro primeros). Solo la zona en la que se decide algo (entre el 1 % y el 99 %)."""
    out = {}
    for k in ('safe', 'top4'):
        rows = [[p, round(float(cuts[k][p] / cuts['n'][p]), 4)] for p in range(len(cuts['n'])) if cuts['n'][p] >= minimo]
        out['salvarse' if k == 'safe' else 'champions'] = [r for r in rows if 0.01 <= r[1] <= 0.99]
    return out


def run_state(hist, played, pending, as_of, n_sims, seed):
    """Ajusta el modelo con lo sabido hasta `as_of` y simula. Devuelve todo lo necesario."""
    season_start = min(m['date'] for m in played) if played else as_of
    cur = [dict(season=SEASON, **{k: m.get(k) for k in ('date', 'home', 'away', 'hg', 'ag', 'hxg', 'axg')}) for m in played]
    model = DixonColes(HALF_LIFE, RIDGE, xg_weight=XG_WEIGHT).fit(hist + cur, as_of, season_start)
    teams_c = sorted({m['home'] for m in played + pending} | {m['away'] for m in played + pending})
    ids = [tid(c) for c in teams_c]
    P = [(tid(m['home']), tid(m['away']), m['hg'], m['ag']) for m in played]
    R = [(tid(m['home']), tid(m['away'])) for m in pending]
    rates = {(tid(m['home']), tid(m['away'])): model.rate(m['home'], m['away']) for m in pending}
    mats = [score_matrix(*rates[r], model.rho) for r in R]
    res = simulate_season(ids, P, R, mats, n_sims=n_sims, seed=seed)
    return dict(model=model, teams_c=teams_c, ids=ids, P=P, R=R, rates=rates, mats=mats, res=res, fit_n=len(hist) + len(cur))


def stakes(state, fixtures_next):
    """Para cada partido de la próxima jornada: probabilidades si gana el local, empate o gana el visitante.
    Mismas semillas en los tres escenarios (números aleatorios comunes) para que las diferencias sean reales."""
    ids, P, R, mats = state['ids'], state['P'], state['R'], state['mats']
    base = summarize(ids, simulate_season(ids, P, R, mats, n_sims=N_SCEN, seed=99))
    out = []
    for f in fixtures_next:
        k = R.index((f['h'], f['a'])); M = mats[k]; g = np.arange(M.shape[0])
        scen = {}
        for o, mask in (('H', g[:, None] > g[None, :]), ('D', g[:, None] == g[None, :]), ('A', g[:, None] < g[None, :])):
            M2 = np.where(mask, M, 0); M2 = M2 / M2.sum()
            m2 = list(mats); m2[k] = M2
            scen[o] = summarize(ids, simulate_season(ids, P, R, m2, n_sims=N_SCEN, seed=99))
        lines = []
        for t in ids:
            for met in METRICS:
                v = [scen[o][t][met] for o in 'HDA']; sw = max(v) - min(v)
                if sw >= 0.005:
                    lines.append(dict(team=t, metric=met, v=[round(x, 4) for x in v], base=round(base[t][met], 4), swing=round(sw, 4)))
        lines.sort(key=lambda x: (-(x['team'] in (f['h'], f['a'])), -x['swing']))
        top = sorted(lines, key=lambda x: -x['swing'])[:3]
        out.append(dict(h=f['h'], a=f['a'], key=top, all=lines[:12]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', choices=['api', 'local'], default='api')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--as-of', default=dt.date.today().isoformat())
    ap.add_argument('--rebuild-evolution', action='store_true')
    ap.add_argument('--changes-since', default=None)
    args = ap.parse_args()

    if args.source == 'api':
        token = os.environ.get('FOOTBALL_DATA_TOKEN') or sys.exit('Falta FOOTBALL_DATA_TOKEN')
        played, pending, official = sources.current_season_api(SEASON_YEAR, token)
    else:
        played, pending, official = sources.current_season_local()
    out_path = os.path.join(SITE, 'data.json')
    prev = json.load(open(out_path)) if os.path.exists(out_path) else None
    kept = []
    if args.source == 'api':
        played, pending, kept = keep_known_results(played, pending, (prev or {}).get('played'), dt.datetime.now(dt.timezone.utc))
    for m in kept:
        print(f"La API da {m['home']} – {m['away']} como no terminado; conservo el {m['hg']}-{m['ag']} que ya teníamos")
    try:
        sources.check_against_official(played, official)
    except sources.Mismatch as e:  # p. ej. la clasificación oficial aún no recoge el último partido
        print('No publico todavía:', e); return

    xg = sources.current_xg(SEASON, refresh=args.source == 'api')
    for m in played:
        m['hxg'], m['axg'] = xg.get((m['home'], m['away']), (None, None))

    h = hashlib.sha1(json.dumps(sorted((m['home'], m['away'], m['hg'], m['ag'], m['hxg'] is not None) for m in played)).encode()).hexdigest()[:12]
    if not args.force and prev and prev.get('played_hash') == h and 'umbrales' in prev:
        print('Sin resultados nuevos; no hago nada.'); return  # (si falta algún dato nuevo de data.json, se recalcula)

    hist = sources.history_xg(PAST)
    st = run_state(hist, played, pending, args.as_of, N_SIMS, 2026)
    model, ids, teams_c, res, P, R, rates = st['model'], st['ids'], st['teams_c'], st['res'], st['P'], st['R'], st['rates']

    # --- tabla actual + probabilidades + fuerza (goles esperados por partido ante el calendario medio)
    tab = {t: dict(pj=0, g=0, e=0, p=0, gf=0, gc=0) for t in ids}
    for hh, aa, hg, ag in P:
        for t, f, c in ((hh, hg, ag), (aa, ag, hg)):
            s = tab[t]; s['pj'] += 1; s['gf'] += f; s['gc'] += c; s['g' if f > c else 'e' if f == c else 'p'] += 1
    teams = []
    for i, (c, t) in enumerate(zip(teams_c, ids)):
        d = res['pos_dist'][i]; cdf = np.cumsum(res['pts_hist'][i]); s = tab[t]
        opp = [o for o in teams_c if o != c]
        xgf = np.mean([(model.rate(c, o)[0] + model.rate(o, c)[1]) / 2 for o in opp])
        xga = np.mean([(model.rate(c, o)[1] + model.rate(o, c)[0]) / 2 for o in opp])
        teams.append(dict(id=t, name=tname(c), **s, pts=3 * s['g'] + s['e'], xgf=round(float(xgf), 2), xga=round(float(xga), 2),
                          xpts=round(float(res['exp_pts'][i]), 1), p10=int(np.searchsorted(cdf, .1)), p90=int(np.searchsorted(cdf, .9)),
                          title=float(d[0]), top4=float(d[:4].sum()), top5=float(d[:5].sum()), top6=float(d[:6].sum()),
                          releg=float(d[17:].sum()), pos=[round(float(v), 5) for v in d]))
    teams.sort(key=lambda x: (-x['pts'], -(x['gf'] - x['gc']), -x['gf']))

    # --- partidos pendientes; la próxima jornada = los que empiezan en los 5 días siguientes al primero
    future = [m for m in pending if m.get('utc') and m['date'] >= args.as_of and m['status'] not in ('POSTPONED', 'SUSPENDED')]
    first = min((m['utc'] for m in future), default=None)
    horizon = (dt.datetime.fromisoformat(first.replace('Z', '+00:00')) + dt.timedelta(days=5)) if first else None
    fixtures = []
    for m in pending:
        hh, aa = tid(m['home']), tid(m['away']); lam, nu = rates[(hh, aa)]
        M = score_matrix(lam, nu, model.rho); k = likely_score(M)
        late = (m.get('date') or '9999') < args.as_of or m['status'] in ('POSTPONED', 'SUSPENDED')
        f = dict(h=hh, a=aa, lam=round(lam, 4), nu=round(nu, 4), date=m.get('date'), utc=m.get('utc'), round=m.get('matchday'),
                 status='aplazado' if late else 'pendiente', likely=f'{k[0]}-{k[1]}',
                 p=[round(float(np.tril(M, -1).sum()), 4), round(float(np.trace(M)), 4), round(float(np.triu(M, 1).sum()), 4)])
        if horizon and m.get('utc') and not late and dt.datetime.fromisoformat(m['utc'].replace('Z', '+00:00')) < horizon:
            f['when'] = when(m['utc'])
        fixtures.append(f)
    fixtures.sort(key=lambda f: (f['utc'] or f['date'] or '9999', f['h']))
    stk = stakes(st, [f for f in fixtures if 'when' in f])

    # --- lo que ha cambiado desde la versión anterior (o desde una fecha)
    now = {t['id']: {m: t[m] for m in METRICS} for t in teams}
    if args.changes_since:
        p0 = [m for m in played if m['date'] < args.changes_since]
        pend0 = pending + [dict(m, status='TIMED') for m in played if m['date'] >= args.changes_since]
        before = summarize(ids, run_state(hist, p0, pend0, args.changes_since, 20000, 2026)['res'])
        new_matches = [m for m in played if m['date'] >= args.changes_since]
        since = args.changes_since
    elif prev:
        before = {t['id']: {m: t[m] for m in METRICS} for t in prev['teams']}
        old = {(x['h'], x['a']) for x in prev['played']}
        new_matches = [m for m in played if (tid(m['home']), tid(m['away'])) not in old]
        since = prev['updated']
    else:
        before, new_matches, since = None, [], None
    changes = None
    if before:
        deltas = [dict(team=t, metric=m, before=round(before[t][m], 4), after=round(now[t][m], 4), d=round(now[t][m] - before[t][m], 4))
                  for t in now if t in before for m in METRICS if abs(now[t][m] - before[t][m]) >= 0.005]
        deltas.sort(key=lambda x: -abs(x['d']))
        changes = dict(since=since, results=[dict(h=tid(m['home']), a=tid(m['away']), hg=m['hg'], ag=m['ag'], date=m['date'])
                                             for m in sorted(new_matches, key=lambda m: m['date'])], deltas=deltas[:10],
                       # todos los equipos, para contar cada partido en redes (cronica.py)
                       before={t: {m: round(before[t][m], 4) for m in METRICS} for t in now if t in before},
                       nuevos=bool(new_matches))  # ¿resultados incorporados en esta actualización? (cronica.py solo cuenta esos)
    if prev and not new_matches and not args.changes_since and (prev.get('changes') or {}).get('results'):
        # sin resultados nuevos (repaso diario o regeneración a mano): se mantienen los últimos cambios,
        # con el «después» al día, para que la web no se quede sin «Lo que cambió»
        changes = prev['changes']
        changes['nuevos'] = False  # son los de antes: no se vuelven a contar en redes
        for d in changes.get('deltas', []):
            if d['team'] in now:
                d['after'] = round(now[d['team']][d['metric']], 4); d['d'] = round(d['after'] - d['before'], 4)
    if changes is not None and not args.changes_since:
        # en la web, todo el día: los partidos ya jugados de ese día y lo que se ha movido con todos ellos
        dia = cambios_dia(played, now, prev)
        if dia:
            changes['dia'] = dia
        else:
            changes.pop('dia', None)

    # --- evolución: un punto por actualización (o recalculada semana a semana)
    evo_path = os.path.join(SITE, 'evolution.json')
    point = lambda date, n, s: dict(date=date, played=n, **{m: {t: round(v[m], 4) for t, v in s.items()} for m in METRICS})
    if args.rebuild_evolution:
        start = dt.date.fromisoformat(min(m['date'] for m in played)) - dt.timedelta(days=1)
        evo, cut, last_n = [], start, -1
        while cut.isoformat() < args.as_of:
            c = cut.isoformat(); p0 = [m for m in played if m['date'] < c]
            if len(p0) != last_n:
                pend0 = pending + [dict(m, status='TIMED') for m in played if m['date'] >= c]
                evo.append(point(c, len(p0), summarize(ids, run_state(hist, p0, pend0, c, 20000, 7)['res'])))
                last_n = len(p0)
            cut = (cut + dt.timedelta(days=4)) if cut == start else (cut + dt.timedelta(days=7))
    else:
        evo = json.load(open(evo_path)) if os.path.exists(evo_path) else []
        evo = [e for e in evo if e['date'] < args.as_of and e['played'] < len(P)]
    evo.append(point(args.as_of, len(P), now))
    json.dump(evo, open(evo_path, 'w'))

    short = {'BAR': 'Barça', 'RMA': 'Madrid'}
    notes = [dict(date=m['date'], text=f"Clásico: {short[tid(m['home'])]} {m['hg']}-{m['ag']} {short[tid(m['away'])]}", short=f"Clásico {m['hg']}-{m['ag']}")
             for m in played if {tid(m['home']), tid(m['away'])} == {'BAR', 'RMA'}]
    top = [t['id'] for t in teams[:4]]
    cand = [f for f in fixtures if f['h'] in top and f['a'] in top and 'when' not in f]
    cand.sort(key=lambda f: ({f['h'], f['a']} != set(top[:2]), f['date'] or '9999'))

    # registro público de pronósticos: guarda la previa de la próxima jornada y apunta resultados
    import ledger
    now_utc = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M')
    rows = ledger.load()
    idx = {(r['h'], r['a']): r for r in rows}
    for f in [f for f in fixtures if 'when' in f]:
        r = idx.get((f['h'], f['a']))
        started = bool(f.get('utc')) and f['utc'][:16] <= now_utc
        if r is None:
            rows.append(dict(h=f['h'], a=f['a'], date=f.get('date'), utc=f.get('utc'), p=f['p'], src='previa'))
        elif not started and r.get('result') is None:
            r.update(p=f['p'], date=f.get('date'), utc=f.get('utc'), src='previa')
    idx = {(r['h'], r['a']): r for r in rows}
    for m in played:
        r = idx.get((tid(m['home']), tid(m['away'])))
        if r is not None and r.get('result') is None:
            r['result'] = [m['hg'], m['ag']]
    ledger.save(rows)

    bt_path = os.path.join(SITE, 'backtest.json')
    data = dict(season=SEASON, updated=args.as_of, generated=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), played_hash=h,
                n_sims=N_SIMS, n_scen=N_SCEN, matches_played=len(P), matches_left=len(R),
                model=dict(type='Dixon-Coles + xG', half_life_days=HALF_LIFE, ridge=RIDGE, xg_weight=XG_WEIGHT,
                           mu=round(model.mu, 4), home=round(model.home, 4), rho=round(model.rho, 4),
                           promoted=[tid(c) for c in getattr(model, 'promoted', [])], fit_matches=st['fit_n'],
                           xg_current=sum(1 for m in played if m.get('hxg') is not None)),
                teams=teams, fixtures=fixtures, stakes=stk, changes=changes, umbrales=umbrales(res['cuts']),
                played=[dict(h=a, a=b, hg=c, ag=d) for a, b, c, d in P],
                backtest=json.load(open(bt_path)) if os.path.exists(bt_path) else None,
                ledger=ledger.summary(rows, {t['id']: t['name'] for t in teams}),
                evolution=evo, annotations=notes, marquee=[f"{f['h']}-{f['a']}" for f in cand[:3]],
                names={t['id']: t['name'] for t in teams})
    # directo al minuto (opcional): dirección del servicio y equivalencia de ids de football-data con los nuestros
    fd = {str(i): tid(m[side]) for m in played + pending if m.get('fd') for i, side in zip(m['fd'], ('home', 'away')) if i}
    if fd:
        data['fd_teams'] = fd
    if os.environ.get('LIVE_URL'):
        data['live_url'] = os.environ['LIVE_URL']
    json.dump(data, open(out_path, 'w'), ensure_ascii=False, separators=(',', ':'))
    try:  # imágenes y textos para redes; si fallan, la web se publica igual
        import share
        share.generate(data, SITE)
    except Exception as e:
        print('Aviso: no se generaron las imágenes para redes:', e)
    try:  # «Tu temporada» (LaLiga desde cero): solo se vuelve a escribir si cambia de temporada o de calendario
        import temporada
        cal = [(m.get('matchday'), m['home'], m['away']) for m in played + pending]
        temporada.generate(cal, hist, SEASON, min(m['date'] for m in played + pending if m.get('date')), SITE,
                           half_life=HALF_LIFE, ridge=RIDGE, xg_weight=XG_WEIGHT)
    except Exception as e:
        print('Aviso: no se generaron los datos de «Tu temporada»:', e)
    try:  # páginas estáticas por partido para buscadores (pronóstico antes; resultado y pronóstico después)
        import partidos
        partidos.generate(data, SITE, os.environ.get('SITE_URL', ''), rows)
    except Exception as e:
        print('Aviso: no se generaron las páginas de partidos:', e)
    try:  # páginas estáticas por equipo para buscadores
        import pages
        pages.generate(data, SITE, os.environ.get('SITE_URL', ''))
        pages.privacidad(SITE, os.environ.get('SITE_URL', ''))
    except Exception as e:
        print('Aviso: no se generaron las páginas por equipo:', e)
    try:  # páginas de «¿Quién gana la Liga?», «¿Quién va a la Champions?» y «¿Quién baja a Segunda?»
        import temas
        temas.generate(data, SITE, os.environ.get('SITE_URL', ''))
    except Exception as e:
        print('Aviso: no se generaron las páginas de preguntas:', e)
    lead = max(teams, key=lambda t: t['title'])
    print(f"OK {args.as_of}: {len(P)} jugados ({data['model']['xg_current']} con xG), {len(R)} pendientes. "
          f"Favorito: {lead['name']} {100 * lead['title']:.1f} %")


if __name__ == '__main__':
    main()
