// Simuliga · directo al minuto (Cloudflare Workers, plan gratuito).
//
// Cada minuto (Cron Trigger) consulta en football-data.org los partidos de LaLiga de ayer a mañana
// y guarda un resumen en KV solo si ha cambiado algo. La web lo lee en /live.json mientras hay partidos.
// Si este servicio no está o falla, la web usa el live.json de GitHub (cada 5-15 minutos).
//
// Necesita: el secreto FOOTBALL_DATA_TOKEN y un espacio KV enlazado como LIVE (ver wrangler.toml).

const API = 'https://api.football-data.org/v4/competitions/PD/matches';
const HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Access-Control-Allow-Origin': '*',
  'Cache-Control': 'public, max-age=20',
};

export function summarize(api) {
  return (api.matches || []).map(m => {
    const ft = (m.score && m.score.fullTime) || {};
    const row = {
      hid: m.homeTeam && m.homeTeam.id, aid: m.awayTeam && m.awayTeam.id,
      status: m.status, utc: m.utcDate,
      score: ft.home != null && ft.away != null ? [ft.home, ft.away] : null,
    };
    if (m.minute != null) row.minute = Number(m.minute) || m.minute;
    return row;
  });
}

const day = (d, k) => new Date(d.getTime() + k * 864e5).toISOString().slice(0, 10);

export async function refresh(env, now = new Date(), fetcher = fetch) {
  const url = `${API}?dateFrom=${day(now, -1)}&dateTo=${day(now, 1)}`;
  const r = await fetcher(url, { headers: { 'X-Auth-Token': env.FOOTBALL_DATA_TOKEN } });
  if (!r.ok) throw new Error(`football-data respondió ${r.status}`);
  const matches = summarize(await r.json());
  const old = await env.LIVE.get('live', 'json');
  if (old && JSON.stringify(old.matches) === JSON.stringify(matches)) return false; // sin cambios: no se gasta una escritura
  await env.LIVE.put('live', JSON.stringify({ matches, updated: now.toISOString().slice(0, 19) + 'Z' }));
  return true;
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(refresh(env));
  },
  async fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (request.method === 'OPTIONS') return new Response(null, { headers: HEADERS });
    if (path !== '/live.json') return new Response('Simuliga · directo. Datos en /live.json', { status: 404, headers: HEADERS });
    const body = await env.LIVE.get('live');
    return new Response(body || '{"matches":[]}', { headers: HEADERS });
  },
};
