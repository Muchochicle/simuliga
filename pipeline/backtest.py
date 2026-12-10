"""Prueba de fiabilidad honesta -> site/backtest.json  (ejecutar al empezar cada temporada).

Cada semana de 2023-24, 2024-25 y 2025-26 se reajusta el modelo SOLO con los partidos anteriores
y se predicen los de esa semana. Se compara con el mismo modelo sin xG, con las cuotas de cierre
de las casas de apuestas y con una referencia ingenua. También simula temporadas completas desde
varios momentos para ver cuánto daba al campeón.
Uso: python pipeline/backtest.py          |   python pipeline/backtest.py tune   (elige pesos)
"""
import collections, datetime as dt, itertools, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import DixonColes, simulate_season, days
import sources
from build import PAST, HALF_LIFE, RIDGE, XG_WEIGHT

SEASONS = ['2023-24', '2024-25', '2025-26']


def outcome(hg, ag):
    return 0 if hg > ag else 1 if hg == ag else 2


def metrics(P, Y):
    P = np.asarray(P); Y = np.asarray(Y); oh = np.eye(3)[Y]
    return dict(logloss=float(-np.mean(np.log(np.clip(P[np.arange(len(Y)), Y], 1e-12, 1)))),
                brier=float(np.mean(((P - oh) ** 2).sum(1))),
                rps=float(np.mean(((np.cumsum(P, 1) - np.cumsum(oh, 1))[:, :2] ** 2).sum(1) / 2)), n=len(Y))


def weekly(hist, hl, rg, beta, step=7):
    P, Y, rows = [], [], []
    for s in SEASONS:
        sm = sorted([m for m in hist if m['season'] == s], key=lambda m: m['date'])
        start = sm[0]['date']; t = days(start); tmax = days(sm[-1]['date'])
        while t <= tmax:
            wk = [m for m in sm if t <= days(m['date']) < t + step]
            if wk:
                mod = DixonColes(hl, rg, xg_weight=beta).fit(hist, dt.date.fromordinal(t).isoformat(), start)
                for m in wk:
                    P.append(mod.probs_1x2(m['home'], m['away'])); Y.append(outcome(m['hg'], m['ag'])); rows.append(m)
            t += step
    return np.array(P), np.array(Y), rows


def calibration(P, Y, bins=10):
    pooled = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for k in range(3):
        p = P[:, k]; y = (Y == k).astype(float)
        for lo in np.linspace(0, .9, bins):
            sel = (p >= lo) & (p < lo + .1)
            if sel.sum() >= 15:
                a = pooled[round(lo, 2)]; a[0] += int(sel.sum()); a[1] += float(p[sel].sum()); a[2] += float(y[sel].sum())
    return [dict(lo=lo, hi=round(lo + .1, 2), n=v[0], pred=round(v[1] / v[0], 4), obs=round(v[2] / v[0], 4)) for lo, v in sorted(pooled.items())]


def season_sim(hist, season, as_of):
    sm = sorted([m for m in hist if m['season'] == season], key=lambda m: m['date'])
    mod = DixonColes(HALF_LIFE, RIDGE, xg_weight=XG_WEIGHT).fit(hist, as_of, sm[0]['date'])
    teams = sorted({m['home'] for m in sm} | {m['away'] for m in sm})
    played = [(m['home'], m['away'], m['hg'], m['ag']) for m in sm if m['date'] < as_of]
    done = {(h, a) for h, a, *_ in played}
    rem = [(h, a) for h in teams for a in teams if h != a and (h, a) not in done]
    r = simulate_season(teams, played, rem, [mod.score_matrix(h, a) for h, a in rem], n_sims=20000)
    pts, gd = collections.Counter(), collections.Counter()
    for m in sm:
        o = outcome(m['hg'], m['ag']); pts[m['home']] += [3, 1, 0][o]; pts[m['away']] += [0, 1, 3][o]
        gd[m['home']] += m['hg'] - m['ag']; gd[m['away']] += m['ag'] - m['hg']
    champ = sorted(teams, key=lambda t: (-pts[t], -gd[t]))[0]
    title = {t: float(r['pos_dist'][i, 0]) for i, t in enumerate(teams)}
    return dict(season=season, as_of=as_of, played=len(played), champion=champ, p_champion=title[champ],
                title=dict(sorted(title.items(), key=lambda kv: -kv[1])[:4]))


if __name__ == '__main__':
    hist = sources.history_xg(PAST)
    if len(sys.argv) > 1 and sys.argv[1] == 'tune':
        for hl, b in itertools.product([240, 365], [0.0, 0.3, 0.5, 0.7, 0.9]):
            P, Y, rows = weekly(hist, hl, RIDGE, b); s = np.array([r['season'] for r in rows]); te = s == SEASONS[-1]
            print(hl, b, 'elección rps %.4f' % metrics(P[~te], Y[~te])['rps'], '| validación rps %.4f' % metrics(P[te], Y[te])['rps'])
        sys.exit()
    P, Y, rows = weekly(hist, HALF_LIFE, RIDGE, XG_WEIGHT)
    P0, _, _ = weekly(hist, HALF_LIFE, RIDGE, 0.0)
    Pm = np.array([(1 / np.array(m['odds'])) / (1 / np.array(m['odds'])).sum() for m in rows])
    base = []
    for m in rows:
        past = [outcome(x['hg'], x['ag']) for x in hist if x['date'] < m['date']][-1140:]
        base.append(np.bincount(past, minlength=3) / len(past))
    cuts = []
    for s in SEASONS:
        sm = sorted([m for m in hist if m['season'] == s], key=lambda m: m['date'])
        cuts += [season_sim(hist, s, sm[k]['date']) for k in (100, 150, 190, 290)]
    out = dict(params=dict(half_life=HALF_LIFE, ridge=RIDGE, xg_weight=XG_WEIGHT), n=len(Y), model=metrics(P, Y),
               goals_only=metrics(P0, Y), market=metrics(Pm, Y), baseline=metrics(base, Y),
               calibration_pooled=calibration(P, Y), season_cuts=cuts)
    json.dump(out, open(os.path.join(sources.ROOT, 'site', 'backtest.json'), 'w'), ensure_ascii=False)
    print({k: round(out[k]['rps'], 4) for k in ('model', 'goals_only', 'market', 'baseline')}, 'partidos', len(Y))
