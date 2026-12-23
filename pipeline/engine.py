"""
Motor de predicción de LaLiga.

1) Modelo Dixon-Coles (1997): goles ~ Poisson con fuerza de ataque/defensa por
   equipo, ventaja de local común y corrección rho para marcadores bajos.
   Ajuste por máxima verosimilitud ponderada en el tiempo (los partidos
   recientes pesan más; vida media configurable) con regularización ridge
   hacia una "prior" (0 para equipos conocidos, nivel de equipo de abajo para
   recién ascendidos sin historial).
2) Simulación Monte Carlo del resto de la temporada aplicando los desempates
   del reglamento de LaLiga: puntos -> clasificación particular entre los
   empatados (puntos y diferencia de goles) -> diferencia de goles general ->
   goles a favor -> sorteo.
"""
from __future__ import annotations
import json, glob, datetime as dt
import numpy as np
from scipy.optimize import minimize

MAXG = 10  # goles máximos por equipo en la matriz de marcadores

# --------------------------------------------------------------------------
# Datos
# --------------------------------------------------------------------------
ALIASES = {
    "Club Atlético de Madrid": "Atlético Madrid", "Atlético Madrid": "Atlético Madrid",
    "CD Alavés": "Alavés", "Deportivo Alavés": "Alavés",
    "RC Celta": "Celta", "RC Celta de Vigo": "Celta",
    "Espanyol Barcelona": "Espanyol", "RCD Espanyol de Barcelona": "Espanyol",
    "Real Betis": "Betis", "Real Betis Balompié": "Betis",
    "Real Madrid": "Real Madrid", "Real Madrid CF": "Real Madrid",
    "Real Sociedad": "Real Sociedad", "Real Sociedad de Fútbol": "Real Sociedad",
    "Real Valladolid": "Valladolid", "Real Valladolid CF": "Valladolid",
    "FC Barcelona": "Barcelona", "Athletic Club": "Athletic", "CA Osasuna": "Osasuna",
    "Rayo Vallecano de Madrid": "Rayo Vallecano", "Real Racing Club de Santander": "Racing",
    "RC Deportivo La Coruña": "Deportivo", "Málaga CF": "Málaga", "Valencia CF": "Valencia",
    "Villarreal CF": "Villarreal", "Sevilla FC": "Sevilla", "Getafe CF": "Getafe",
    "Levante UD": "Levante", "Elche CF": "Elche", "Girona FC": "Girona", "Granada CF": "Granada",
    "RCD Mallorca": "Mallorca", "UD Almería": "Almería", "UD Las Palmas": "Las Palmas",
    "Cádiz CF": "Cádiz", "CD Leganés": "Leganés", "SD Eibar": "Eibar", "SD Huesca": "Huesca",
    "Real Oviedo": "Oviedo",
}
ABBR = {"Barcelona": "BAR", "Real Madrid": "RMA", "Atlético Madrid": "ATM", "Betis": "BET",
        "Sevilla": "SEV", "Real Sociedad": "RSO", "Villarreal": "VIL", "Athletic": "ATH",
        "Alavés": "ALA", "Racing": "RAC", "Osasuna": "OSA", "Deportivo": "DEP",
        "Rayo Vallecano": "RVC", "Espanyol": "ESP", "Valencia": "VCF", "Celta": "RCC",
        "Getafe": "GET", "Levante": "LEV", "Elche": "ELC", "Málaga": "MCF"}
NAME = {v: k for k, v in ABBR.items()}
NAME["ATM"] = "Atlético"; NAME["RVC"] = "Rayo"


def _ft(x):
    s = x.get("score")
    if isinstance(s, dict):
        return s.get("ft")
    if isinstance(s, list) and len(s) == 2:
        return s
    return None


