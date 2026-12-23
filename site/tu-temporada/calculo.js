/* Cálculo en segundo plano de «Tu temporada»: juega n veces los partidos que faltan y devuelve las cifras de cada equipo. */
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
  if (typeof importScripts === 'function') {
    var datos = null;
    root.onmessage = function (ev) {
      var d = ev.data;
      if (d.datos) { datos = d.datos; return; }
      root.postMessage({ id: d.id, out: root.calculaTemporada(datos, d.res, d.n, d.seed) });
    };
  }
})(typeof self !== 'undefined' ? self : this);
