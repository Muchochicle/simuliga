/* Motor de simulación en el navegador (mismo modelo que el de Python).
   prepare(data) precalcula las matrices de marcadores; simulate(prep, forced, n, seed)
   juega el resto de la Liga n veces. forced = {indiceDePartido: 'H'|'D'|'A'}. */
(function (root) {
  'use strict';
  var K = 11;

  function poisPmf(l) {
    var out = new Float64Array(K), p = Math.exp(-l);
    for (var k = 0; k < K; k++) { out[k] = p; p = p * l / (k + 1); }
    return out;
  }

  function scoreMatrix(lam, nu, rho) {
    var a = poisPmf(lam), b = poisPmf(nu), M = new Float64Array(K * K), s = 0;
    for (var i = 0; i < K; i++) for (var j = 0; j < K; j++) M[i * K + j] = a[i] * b[j];
    M[0] *= 1 - lam * nu * rho; M[1] *= 1 + lam * rho; M[K] *= 1 + nu * rho; M[K + 1] *= 1 - rho;
    for (i = 0; i < K * K; i++) s += M[i];
    for (i = 0; i < K * K; i++) M[i] /= s;
    return M;
  }

  function cdfOf(M, keep) {
    var c = new Float64Array(K * K), s = 0, i;
    for (i = 0; i < K * K; i++) { if (keep(Math.floor(i / K), i % K)) s += M[i]; c[i] = s; }
    for (i = 0; i < K * K; i++) c[i] /= s;
    return c;
  }

  // Partido en juego: marcador actual + goles que faltan, con el ritmo esperado de cada equipo
  // en el tiempo que queda (90 minutos más unos 5 de añadido).
  function inplayMatrix(lam, nu, minute, score) {
    var r = Math.max(0.02, (95 - Math.min(minute || 0, 93)) / 95);
    var a = poisPmf(lam * r), b = poisPmf(nu * r), M = new Float64Array(K * K), s = 0, i, j;
    for (i = 0; i < K; i++) for (j = 0; j < K; j++) M[Math.min(K - 1, score[0] + i) * K + Math.min(K - 1, score[1] + j)] += a[i] * b[j];
    for (i = 0; i < K * K; i++) s += M[i];
    for (i = 0; i < K * K; i++) M[i] /= s;
    return M;
  }
  function cdfFromMatrix(M) { return cdfOf(M, function () { return true; }); }

  function prepare(data) {
    var teams = data.teams.map(function (t) { return t.id; }).slice().sort();
    var T = teams.length, ix = {};
    teams.forEach(function (t, i) { ix[t] = i; });
    var pts = new Int32Array(T), gf = new Int32Array(T), ga = new Int32Array(T);
    var hp = new Int32Array(T * T), hg = new Int32Array(T * T);
    data.played.forEach(function (m) {
      var i = ix[m.h], j = ix[m.a], pi = m.hg > m.ag ? 3 : m.hg === m.ag ? 1 : 0, pj = m.hg < m.ag ? 3 : m.hg === m.ag ? 1 : 0;
      gf[i] += m.hg; ga[i] += m.ag; gf[j] += m.ag; ga[j] += m.hg; pts[i] += pi; pts[j] += pj;
      hp[i * T + j] += pi; hp[j * T + i] += pj; hg[i * T + j] += m.hg - m.ag; hg[j * T + i] += m.ag - m.hg;
    });
    var rho = data.model.rho;
    var fx = data.fixtures.map(function (f) {
      var M = scoreMatrix(f.lam, f.nu, rho);
      return {
        i: ix[f.h], j: ix[f.a],
        any: cdfOf(M, function () { return true; }),
        H: cdfOf(M, function (x, y) { return x > y; }),
        D: cdfOf(M, function (x, y) { return x === y; }),
        A: cdfOf(M, function (x, y) { return x < y; })
      };
    });
    return { teams: teams, T: T, ix: ix, pts: pts, gf: gf, ga: ga, hp: hp, hg: hg, fx: fx };
  }

  // Números aleatorios "por contador": cada (simulación, partido) tiene su propio número, así dos
  // simulaciones con calendarios distintos comparten la aleatoriedad del resto de partidos.
  function h32(a) { a ^= a >>> 16; a = Math.imul(a, 0x7feb352d); a ^= a >>> 15; a = Math.imul(a, 0x846ca68b); a ^= a >>> 16; return a >>> 0; }
  function cu(seed, s, id) { return h32((h32((s * 0x9E3779B1 + seed) | 0) + Math.imul(id + 1, 0x85EBCA77)) | 0) / 4294967296; }

  function rng(seed) { // mulberry32
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) | 0; var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function pick(c, u) { // primera celda con cdf > u
    var lo = 0, hi = c.length - 1;
    while (lo < hi) { var mid = (lo + hi) >> 1; if (c[mid] > u) hi = mid; else lo = mid + 1; }
    return lo;
  }

  // Desempates del art. 201 RFEF: dos clubes -> diferencia de goles entre ellos, general, goles a favor;
  // más de dos -> puntos entre ellos, diferencia entre ellos, general, goles a favor; si un criterio
  // separa a alguno, los que siguen empatados vuelven a empezar según sean dos o más.
  function resolveTie(g, T, gf, ga, hp, hg, rnd) {
    if (g.length <= 1) return g.slice();
    var crits;
    if (g.length === 2) {
      var a = g[0], b = g[1];
      crits = [function (t) { return hg[t * T + (t === a ? b : a)]; }, function (t) { return gf[t] - ga[t]; }, function (t) { return gf[t]; }];
    } else {
      crits = [function (t) { var s = 0; for (var k = 0; k < g.length; k++) s += hp[t * T + g[k]]; return s; },
        function (t) { var s = 0; for (var k = 0; k < g.length; k++) s += hg[t * T + g[k]]; return s; },
        function (t) { return gf[t] - ga[t]; }, function (t) { return gf[t]; }];
    }
    for (var c = 0; c < crits.length; c++) {
      var vals = g.map(crits[c]), uniq = Array.from(new Set(vals)).sort(function (x, y) { return y - x; });
      if (uniq.length > 1) {
        var out = [];
        uniq.forEach(function (v) { out = out.concat(resolveTie(g.filter(function (t, i) { return vals[i] === v; }), T, gf, ga, hp, hg, rnd)); });
        return out;
      }
    }
    return g.slice().sort(function (x, y) { return rnd[y] - rnd[x]; });
  }

  function rankTable(T, pts, gf, ga, hp, hg, rnd) {
    var ids = [], out = [];
    for (var i = 0; i < T; i++) ids.push(i);
    Array.from(new Set(Array.from(pts))).sort(function (x, y) { return y - x; }).forEach(function (p) {
      out = out.concat(resolveTie(ids.filter(function (t) { return pts[t] === p; }), T, gf, ga, hp, hg, rnd));
    });
    return out;
  }

  function simulate(P, forced, n, seed) {
    forced = forced || {}; seed = seed || 1; var T = P.T;
    var pos = new Float64Array(T * T), ptsSum = new Float64Array(T), hist = new Float64Array(T * 115);
    var pts = new Int32Array(T), gf = new Int32Array(T), ga = new Int32Array(T);
    var hp = new Int32Array(T * T), hg = new Int32Array(T * T);
    var key1 = new Int32Array(T), key2 = new Int32Array(T), rnd = new Float64Array(T);
    var order = []; for (var q = 0; q < T; q++) order.push(q);
    var cdfs = P.fx.map(function (f, k) { var v = forced[k]; return v ? (typeof v === 'string' ? f[v] : v) : f.any; });
    for (var s = 0; s < n; s++) {
      pts.set(P.pts); gf.set(P.gf); ga.set(P.ga); hp.set(P.hp); hg.set(P.hg);
      for (var k = 0; k < P.fx.length; k++) {
        var f = P.fx[k], cell = pick(cdfs[k], cu(seed, s, f.i * T + f.j)), x = (cell / K) | 0, y = cell % K, i = f.i, j = f.j;
        var pi = x > y ? 3 : x === y ? 1 : 0, pj = x < y ? 3 : x === y ? 1 : 0;
        gf[i] += x; ga[i] += y; gf[j] += y; ga[j] += x; pts[i] += pi; pts[j] += pj;
        hp[i * T + j] += pi; hp[j * T + i] += pj; hg[i * T + j] += x - y; hg[j * T + i] += y - x;
      }
      for (var a = 0; a < T; a++) {
        var s1 = 0, s2 = 0;
        for (var b = 0; b < T; b++) if (pts[b] === pts[a]) { s1 += hp[a * T + b]; s2 += hg[a * T + b]; }
        key1[a] = s1; key2[a] = s2; rnd[a] = cu(seed, s, 1000 + a); ptsSum[a] += pts[a]; hist[a * 115 + Math.min(pts[a], 114)] += 1;
      }
      order.sort(function (u, v) {
        return (pts[v] - pts[u]) || (key1[v] - key1[u]) || (key2[v] - key2[u]) ||
          ((gf[v] - ga[v]) - (gf[u] - ga[u])) || (gf[v] - gf[u]) || (rnd[v] - rnd[u]);
      });
      for (var z = 0; z < T - 2; z++) if (pts[order[z]] === pts[order[z + 2]]) { order = rankTable(T, pts, gf, ga, hp, hg, rnd); break; }
      for (var r = 0; r < T; r++) pos[order[r] * T + r] += 1;
    }
    var out = {};
    P.teams.forEach(function (t, i) {
      var d = []; for (var r = 0; r < T; r++) d.push(pos[i * T + r] / n);
      var c = 0, p10 = 0, p90 = 0;
      for (var q2 = 0; q2 < 115; q2++) { c += hist[i * 115 + q2] / n; if (c < 0.1) p10 = q2 + 1; if (c < 0.9) p90 = q2 + 1; }
      out[t] = { p10: p10, p90: p90,
        pos: d, title: d[0], top4: d[0] + d[1] + d[2] + d[3],
        releg: d[17] + d[18] + d[19], xpts: ptsSum[i] / n
      };
    });
    return out;
  }

  var api = { prepare: prepare, simulate: simulate, scoreMatrix: scoreMatrix, rankTable: rankTable, inplayMatrix: inplayMatrix, cdfFromMatrix: cdfFromMatrix };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.LigaSim = api;
})(this);