def load_history(data_dir: str) -> list[dict]:
    """Todas las temporadas completas/parciales de openfootball, nombres normalizados."""
    out = []
    for f in sorted(glob.glob(f"{data_dir}/es1_20??-??.json")):
        season = f.split("es1_")[1][:7]
        for x in json.load(open(f))["matches"]:
            r = _ft(x)
            if not r:
                continue
            out.append(dict(season=season, date=x["date"],
                            home=ALIASES.get(x["team1"], x["team1"]),
                            away=ALIASES.get(x["team2"], x["team2"]),
                            hg=int(r[0]), ag=int(r[1])))
    return out


def days(d: str) -> int:
    return dt.date.fromisoformat(d).toordinal()


# --------------------------------------------------------------------------
# Modelo Dixon-Coles con gradiente analítico
# --------------------------------------------------------------------------
class DixonColes:
    def __init__(self, half_life_days=365.0, ridge=3.0, sharpen=1.0, xg_weight=0.0):
        self.half_life = half_life_days
        self.ridge = ridge
        self.xg_weight = xg_weight  # peso del xG frente a los goles (0 = solo goles)
        self.sharpen = sharpen  # >1 amplía las diferencias de fuerza (corrige la contracción por ridge/decay)

    def fit(self, matches: list[dict], as_of: str, season_start: str | None = None, season_teams=None):
        """Ajusta con partidos anteriores a `as_of`. `season_start` sirve para
        detectar recién ascendidos (sin partidos de Primera en la temporada previa).
        `season_teams`: los equipos de la temporada, para reconocer a los ascendidos aunque aún no hayan jugado."""
        t_now = days(as_of)
        ms = [m for m in matches if days(m["date"]) < t_now]
        teams = sorted({m["home"] for m in ms} | {m["away"] for m in ms})
        self.teams = teams
        idx = {t: i for i, t in enumerate(teams)}
        self.idx = idx
        n = len(teams)
        hi = np.array([idx[m["home"]] for m in ms]); ai = np.array([idx[m["away"]] for m in ms])
        x = np.array([m["hg"] for m in ms], float); y = np.array([m["ag"] for m in ms], float)
        age = t_now - np.array([days(m["date"]) for m in ms], float)
        w = 0.5 ** (age / self.half_life)
        hx = np.array([m.get('hxg') if m.get('hxg') is not None else np.nan for m in ms], float)
        axg = np.array([m.get('axg') if m.get('axg') is not None else np.nan for m in ms], float)
        has = ~np.isnan(hx) & ~np.isnan(axg)
        b = self.xg_weight
        wg = w * np.where(has, 1 - b, 1.0)   # peso de los goles
        wx = w * np.where(has, b, 0.0)       # peso de los xG (cuasi-Poisson)
        self._data = (hi, ai, x, y, wg, np.nan_to_num(hx), np.nan_to_num(axg), wx)
        self.n_xg = int(has.sum())

        # prior: 0 para todos; los ascendidos se ajustan en una segunda pasada
        self.prior_a = np.zeros(n); self.prior_d = np.zeros(n)
        p0 = np.concatenate([[0.3, 0.25, -0.05], np.zeros(2 * n)])
        res = minimize(self._nll, p0, jac=True, method="L-BFGS-B",
                       bounds=[(None, None), (None, None), (-0.3, 0.3)] + [(None, None)] * (2 * n))
        if season_start is not None:
            ss = days(season_start)
            prev = {m["home"] for m in matches if ss - 400 < days(m["date"]) < ss} | \
                   {m["away"] for m in matches if ss - 400 < days(m["date"]) < ss}
            cur = {m["home"] for m in ms if days(m["date"]) >= ss} | {m["away"] for m in ms if days(m["date"]) >= ss}
            promoted = [t for t in (season_teams or cur) if t not in prev]
            if promoted and prev:
                a = res.x[3:3 + n]; d = res.x[3 + n:]
                estab = [idx[t] for t in prev if t in idx]
                strength = a[estab] - d[estab]
                bottom = np.array(estab)[np.argsort(strength)[:3]]
                pa, pd = a[bottom].mean(), d[bottom].mean()
                for t in promoted:
                    if t in idx:
                        self.prior_a[idx[t]] = pa; self.prior_d[idx[t]] = pd
                res = minimize(self._nll, res.x, jac=True, method="L-BFGS-B",
                               bounds=[(None, None), (None, None), (-0.3, 0.3)] + [(None, None)] * (2 * n))
            self.promoted = promoted
        p = res.x
        self.mu, self.home, self.rho = p[0], p[1], p[2]
        self.att = dict(zip(teams, p[3:3 + n])); self.dfn = dict(zip(teams, p[3 + n:]))
        if season_teams and getattr(self, 'promoted', None) and prev:  # ascendidos sin un solo partido en los datos
            for t in self.promoted:
                self.att.setdefault(t, pa); self.dfn.setdefault(t, pd)
        self.success = res.success
        return self

    def _nll(self, p):
        hi, ai, x, y, w, hx, axg, wx = self._data
        n = len(self.teams)
        mu, h, rho = p[0], p[1], p[2]
        a = p[3:3 + n]; d = p[3 + n:]
        ll_ = mu + h + a[hi] + d[ai]; ln = mu + a[ai] + d[hi]
        lam = np.exp(ll_); nu = np.exp(ln)
        tau = np.ones_like(lam)
        dtl = np.zeros_like(lam); dtn = np.zeros_like(lam); dtr = np.zeros_like(lam)
        m00 = (x == 0) & (y == 0); m01 = (x == 0) & (y == 1); m10 = (x == 1) & (y == 0); m11 = (x == 1) & (y == 1)
        tau[m00] = 1 - lam[m00] * nu[m00] * rho
        tau[m01] = 1 + lam[m01] * rho
        tau[m10] = 1 + nu[m10] * rho
        tau[m11] = 1 - rho
        tau = np.maximum(tau, 1e-10)
        dtl[m00] = -lam[m00] * nu[m00] * rho / tau[m00]; dtn[m00] = dtl[m00]; dtr[m00] = -lam[m00] * nu[m00] / tau[m00]
        dtl[m01] = lam[m01] * rho / tau[m01]; dtr[m01] = lam[m01] / tau[m01]
        dtn[m10] = nu[m10] * rho / tau[m10]; dtr[m10] = nu[m10] / tau[m10]
        dtr[m11] = -1 / tau[m11]
        ll = w * (np.log(tau) + x * ll_ - lam + y * ln - nu) + wx * (hx * ll_ - lam + axg * ln - nu)
        gl = w * (x - lam + dtl) + wx * (hx - lam); gn = w * (y - nu + dtn) + wx * (axg - nu)
        g = np.zeros_like(p)
        g[0] = gl.sum() + gn.sum(); g[1] = gl.sum(); g[2] = (w * dtr).sum()
        g[3:3 + n] = np.bincount(hi, gl, n) + np.bincount(ai, gn, n)
        g[3 + n:] = np.bincount(ai, gl, n) + np.bincount(hi, gn, n)
        # ridge hacia la prior
        ra = a - self.prior_a; rd = d - self.prior_d
        pen = self.ridge * (ra @ ra + rd @ rd)
        g[3:3 + n] -= 2 * self.ridge * ra; g[3 + n:] -= 2 * self.ridge * rd
        return -(ll.sum() - pen), -g

    # --- predicción ------------------------------------------------------
    def rate(self, home, away):
        a = lambda t: self.att.get(t, self.prior_a.min() if len(self.prior_a) else 0.0)
        d = lambda t: self.dfn.get(t, self.prior_d.max() if len(self.prior_d) else 0.0)
        k = self.sharpen
        lam = np.exp(self.mu + self.home + k * (a(home) + d(away)))
        nu = np.exp(self.mu + k * (a(away) + d(home)))
        return float(lam), float(nu)

    def score_matrix(self, home, away):
        lam, nu = self.rate(home, away)
        return score_matrix(lam, nu, self.rho)

    def probs_1x2(self, home, away):
        M = self.score_matrix(home, away)
        return float(np.tril(M, -1).sum()), float(np.trace(M)), float(np.triu(M, 1).sum())


