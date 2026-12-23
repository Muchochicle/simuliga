/* Cálculos de «Tu temporada»: calculaTemporada juega n veces los partidos que faltan y devuelve las cifras de cada equipo
   (en segundo plano); temporadaTipica da los resultados de los partidos que se dejan en blanco. */
if (typeof importScripts === 'function') importScripts('../sim.js');
(function (root) {
  'use strict';
  // datos = temporada.json · res = resultados de las jornadas ya jugadas, en el orden del calendario
  root.calculaTemporada = function (datos, res, n, seed) {
    var played = [], fixtures = [];
    datos.rounds.forEach(function (j, r) {
      j.forEach(function (m, k) {
        if (r < res.length) played.push({ h: m[0], a: m[1], hg: res[r][k][0], ag: res[r][k][1] });
        else fixtures.push({ h: m[0], a: m[1], lam: m[2], nu: m[3] });
      });
    });
    var P = root.LigaSim.prepare({ teams: datos.teams, played: played, fixtures: fixtures, model: { rho: datos.rho } });
    return root.LigaSim.simulate(P, {}, fixtures.length ? n : 1, seed);
  };
  /* La temporada de la que salen los partidos que nadie pone: juega n temporadas enteras con las probabilidades del
     modelo y se queda con la que más se parece a lo que el modelo espera de cada equipo, tanto a mitad de camino como
     al final. Una sola temporada al azar da a veces clasificaciones raras; así hay sorpresas sueltas, pero la tabla
     tiene sentido. La misma semilla da siempre la misma temporada: [jornada][partido] = [goles local, goles visitante]. */
  var CORTES = [5, 10, 19, 28, 38], PESOS = [0.5, 0.7, 1, 1, 2], K = 11, MAXG = 9;
  root.temporadaTipica = function (datos, seed, n) {
    var T = datos.teams.length, C = CORTES.length, W = C * T, ix = {};
    datos.teams.forEach(function (t, i) { ix[t.id] = i; });
    var rounds = datos.rounds.map(function (j) {
      return j.map(function (m) {
        var M = root.LigaSim.scoreMatrix(m[2], m[3], datos.rho), c = new Float64Array(K * K), s = 0;
        for (var i = 0; i < K * K; i++) c[i] = s += M[i];
        return { h: ix[m[0]], a: ix[m[1]], c: c };
      });
    });
    function azar(s) { // mulberry32, con su propia semilla para cada temporada
      var a = (Math.imul(seed, 0x9E3779B1) + Math.imul(s + 1, 0x85EBCA77)) | 0;
      return function () {
        a = (a + 0x6D2B79F5) | 0; var t = Math.imul(a ^ (a >>> 15), 1 | a);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
      };
    }
    function juega(s, cada) { // recorre la temporada s y llama a cada(jornada, partido, goles, goles)
      var u = azar(s);
      rounds.forEach(function (j, r) {
        j.forEach(function (f, k) {
          var v = u(), lo = 0, hi = K * K - 1;
          while (lo < hi) { var mid = (lo + hi) >> 1; if (f.c[mid] > v) hi = mid; else lo = mid + 1; }
          cada(r, k, (lo / K) | 0, lo % K);
        });
      });
    }
    var P = new Uint8Array(n * W), media = new Float64Array(W), vari = new Float64Array(W), s, w;
    for (s = 0; s < n; s++) { // puntos de cada equipo en cada corte
      var pts = new Uint8Array(T), q = 0;
      juega(s, function (r, k, x, y) {
        var f = rounds[r][k];
        if (x > y) pts[f.h] += 3; else if (x < y) pts[f.a] += 3; else { pts[f.h]++; pts[f.a]++; }
        if (r + 1 === CORTES[q] && k === rounds[r].length - 1) { P.set(pts, s * W + q * T); q++; }
      });
    }
    for (s = 0; s < n; s++) for (w = 0; w < W; w++) media[w] += P[s * W + w] / n;
    for (s = 0; s < n; s++) for (w = 0; w < W; w++) vari[w] += Math.pow(P[s * W + w] - media[w], 2) / n;
    var mejor = 0, menos = Infinity;
    for (s = 0; s < n; s++) {
      var d = 0;
      for (w = 0; w < W; w++) d += PESOS[(w / T) | 0] * Math.pow(P[s * W + w] - media[w], 2) / (vari[w] || 1);
      if (d < menos) { menos = d; mejor = s; }
    }
    var out = rounds.map(function () { return []; });
    juega(mejor, function (r, k, x, y) { out[r][k] = [Math.min(MAXG, x), Math.min(MAXG, y)]; });
    return out;
  };
  if (typeof importScripts === 'function') {
    var datos = null;
    root.onmessage = function (ev) {
      var d = ev.data;
      if (d.datos) { datos = d.datos; return; }
      root.postMessage({ id: d.id, out: root.calculaTemporada(datos, d.res, d.n, d.seed) });
    };
  }
})(typeof self !== 'undefined' ? self : this);