def score_matrix(lam, nu, rho):
    from scipy.stats import poisson
    g = np.arange(MAXG + 1)
    M = np.outer(poisson.pmf(g, lam), poisson.pmf(g, nu))
    M[0, 0] *= 1 - lam * nu * rho; M[0, 1] *= 1 + lam * rho
    M[1, 0] *= 1 + nu * rho; M[1, 1] *= 1 - rho
    return M / M.sum()


def likely_score(M):
    """Marcador más probable DEL RESULTADO FAVORITO (1, X o 2), para que cuadre con el porcentaje destacado.
    El marcador exacto más probable de todos suele ser 1-1 aunque un equipo tenga un 60 % de ganar."""
    p = [np.tril(M, -1).sum(), np.trace(M), np.triu(M, 1).sum()]
    r = int(np.argmax(p)); n = M.shape[0]
    mask = np.tril(np.ones((n, n)), -1) if r == 0 else np.eye(n) if r == 1 else np.triu(np.ones((n, n)), 1)
    i, j = np.unravel_index((M * mask).argmax(), M.shape)
    return int(i), int(j)


# --------------------------------------------------------------------------
# Desempates (art. 201 del Reglamento General de la RFEF)
#  - Dos clubes: diferencia de goles en sus partidos, diferencia general, goles a favor.
#  - Más de dos: puntos entre ellos, diferencia de goles entre ellos, diferencia general,
#    goles a favor. Si un criterio separa a alguno, los que siguen empatados vuelven a
#    empezar con los criterios que les toquen según sean dos o más.
#  - Fair play y partido de desempate no se modelan: se sortea.
# --------------------------------------------------------------------------
def resolve_tie(group, h2hp, h2hg, gd, gf, rnd):
    if len(group) <= 1:
        return list(group)
    if len(group) == 2:
        a, b = group
        crits = [lambda t: h2hg[t, b if t == a else a], lambda t: gd[t], lambda t: gf[t]]
    else:
        crits = [lambda t: sum(h2hp[t, u] for u in group), lambda t: sum(h2hg[t, u] for u in group),
                 lambda t: gd[t], lambda t: gf[t]]
    for c in crits:
        v = {t: c(t) for t in group}
        if len(set(v.values())) > 1:
            out = []
            for val in sorted(set(v.values()), reverse=True):
                out += resolve_tie([t for t in group if v[t] == val], h2hp, h2hg, gd, gf, rnd)
            return out
    return sorted(group, key=lambda t: -rnd[t])


def rank_table(pts, h2hp, h2hg, gd, gf, rnd):
    """Orden final (mejor primero) de una temporada concreta, con el reglamento completo."""
    out = []
    for p in sorted(set(pts.tolist()), reverse=True):
        out += resolve_tie([t for t in range(len(pts)) if pts[t] == p], h2hp, h2hg, gd, gf, rnd)
    return out


# --------------------------------------------------------------------------
# Simulación de temporada
# --------------------------------------------------------------------------
def simulate_season(teams, played, remaining, matrices, n_sims=100_000, chunk=10_000, seed=1):
    """teams: lista de ids; played: [(h,a,hg,ag)]; remaining: [(h,a)];
    matrices: lista de matrices (MAXG+1)^2 por partido restante.
    Devuelve dict con distribución de posiciones, puntos, etc."""
    rng = np.random.default_rng(seed)
    T = len(teams); ix = {t: i for i, t in enumerate(teams)}
    base_pts = np.zeros(T, int); base_gf = np.zeros(T, int); base_ga = np.zeros(T, int)
    base_h2hp = np.zeros((T, T), int); base_h2hg = np.zeros((T, T), int)
    for h, a, hg, ag in played:
        i, j = ix[h], ix[a]
        base_gf[i] += hg; base_ga[i] += ag; base_gf[j] += ag; base_ga[j] += hg
        pi, pj = (3, 0) if hg > ag else (1, 1) if hg == ag else (0, 3)
        base_pts[i] += pi; base_pts[j] += pj
        base_h2hp[i, j] += pi; base_h2hp[j, i] += pj
        base_h2hg[i, j] += hg - ag; base_h2hg[j, i] += ag - hg
    K = MAXG + 1
    cdfs = [np.cumsum(M.ravel()) for M in matrices]
    pos_count = np.zeros((T, T), np.int64)
    pts_sum = np.zeros(T); pts_all = []
    # para el gráfico de "puntos finales" guardamos histogramas
    pts_hist = np.zeros((T, 115), np.int64)
    # para «¿cuántos puntos hacen falta?»: por puntos finales, temporadas-equipo en total, salvadas y en Champions
    cut_n = np.zeros(115, np.int64); cut_safe = np.zeros(115, np.int64); cut_top4 = np.zeros(115, np.int64)
    done = 0
    while done < n_sims:
        N = min(chunk, n_sims - done)
        pts = np.tile(base_pts, (N, 1)); gf = np.tile(base_gf, (N, 1)); ga = np.tile(base_ga, (N, 1))
        h2hp = np.tile(base_h2hp, (N, 1, 1)); h2hg = np.tile(base_h2hg, (N, 1, 1))
        for (h, a), cdf in zip(remaining, cdfs):
            i, j = ix[h], ix[a]
            u = rng.random(N)
            cell = np.minimum(np.searchsorted(cdf, u, side="right"), K * K - 1)
            hg = cell // K; ag = cell % K
            gf[:, i] += hg; ga[:, i] += ag; gf[:, j] += ag; ga[:, j] += hg
            pi = np.where(hg > ag, 3, np.where(hg == ag, 1, 0)); pj = np.where(hg < ag, 3, np.where(hg == ag, 1, 0))
            pts[:, i] += pi; pts[:, j] += pj
            h2hp[:, i, j] += pi; h2hp[:, j, i] += pj
            h2hg[:, i, j] += hg - ag; h2hg[:, j, i] += ag - hg
        eq = pts[:, :, None] == pts[:, None, :]
        hp = (h2hp * eq).sum(2); hgd = (h2hg * eq).sum(2)
        gd = gf - ga
        rnd = rng.random((N, T))
        order = np.lexsort((rnd, gf, gd, hgd, hp, pts), axis=1)[:, ::-1]  # mejor primero
        # Empates a puntos de 3 o más equipos: se resuelven uno a uno con el reglamento completo
        # (la ordenación vectorizada ya es exacta para empates de dos).
        ps = np.take_along_axis(pts, order, axis=1)
        need = np.nonzero((ps[:, :-2] == ps[:, 2:]).any(axis=1))[0]
        for s_ in need:
            order[s_] = rank_table(pts[s_], h2hp[s_], h2hg[s_], gd[s_], gf[s_], rnd[s_])
        pos = np.empty_like(order); np.put_along_axis(pos, order, np.arange(T)[None, :].repeat(N, 0), axis=1)
        for t in range(T):
            pos_count[t] += np.bincount(pos[:, t], minlength=T)
            pts_hist[t] += np.bincount(np.minimum(pts[:, t], 114), minlength=115)
        pc = np.minimum(pts, 114)
        cut_n += np.bincount(pc.ravel(), minlength=115)
        cut_safe += np.bincount(pc[pos < T - 3], minlength=115)   # se salva: no acaba en los tres últimos
        cut_top4 += np.bincount(pc[pos < 4], minlength=115)       # plaza de Champions: entre los cuatro primeros
        pts_sum += pts.sum(0)
        done += N
    dist = pos_count / n_sims
    return dict(teams=teams, pos_dist=dist, exp_pts=pts_sum / n_sims, pts_hist=pts_hist / n_sims,
                cuts=dict(n=cut_n, safe=cut_safe, top4=cut_top4),
                base_pts=base_pts, base_gf=base_gf, base_ga=base_ga, base_h2hp=base_h2hp, base_h2hg=base_h2hg)
