"""Pruebas del reglamento de desempates y de la coherencia del motor. Ejecutar: python -m pytest tests"""
import os, sys, json, subprocess
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
from engine import rank_table, simulate_season, score_matrix


def tables(results, T):
    pts = np.zeros(T, int); gf = np.zeros(T, int); ga = np.zeros(T, int)
    hp = np.zeros((T, T), int); hg = np.zeros((T, T), int)
    for i, j, x, y in results:
        pi, pj = (3, 0) if x > y else (1, 1) if x == y else (0, 3)
        pts[i] += pi; pts[j] += pj; gf[i] += x; ga[i] += y; gf[j] += y; ga[j] += x
        hp[i, j] += pi; hp[j, i] += pj; hg[i, j] += x - y; hg[j, i] += y - x
    return pts, hp, hg, gf - ga, gf


def test_dos_equipos_manda_el_goal_average_particular():
    # A (0) y B (1) acaban con 7 puntos. A tiene mucha mejor diferencia general (+15 frente a -1),
    # pero B ganó el duelo directo (1-0 y 1-1): B va por delante.
    A, B, C, D = 0, 1, 2, 3
    r = [(A, B, 0, 1), (B, A, 1, 1), (A, C, 9, 0), (C, A, 0, 9), (B, C, 1, 0), (C, B, 1, 0),
         (A, D, 0, 1), (D, A, 1, 0), (B, D, 0, 1), (D, B, 1, 0)]
    pts, hp, hg, gd, gf = tables(r, 4)
    assert pts[A] == pts[B] == 7 and gd[A] > gd[B]
    order = rank_table(pts, hp, hg, gd, gf, np.zeros(4))
    assert order.index(B) < order.index(A), order


def test_tres_equipos_y_luego_duelo_directo_entre_los_dos_que_quedan():
    # A, B y C acaban con 12 puntos. Entre ellos, A suma 12 y B y C 3: A queda primero.
    # B y C siguen empatados: se aplica la regla de DOS clubes (su duelo directo, que gana B),
    # aunque la diferencia de goles entre los tres favorecería a C.
    A, B, C, D, E = 0, 1, 2, 3, 4
    r = [(A, B, 5, 0), (B, A, 0, 5), (A, C, 1, 0), (C, A, 0, 1), (B, C, 2, 0), (C, B, 1, 0)]
    r += [(B, D, 1, 0), (B, E, 1, 0), (D, B, 0, 1), (C, D, 1, 0), (C, E, 1, 0), (E, C, 0, 1), (A, D, 0, 1), (A, E, 0, 1), (D, A, 1, 0)]
    pts, hp, hg, gd, gf = tables(r, 5)
    assert pts[A] == pts[B] == pts[C] == 12, pts
    assert hg[C, A] + hg[C, B] > hg[B, A] + hg[B, C]  # el criterio incompleto pondría a C delante de B
    order = rank_table(pts, hp, hg, gd, gf, np.zeros(5))
    assert order[:3] == [A, B, C], order


def test_simulacion_con_empates_reales_es_coherente():
    # 4 equipos iguales: muchos empates; las probabilidades de cada puesto deben sumar 1
    teams = ['A', 'B', 'C', 'D']
    rem = [(h, a) for h in teams for a in teams if h != a]
    r = simulate_season(teams, [], rem, [score_matrix(1.2, 1.2, 0.0)] * len(rem), n_sims=5000, chunk=2500)
    assert np.allclose(r['pos_dist'].sum(0), 1) and np.allclose(r['pos_dist'].sum(1), 1)
    assert np.all(np.abs(r['pos_dist'] - 0.25) < 0.03)  # equipos idénticos -> reparto simétrico


def test_javascript_aplica_el_mismo_reglamento():
    js = os.path.join(ROOT, 'site', 'sim.js')
    code = f"""
const S = require({json.dumps(js)});
const A=0,B=1,C=2,D=3,E=4, r=[[A,B,5,0],[B,A,0,5],[A,C,1,0],[C,A,0,1],[B,C,2,0],[C,B,1,0],[B,D,1,0],[B,E,1,0],[D,B,0,1],[C,D,1,0],[C,E,1,0],[E,C,0,1],[A,D,0,1],[A,E,0,1],[D,A,1,0]];
const T=5, pts=new Int32Array(T), gf=new Int32Array(T), ga=new Int32Array(T), hp=new Int32Array(T*T), hg=new Int32Array(T*T);
for (const [i,j,x,y] of r) {{ const pi=x>y?3:x===y?1:0, pj=x<y?3:x===y?1:0; pts[i]+=pi; pts[j]+=pj; gf[i]+=x; ga[i]+=y; gf[j]+=y; ga[j]+=x; hp[i*T+j]+=pi; hp[j*T+i]+=pj; hg[i*T+j]+=x-y; hg[j*T+i]+=y-x; }}
console.log(JSON.stringify(S.rankTable(T, pts, gf, ga, hp, hg, new Float64Array(T))));
"""
    out = subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout.strip()
    assert json.loads(out)[:3] == [0, 1, 2], out


def test_directo_coherente_con_la_previa_y_con_el_final():
    js = os.path.join(ROOT, 'site', 'sim.js')
    code = f"""
const S = require({json.dumps(js)});
const t = M => {{ const p=[0,0,0]; for (let i=0;i<M.length;i++) {{ const a=Math.floor(i/11), b=i%11; p[a>b?0:a===b?1:2]+=M[i]; }} return p; }};
const pre = t(S.scoreMatrix(1.4, 1.1, 0)), m0 = t(S.inplayMatrix(1.4, 1.1, 0, [0,0])), fin = t(S.inplayMatrix(1.4, 1.1, 93, [2,1]));
console.log(JSON.stringify({{pre, m0, fin}}));
"""
    r = json.loads(subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout)
    assert max(abs(a - b) for a, b in zip(r['pre'], r['m0'])) < 0.005  # minuto 0 = previa
    assert r['fin'][0] > 0.9  # 2-1 en el 93: casi seguro que gana el local


def test_avisos_solo_de_partidos_recientes():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import avisos
    d = {'generated': '2026-12-12T22:10:00+00:00', 'names': {'ELC': 'Elche', 'SEV': 'Sevilla', 'GET': 'Getafe'},
         'changes': {'results': [{'h': 'ELC', 'a': 'SEV', 'hg': 2, 'ag': 0, 'date': '2026-12-11'}],
                     'deltas': [{'team': 'ELC', 'metric': 'releg', 'before': 0.43, 'after': 0.33, 'd': -0.10}]}}
    t, n = avisos.compose(d, 0.05, set())
    assert t.startswith('El Elche') and 'al Sevilla (2-0)' in t and '43 %' in t and len(n) == 1  # frases, no «Elche, descenso: …»
    assert avisos.compose(d, 0.05, {'2026-12-11:ELC-SEV'}) == (None, [])  # ya avisado
    d['changes']['results'].append({'h': 'GET', 'a': 'SEV', 'hg': 0, 'ag': 0, 'date': '2026-12-01'})
    t, n = avisos.compose(d, 0.05, set())
    assert t is None and len(n) == 2  # mezcla con un partido viejo: se marca sin publicar
    assert len(avisos.fit('x\n\n' + '\n'.join(['y' * 80] * 6), 'https://a.b/')) <= 300
    assert avisos.tema(d, 0.05) == 'quien-baja-a-segunda/' and avisos.tema(d, 0.5) == ''


def test_servicio_directo_al_minuto():
    code = """
import w, { refresh } from %s;
const store = {}; let writes = 0;
const env = { FOOTBALL_DATA_TOKEN: 'x', LIVE: { get: async (k, t) => store[k] == null ? null : (t === 'json' ? JSON.parse(store[k]) : store[k]),
                                               put: async (k, v) => { store[k] = v; writes++; } } };
const api = { matches: [{ homeTeam: { id: 285 }, awayTeam: { id: 559 }, status: 'IN_PLAY', utcDate: 'u', minute: 37, score: { fullTime: { home: 1, away: 0 } } }] };
const fetcher = async () => ({ ok: true, json: async () => api });
const now = new Date('2026-12-11T20:40:00Z');
const a = await refresh(env, now, fetcher), b = await refresh(env, now, fetcher);
const body = JSON.parse(await (await w.fetch(new Request('https://x/live.json'), env)).text());
console.log(JSON.stringify({ a, b, writes, m: body.matches[0] }));
""" % json.dumps(os.path.join(ROOT, 'worker', 'directo.mjs'))
    r = json.loads(subprocess.run(['node', '--input-type=module', '-e', code], capture_output=True, text=True, check=True).stdout)
    assert r['a'] and not r['b'] and r['writes'] == 1  # sin cambios no se escribe
    assert r['m'] == {'hid': 285, 'aid': 559, 'status': 'IN_PLAY', 'utc': 'u', 'score': [1, 0], 'minute': 37}


def test_paginas_de_partido(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import partidos
    d = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    rows = [dict(h='GET', a='VCF', date='2026-12-06', utc='2026-12-06T20:00:00Z', p=[0.45, 0.30, 0.25], src='previa', result=[0, 3])]
    (tmp_path / 'partido').mkdir(); (tmp_path / 'partido' / 'viejo-partido.html').write_text('x')
    made = partidos.generate(d, str(tmp_path), 'https://simuliga.es/', rows)
    files = {p.name for p in (tmp_path / 'partido').iterdir()}
    assert 'viejo-partido.html' not in files and 'index.html' in files and 'getafe-valencia.html' in files
    assert len(made) == 1 + sum(1 for f in d['fixtures'] if f.get('when') and f.get('utc'))
    s = (tmp_path / 'partido' / 'getafe-valencia.html').read_text()
    assert 'era el Getafe (45 %) y no ganó' in s and 'https://simuliga.es/partido/getafe-valencia.html' in s


def test_vigilante_decide_cuando_publicar():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import datetime as dt
    import vigilante as v
    U = dt.timezone.utc
    ko = dt.datetime(2026, 12, 11, 20, 0, tzinfo=U)
    m = lambda st, sc=None: [{'h': 'ELC', 'a': 'SEV', 'status': st, 'utc': '2026-12-11T20:00:00Z', 'score': sc}]
    start = dt.datetime(2026, 12, 11, 12, 0, tzinfo=U)
    # por la tarde, sin partido: no publica y duerme hasta 10 min antes del inicio (máx. 1 h)
    r, sig, w = v.decide(m('TIMED'), dt.datetime(2026, 12, 11, 19, 20, tzinfo=U), None, None, set(), start, None)
    assert r is None and 1790 <= w <= 1800
    # a las 20:30 en juego: publica (primera vez) y consulta cada 3 minutos
    now = ko + dt.timedelta(minutes=30)
    r, sig2, w = v.decide(m('IN_PLAY', [0, 0]), now, sig, None, set(), start, None)
    assert r and w == v.POLL_LIVE
    # 3 minutos después, mismo marcador: aún no toca (máximo cada 5 min)
    r, _, _ = v.decide(m('IN_PLAY', [0, 0]), now + dt.timedelta(minutes=3), sig2, now, set(), start, None)
    assert r is None
    # gol: publica enseguida
    r, sig3, _ = v.decide(m('IN_PLAY', [1, 0]), now + dt.timedelta(minutes=3), sig2, now, set(), start, None)
    assert r == 'cambio de estado o marcador'
    # un partido que solo entra en el margen de fechas (aún sin empezar) no lanza nada
    otro = [{'h': 'MCF', 'a': 'BAR', 'status': 'TIMED', 'utc': '2026-12-12T17:30:00Z', 'score': None}]
    r, _, _ = v.decide(m('TIMED') + otro, dt.datetime(2026, 12, 11, 12, 0, tzinfo=U), sig, None, set(), start, None)
    assert r is None
    # datos con retraso (plan gratuito): 3 h después del inicio la API aún dice TIMED -> sigue mirando cada 3 min
    assert v.in_window(m('TIMED'), ko + dt.timedelta(hours=3)) and not v.in_window(m('TIMED'), ko + dt.timedelta(hours=7))
    assert not v.in_window(m('FINISHED', [2, 0]), ko + dt.timedelta(hours=3))
    # al arrancar el vigilante, un resultado que no está en data.json se simula
    r, _, _ = v.decide(m('FINISHED', [2, 0]), ko + dt.timedelta(hours=3), None, None, set(), start, None)
    assert r.startswith('resultados sin simular')
    # repaso diario a las 05:30 UTC si el turno empezó antes
    r, _, _ = v.decide([], dt.datetime(2026, 12, 12, 5, 31, tzinfo=U), [], None, set(), dt.datetime(2026, 12, 12, 1, 0, tzinfo=U), None)
    assert r == 'repaso diario'
    r, _, _ = v.decide([], dt.datetime(2026, 12, 12, 5, 31, tzinfo=U), [], None, set(), dt.datetime(2026, 12, 12, 1, 0, tzinfo=U), dt.date(2026, 12, 12))
    assert r is None


def test_vigilante_publicaciones_semanales():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import datetime as dt
    import vigilante as v
    U = dt.timezone.utc
    assert v.due_posts(dt.datetime(2026, 12, 15, 8, 10, tzinfo=U)) == ['titulo', 'descenso']   # martes (el lunes suele haber partido)
    assert v.due_posts(dt.datetime(2026, 12, 15, 8, 40, tzinfo=U)) == ['titulo', 'descenso', 'newsletter']  # y la newsletter
    assert v.due_posts(dt.datetime(2026, 12, 14, 8, 40, tzinfo=U)) == []                       # el lunes ya no
    assert v.due_posts(dt.datetime(2026, 12, 14, 10, 30, tzinfo=U), True) == ['hoy']            # lunes con partido
    assert v.due_posts(dt.datetime(2026, 12, 13, 10, 30, tzinfo=U), True) == ['hoy']            # domingo con partidos
    assert v.due_posts(dt.datetime(2026, 12, 11, 10, 30, tzinfo=U), True) == ['jornada']        # viernes: ya va la jornada
    assert v.due_posts(dt.datetime(2026, 12, 16, 10, 30, tzinfo=U), False) == ['miercoles']     # miércoles sin partido
    assert v.due_posts(dt.datetime(2026, 12, 16, 10, 30, tzinfo=U), True) == ['hoy']            # miércoles con partido
    assert v.due_posts(dt.datetime(2026, 12, 10, 10, 30, tzinfo=U), False) == ['clave']         # jueves sin partido
    assert v.due_posts(dt.datetime(2026, 12, 10, 10, 30, tzinfo=U), None) == []                 # sin saber si hay partido, nada
    assert v.due_posts(dt.datetime(2026, 12, 10, 9, 30, tzinfo=U), False) == []                # jueves, aún no es la hora
    assert v.due_posts(dt.datetime(2026, 12, 15, 12, 0, tzinfo=U)) == []                       # martes, ya pasado el margen
    assert v.due_posts(dt.datetime(2026, 12, 11, 9, 30, tzinfo=U)) == ['jornada']              # viernes
    assert v.due_posts(dt.datetime(2026, 12, 12, 9, 30, tzinfo=U)) == []                       # sábado
    assert v.next_post(dt.datetime(2026, 12, 10, 16, 0, tzinfo=U)) == dt.datetime(2026, 12, 11, 9, 7, tzinfo=U)
    assert v.next_post(dt.datetime(2026, 12, 11, 9, 30, tzinfo=U)) == dt.datetime(2026, 12, 11, 10, 7, tzinfo=U)
    m = [{'status': 'TIMED', 'utc': '2026-12-11T23:30:00Z'}]  # 00:30 del sábado en Madrid
    assert v.matches_today(m, dt.datetime(2026, 12, 12, 9, 0, tzinfo=U)) and not v.matches_today(m, dt.datetime(2026, 12, 11, 9, 0, tzinfo=U))


def test_cuantos_puntos_hacen_falta():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import build
    teams = [chr(65 + i) for i in range(8)]
    rem = [(h, a) for h in teams for a in teams if h != a]
    r = simulate_season(teams, [], rem, [score_matrix(1.3, 1.1, 0.0)] * len(rem), n_sims=4000, chunk=2000)
    c = r['cuts']
    assert c['n'].sum() == 4000 * 8 and c['safe'].sum() == 4000 * 5 and c['top4'].sum() == 4000 * 4
    u = build.umbrales(c, minimo=50)
    for k in ('salvarse', 'champions'):  # con más puntos, más fácil: la probabilidad no baja (salvo ruido)
        v = [x[1] for x in u[k]]
        assert v and all(b >= a - 0.05 for a, b in zip(v, v[1:])) and all(0.01 <= x <= 0.99 for x in v)


def test_resultado_que_la_api_vuelve_a_dar_como_no_terminado():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import datetime as dt
    import build
    now = dt.datetime(2026, 12, 15, 11, 0, tzinfo=dt.timezone.utc)
    ids = {v: k for k, v in build.ABBR.items()}
    m = lambda h, a, utc, st: dict(home=ids[h], away=ids[a], utc=utc, date=utc[:10], status=st)
    pending = [m('ESP', 'RCC', '2026-12-14T20:00:00Z', 'TIMED'),     # ya jugado y simulado: se conserva
               m('SEV', 'RAC', '2026-12-19T13:00:00Z', 'TIMED'),     # futuro: sigue pendiente
               m('GET', 'LEV', '2026-12-14T19:00:00Z', 'POSTPONED')]  # aplazado: sigue pendiente
    prev = [dict(h='ESP', a='RCC', hg=1, ag=1), dict(h='GET', a='LEV', hg=0, ag=0)]
    played, rest, kept = build.keep_known_results([], pending, prev, now)
    assert [(build.tid(x['home']), build.tid(x['away']), x['hg'], x['ag']) for x in kept] == [('ESP', 'RCC', 1, 1)]
    assert played == kept and len(rest) == 2
    assert build.keep_known_results([], pending, prev, dt.datetime(2026, 12, 14, 21, 0, tzinfo=dt.timezone.utc))[2] == []  # recién empezado: no


def test_posts_de_miercoles_y_jueves():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import datetime as dt
    import social
    U = dt.timezone.utc
    assert social.miercoles(dt.datetime(2026, 12, 16, 10, 7, tzinfo=U)) == 'puntos'
    assert social.miercoles(dt.datetime(2026, 12, 23, 10, 7, tzinfo=U)) == 'equipo'
    assert social.miercoles(dt.datetime(2026, 12, 30, 10, 7, tzinfo=U)) == 'puntos'
    pos = lambda k: [0.0] * k + [0.6, 0.3, 0.1] + [0.0] * (17 - k)
    d = {'names': {'GET': 'Getafe', 'LEV': 'Levante', 'RSO': 'Real Sociedad'}, 'n_sims': 100000,
         'umbrales': {'salvarse': [[36, 0.38], [37, 0.56], [38, 0.72], [39, 0.84], [40, 0.93]],
                      'champions': [[64, 0.39], [65, 0.4997], [66, 0.62], [69, 0.88], [70, 0.93]]},
         'teams': [dict(id='RSO', pts=25, p10=46, p90=61, title=0.0, top4=0.03, releg=0.004, pos=pos(5)),
                   dict(id='LEV', pts=13, p10=30, p90=45, title=0.0, top4=0.0, releg=0.38, pos=pos(14)),
                   dict(id='GET', pts=13, p10=29, p90=44, title=0.0, top4=0.0, releg=0.55, pos=pos(17))],
         'fixtures': [{'h': 'GET', 'a': 'LEV', 'utc': '2026-12-20T17:30:00Z', 'round': 17, 'p': [0.4, 0.29, 0.31]}],
         'stakes': [{'h': 'GET', 'a': 'LEV', 'key': [
             {'team': 'GET', 'metric': 'releg', 'v': [0.436, 0.582, 0.6672], 'swing': 0.2312},
             {'team': 'LEV', 'metric': 'releg', 'v': [0.4709, 0.3806, 0.2554], 'swing': 0.2155}]}]}
    url = 'https://simuliga.es/'
    for largo, corto, enlace in (social.post_puntos(d, url=url), social.post_equipo(d, url=url, team='RSO'),
                                 social.post_clave(d, dt.datetime(2026, 12, 17, 10, 7, tzinfo=U), url)):
        assert social.x_len(corto) <= 280 and len(corto) <= 300 and corto.endswith(enlace) and '/partido/' not in largo + corto
        assert 'pelea por la Champions' not in largo + corto
    largo, corto, _ = social.post_puntos(d, url=url)
    assert 'con 37 te salvas en el 56 %' in corto and 'con 40, los famosos 40 puntos, en el 93 %' in corto
    assert 'con 66 puntos, en el 62 %; con 70, en el 93 %' in corto
    assert 'Lo que les falta para llegar a 40: Levante, 27 puntos en 1 partido; Getafe, 27 en 1.' in largo
    largo, corto, enlace = social.post_equipo(d, url=url, team='RSO')
    assert corto.startswith('Equipo de la semana: la Real Sociedad, 1º con 25 puntos.') and enlace == url + 'equipo/real-sociedad.html'
    assert 'el 0 %' not in corto and 'menos del 1 %' in corto
    largo, corto, enlace = social.post_clave(d, dt.datetime(2026, 12, 17, 10, 7, tzinfo=U), url)
    assert corto.startswith('Partido clave de la jornada 17: Getafe – Levante (domingo, 18:30). Duelo directo por la permanencia.')
    assert 'El Getafe baja a Segunda en el 44 % de las simulaciones si gana, en el 58 % si empata y en el 67 % si pierde.' in corto
    assert enlace == url + 'quien-baja-a-segunda/'
    assert social.post_clave(d, dt.datetime(2026, 12, 10, 10, 7, tzinfo=U), url) is None  # aún no hay jornada a la vista


def test_anuncio_cabe_en_cada_red():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import social
    largo, corto, x, alt, link, png = social.post_anuncio('https://simuliga.es/')
    assert os.path.exists(os.path.join(ROOT, 'site', link.replace('https://simuliga.es/', ''), 'index.html'))
    assert len(largo) <= 1024 and link in largo  # pie de foto de Telegram
    assert len(corto) <= 300 and social.x_len(corto) <= 280 and corto.endswith(link)
    assert social.x_len(x) <= 280 and x.endswith(link)  # en X, el enlace al final: su vista previa hace de foto
    assert alt and png[:4] == b'\x89PNG' and len(png) < 1_000_000  # límite de Bluesky
    assert int.from_bytes(png[16:20], 'big') == 1080 and int.from_bytes(png[20:24], 'big') == 1350


def test_post_hoy_en_laliga():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import datetime as dt
    import social
    d = {'names': {'ELC': 'Elche', 'SEV': 'Sevilla', 'RSO': 'Real Sociedad', 'GET': 'Getafe'},
         'fixtures': [{'h': 'ELC', 'a': 'SEV', 'utc': '2026-12-11T20:00:00Z', 'p': [0.38, 0.26, 0.36]},
                      {'h': 'RSO', 'a': 'GET', 'utc': '2026-12-13T17:30:00Z', 'p': [0.51, 0.27, 0.22]}],
         'stakes': [{'h': 'ELC', 'a': 'SEV', 'key': [{'team': 'ELC', 'metric': 'releg', 'v': [0.34, 0.46, 0.51], 'swing': 0.17}]}]}
    t = social.hoy_text(d, dt.datetime(2026, 12, 11, 9, 0, tzinfo=dt.timezone.utc), 'https://x.io/')
    assert t.startswith('Hoy en LaLiga · viernes 11 de diciembre')
    assert '21:00 Elche – Sevilla: 38 % · 26 % · 36 %' in t and 'Getafe' not in t  # hora de Madrid, solo hoy
    assert 'el descenso del Elche. Baja en el 34 %' in t and t.endswith('https://x.io/quien-baja-a-segunda/')
    assert social.hoy_text(d, dt.datetime(2026, 12, 12, 9, 0, tzinfo=dt.timezone.utc)) is None
    # versión para Bluesky y X: cabe en X (enlace = 23), enlaza a la pregunta y nunca a /partido/
    c = social.hoy_corto(d, dt.datetime(2026, 12, 11, 9, 0, tzinfo=dt.timezone.utc), 'https://simuliga.es/')
    assert social.x_len(c) <= 280 and len(c) <= 300 and '/partido/' not in c
    assert 'el Elche baja a Segunda en el 34 % de las simulaciones si gana' in c and c.endswith('https://simuliga.es/quien-baja-a-segunda/')
    muchos = dict(d, fixtures=[dict(h='ELC', a='SEV', utc=f'2026-12-11T{h}:00:00Z', p=[0.38, 0.26, 0.36]) for h in range(10, 20)])
    c = social.hoy_corto(muchos, dt.datetime(2026, 12, 11, 9, 0, tzinfo=dt.timezone.utc), 'https://simuliga.es/')
    assert social.x_len(c) <= 280 and len(c) <= 300 and c.endswith('https://simuliga.es/quien-baja-a-segunda/')


def test_paginas_de_preguntas(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import temas
    d = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    (tmp_path / 'share').mkdir(); (tmp_path / 'share' / 'descenso.png').write_bytes(b'x')
    made = temas.generate(d, str(tmp_path), 'https://simuliga.es/')
    assert made == ['quien-gana-la-liga', 'quien-va-a-la-champions', 'quien-baja-a-segunda']
    lider = max(d['teams'], key=lambda t: t['title'])
    s = (tmp_path / 'quien-gana-la-liga' / 'index.html').read_text()
    assert lider['name'] in s.split('<p class="ans">')[1].split('</p>')[0]
    assert '<link rel="canonical" href="https://simuliga.es/quien-gana-la-liga/">' in s and '"@type": "FAQPage"' in s
    assert s.count('<svg class="cw"') == 1 and s.count('<svg class="cn"') == 1  # gráfico ancho y de móvil
    b = (tmp_path / 'quien-baja-a-segunda' / 'index.html').read_text()
    assert 'og:image" content="https://simuliga.es/share/descenso.png' in b and 'Bajan tres.' in b
    # los tres equipos con más opciones de bajar aparecen en la respuesta, unidos con «y»
    tres = sorted(d['teams'], key=lambda t: -t['releg'])[:3]
    ans = b.split('<p class="ans">')[1].split('</p>')[0]
    assert all(t['name'] in ans for t in tres) and f" y {temas.art(tres[2])} (" in ans
    assert temas.lista(['a']) == 'a' and temas.lista(['a', 'b', 'c']) == 'a, b y c'
    assert temas.corto(0.0004) == '<0,1 %' and temas.corto(0.9995) == '>99,9 %' and temas.corto(0.4316) == '43,2 %'


def test_newsletter_semanal():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import datetime as dt
    import newsletter
    d = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    rows = json.load(open(os.path.join(ROOT, 'site', 'predictions.json')))
    now = dt.datetime.fromisoformat(d['generated'].replace('Z', '+00:00'))
    subject, body = newsletter.build(d, rows, 'https://simuliga.es/', now)
    lider = max(d['teams'], key=lambda t: t['title'])
    assert lider['name'] in subject and '{{ unsubscribe }}' in body       # Brevo exige el enlace de baja
    assert 'https://simuliga.es/quien-baja-a-segunda/' in body and 'no recomendaciones de apuesta' in body
    assert body.count('<table') >= 4 and '<script' not in body


def test_pagina_de_privacidad(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import pages
    monkeypatch.setenv('RESPONSABLE', 'Ana Pérez')
    pages.privacidad(str(tmp_path), 'https://simuliga.es/')
    s = (tmp_path / 'privacidad' / 'index.html').read_text()
    assert '<link rel="canonical" href="https://simuliga.es/privacidad/">' in s
    assert 'Ana Pérez, responsable' in s and 'mailto:hola@simuliga.es' in s and 'Brevo' in s
    monkeypatch.delenv('RESPONSABLE')
    pages.privacidad(str(tmp_path), '')
    assert 'El editor de Simuliga' in (tmp_path / 'privacidad' / 'index.html').read_text()


def test_newsletter_no_envia_sin_suscriptores(monkeypatch):
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import newsletter
    for k, v in {'BREVO_API_KEY': 'x', 'BREVO_LIST_ID': '3', 'BREVO_SENDER_EMAIL': 'hola@simuliga.es'}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(sys, 'argv', ['newsletter.py'])
    for subs, esperado in ((0, ['/emailCampaigns?limit=20&sort=desc', '/contacts/lists/3']),
                           (5, ['/emailCampaigns?limit=20&sort=desc', '/contacts/lists/3', '/emailCampaigns', '/emailCampaigns/9/sendNow'])):
        llamadas = []
        def falso(path, key, payload=None, method='GET', subs=subs):
            llamadas.append(path)
            return {'campaigns': []} if 'limit' in path else {'uniqueSubscribers': subs} if 'lists' in path else {'id': 9}
        monkeypatch.setattr(newsletter, 'brevo', falso)
        newsletter.main()
        assert llamadas == esperado


def test_marcador_del_favorito():
    from engine import score_matrix, likely_score
    M = score_matrix(2.0286, 1.0287, -0.0338)  # Villarreal – Rayo, jornada 16: 60 % de victoria local
    i, j = np.unravel_index(M.argmax(), M.shape)
    assert (i, j) == (1, 1)            # el marcador exacto más probable de todos es el 1-1...
    assert likely_score(M) == (2, 1)   # ...pero el que se muestra cuadra con el favorito
    assert likely_score(score_matrix(0.9, 0.9, -0.03))[0] == likely_score(score_matrix(0.9, 0.9, -0.03))[1]  # favorito empate -> marcador de empate
    assert likely_score(score_matrix(0.8, 1.6, -0.03))[0] < likely_score(score_matrix(0.8, 1.6, -0.03))[1]


def test_directo_no_retrocede():
    import datetime as dt
    from live import sticky
    ahora = dt.datetime(2026, 12, 11, 21, 21, tzinfo=dt.timezone.utc)
    jugando = [dict(h='ELC', a='SEV', status='IN_PLAY', utc='2026-12-11T20:00:00Z', score=[0, 0]),
               dict(h='LEV', a='ALA', status='TIMED', utc='2026-12-12T13:00:00Z', score=None)]
    vuelve = [dict(h='ELC', a='SEV', status='TIMED', utc='2026-12-11T20:00:00Z', score=None),
              dict(h='LEV', a='ALA', status='TIMED', utc='2026-12-12T13:00:00Z', score=None)]
    assert sticky(vuelve, jugando, ahora) == jugando                       # no vuelve a «pendiente»
    sin_marcador = [dict(jugando[0], score=None), jugando[1]]
    assert sticky(sin_marcador, jugando, ahora)[0]['score'] == [0, 0]       # conserva el último marcador
    final = [dict(jugando[0], status='FINISHED', score=[1, 0]), jugando[1]]
    assert sticky(final, jugando, ahora)[0]['status'] == 'FINISHED'         # avanzar sí se puede
    assert sticky(jugando, final, ahora)[0]['status'] == 'FINISHED'         # y un final no se deshace
    aplazado = [dict(jugando[0], utc='2026-12-12T20:00:00Z', status='TIMED', score=None), jugando[1]]
    assert sticky(aplazado, jugando, ahora)[0]['status'] == 'TIMED'         # si lo mueven al futuro, se respeta


def test_xg_actual_combina_fuentes(tmp_path, monkeypatch):
    import sources
    os.makedirs(tmp_path / 'xg')
    cab = 'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,HxG,AxG,home_xg,away_xg\n'
    # Understat (el CSV de siempre) solo tiene el primer partido; football-data.co.uk tiene los dos
    (tmp_path / 'xg' / '2026-2027.csv').write_text(cab + 'SP1,15/08/2026,Barcelona,Getafe,2,0,1.8,0.4,2.0,0.5\n')
    (tmp_path / 'xg' / 'fd-2026-2027.csv').write_text(cab + 'SP1,15/08/2026,Barcelona,Getafe,2,0,1.8,0.4,,\n'
                                                            'SP1,07/12/2026,Sevilla,Malaga,6,1,2.34,0.38,,\n')
    monkeypatch.setattr(sources, 'DATA', str(tmp_path))
    xg = sources.current_xg('2026-27', refresh=False)
    assert xg[('Barcelona', 'Getafe')] == (2.0, 0.5)                         # manda Understat
    assert xg[('Sevilla', 'Málaga')] == (round(2.34 * 1.11, 3), round(0.38 * 1.11, 3))  # hueco cubierto y reescalado


def test_cronica_de_cada_partido():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import cronica
    names = {'BET': 'Betis', 'RAC': 'Racing', 'RSO': 'Real Sociedad', 'GET': 'Getafe', 'RCC': 'Celta', 'ALA': 'Alavés', 'BAR': 'Barcelona', 'MCF': 'Málaga'}
    after = {'BET': (0, 0.50, 0), 'RAC': (0, 0, 0.14), 'RSO': (0, 0.02, 0.01), 'GET': (0, 0, 0.52), 'RCC': (0, 0.01, 0.03),
             'ALA': (0, 0, 0.04), 'BAR': (0.94, 1, 0), 'MCF': (0, 0, 0.999)}
    before = {'BET': (0, 0.58, 0), 'RAC': (0, 0, 0.18), 'RSO': (0, 0.02, 0.01), 'GET': (0, 0, 0.44), 'RCC': (0, 0.01, 0.03),
              'ALA': (0, 0, 0.04), 'BAR': (0.926, 1, 0), 'MCF': (0, 0, 0.997)}
    d = {'names': names, 'teams': [dict(id=t, title=v[0], top4=v[1], releg=v[2]) for t, v in after.items()],
         'changes': {'before': {t: dict(title=v[0], top4=v[1], releg=v[2]) for t, v in before.items()}, 'deltas': []}}
    f = lambda h, a, hg, ag: cronica.frase(d, dict(h=h, a=a, hg=hg, ag=ag, date='2026-12-13'))
    t = f('BET', 'RAC', 1, 1)
    assert t.startswith('El Betis no pasa del empate ante el Racing (1-1) y se le complica entrar en la Champions')
    assert 'El Racing respira un poco: su riesgo de descenso baja del 18 % al 14 %.' in t and len(t) <= 280
    t = f('RSO', 'GET', 1, 0)
    assert t.startswith('El Getafe') and 'ante la Real Sociedad (1-0)' in t and 'se le complica la permanencia' in t
    assert 'apenas mueve' in f('RCC', 'ALA', 1, 1)
    t = f('MCF', 'BAR', 0, 3)
    assert t.startswith('El Barça') and 'campo del Málaga (0-3)' in t and 'Para el Málaga es casi una condena' in t
    assert f('BET', 'RAC', 1, 1) == f('BET', 'RAC', 1, 1)  # el mismo texto si se vuelve a generar


def test_publicar_en_x():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import social
    # ejemplo oficial de firma OAuth 1.0a de la documentación de X («Creating a signature»)
    h = social.oauth1('POST', 'https://api.twitter.com/1.1/statuses/update.json', 'xvz1evFS4wEEPTGEFPHBog', 'kAcSOqF21Fu85e7zjz7ZN2U4ZRhfV3WpwPAoE3Z7kBw',
                      '370773112-GmHxMAgYyLbNEtIKZeRNFsMKPR9EyMZeS9weJAEb', 'LswwdoUaIvS8ltyTt5jkRh4J50vUPVVHtR2YPi5kE',
                      params={'status': 'Hello Ladies + Gentlemen, a signed OAuth request!', 'include_entities': 'true'},
                      nonce='kYjzVBB8Y0ZFabxSWbWovY3uYSQ2pTgmZeNu2VS4cg', stamp=1318622958)
    assert 'oauth_signature="hCtSmYh%2BiHYCEqBWrE7C7hYmtUk%3D"' in h
    assert len(social.x_fit('\n'.join(['a' * 100] * 5))) <= 280 and len(social.x_fit('b' * 400)) == 280
    os.environ.pop('X_API_KEY', None)
    assert not social.red('x')  # sin claves no se publica en X


def test_redes_no_cuentan_cambios_arrastrados():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import avisos
    d = {'generated': '2026-12-13T15:04:00+00:00', 'names': {'BET': 'Betis', 'RAC': 'Racing'},
         'changes': {'nuevos': False, 'results': [dict(h='BET', a='RAC', hg=1, ag=1, date='2026-12-12')],
                     'deltas': [dict(team='BET', metric='top4', before=0.58, after=0.50, d=-0.08)]}}
    t, n = avisos.compose(d, 0.05, set())
    assert t is None and len(n) == 1  # se marca como avisado, sin publicar
    d['changes']['nuevos'] = True
    assert avisos.compose(d, 0.05, set())[0]


def test_cronica_tono_segun_nivel():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import cronica
    d = {'names': {'ATM': 'Atlético', 'VCF': 'Valencia'},
         'teams': [dict(id='ATM', title=0.001, top4=0.96, releg=0), dict(id='VCF', title=0, top4=0.001, releg=0.062)],
         'changes': {'before': {'ATM': dict(title=0.002, top4=0.971, releg=0), 'VCF': dict(title=0, top4=0.0015, releg=0.071)}, 'deltas': []}}
    t = cronica.frase(d, dict(h='ATM', a='VCF', hg=2, ag=2, date='2026-12-13'))
    # con un 96 % de Champions, perder un punto no «complica» nada
    assert 'aunque sigue con la plaza de Champions muy bien encarrilada' in t and 'complica' not in t
    assert 'pelea por la Champions' not in t and 'se clasifica en el 96 %' in t


def test_cronica_enlaza_a_su_pregunta():
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import cronica
    d = {'names': {'RSO': 'Real Sociedad', 'GET': 'Getafe'},
         'teams': [dict(id='RSO', title=0, top4=0.01, releg=0.01), dict(id='GET', title=0, top4=0, releg=0.54)],
         'changes': {'before': {'RSO': dict(title=0, top4=0.01, releg=0.01), 'GET': dict(title=0, top4=0, releg=0.49)}, 'deltas': []}}
    # la imagen de /partido/ enseña pronósticos de antes del partido: se enlaza a la pregunta del protagonista
    assert cronica.enlace(d, dict(h='RSO', a='GET', hg=2, ag=0, date='2026-12-13')) == 'quien-baja-a-segunda/'


def test_enlaces_internos_sin_index_html(tmp_path):
    # Las páginas declaran como canónica la dirección limpia (/, /partido/, /equipo/). Si los enlaces
    # apuntan a «index.html», Google encuentra copias y avisa de «Página alternativa con etiqueta canónica».
    import re
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import pages, partidos, temas
    d = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    rows = json.load(open(os.path.join(ROOT, 'site', 'predictions.json')))
    pages.generate(d, str(tmp_path), 'https://simuliga.es/')
    pages.privacidad(str(tmp_path), 'https://simuliga.es/')
    partidos.generate(d, str(tmp_path), 'https://simuliga.es/', rows)
    temas.generate(d, str(tmp_path), 'https://simuliga.es/')
    htmls = list(tmp_path.rglob("*.html")) + [tmp_path.__class__(ROOT) / "site" / "index.html"]
    assert len(htmls) > 25
    for p in htmls:
        malos = re.findall(r'href="[^"]*index\.html[^"]*"', p.read_text(encoding='utf-8'))
        assert not malos, (p.name, malos[:3])
    s = (tmp_path / 'equipo' / 'getafe.html').read_text()
    assert 'href="../"' in s and 'href="../partido/"' in s and 'href="../equipo/"' in s


def test_lo_que_se_movio_cuenta_todo_el_dia():
    # «Lo que se movió» enseña todos los partidos del día y lo que se movió desde antes del primero,
    # aunque cada actualización traiga solo uno (changes.deltas sigue siendo el de la última, para las crónicas)
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import build
    ids = {v: k for k, v in build.ABBR.items()}
    m = lambda h, a, date, hg=1, ag=0: dict(home=ids[h], away=ids[a], date=date, utc=date + 'T20:00:00Z', hg=hg, ag=ag)
    est = lambda v: {'SEV': dict(title=0.0, top4=v, releg=0.01), 'RAC': dict(title=0.0, top4=0.01, releg=0.2)}
    ayer = [m('BAR', 'RMA', '2026-12-18')]
    # primera actualización del día: la referencia es el data.json anterior
    prev = dict(played=[dict(h='BAR', a='RMA', hg=1, ag=0)], teams=[dict(id=t, **v) for t, v in est(0.05).items()])
    d1 = build.cambios_dia(ayer + [m('SEV', 'RAC', '2026-12-19', 4, 0)], est(0.07), prev)
    assert d1['fecha'] == '2026-12-19' and d1['n0'] == 1 and [r['h'] for r in d1['results']] == ['SEV']
    assert d1['deltas'][0] == dict(team='SEV', metric='top4', before=0.05, after=0.07, d=0.02)
    # segunda actualización del mismo día: guarda la referencia de antes del primer partido y suma los dos
    prev2 = dict(played=[{}, {}], teams=[], changes=dict(dia=d1))
    d2 = build.cambios_dia(ayer + [m('SEV', 'RAC', '2026-12-19'), m('VCF', 'ESP', '2026-12-19')], est(0.09), prev2)
    assert [r['h'] for r in d2['results']] == ['SEV', 'VCF'] and d2['deltas'][0]['before'] == 0.05 and d2['deltas'][0]['d'] == 0.04
    # sin referencia guardada (primera vez con este cambio): el punto de la evolución con los partidos de antes
    evo = [dict(date='2026-12-18', played=1, **{k: {t: v[k] for t, v in est(0.06).items()} for k in build.METRICS})]
    d3 = build.cambios_dia(ayer + [m('SEV', 'RAC', '2026-12-19'), m('VCF', 'ESP', '2026-12-19')], est(0.09), dict(played=[{}, {}], evolution=evo))
    assert d3['deltas'][0]['before'] == 0.06 and len(d3['results']) == 2
    # sin ninguna referencia: None (la web enseña lo de la última actualización, como antes)
    assert build.cambios_dia(ayer + [m('SEV', 'RAC', '2026-12-19')], est(0.09), dict(played=[{}, {}, {}])) is None


def test_sitemap_con_fechas_reales(tmp_path):
    # <lastmod> solo cambia cuando cambia la página. Si todas dicen «ahora» en cada ejecución (cada 5 minutos),
    # Google deja de fiarse del sitemap y tarda más en rastrear las páginas nuevas.
    import re, shutil, time
    site = tmp_path / 'site'
    for d in ('equipo', 'partido'):
        (site / d).mkdir(parents=True)
        (site / d / 'index.html').write_text(f'<html><body>{d}<!--newsletter--></body></html>', encoding='utf-8')
    (site / 'equipo' / 'getafe.html').write_text('<html><body>Getafe<!--newsletter--></body></html>', encoding='utf-8')
    (site / 'partido' / 'getafe-levante.html').write_text('<html><body>Getafe-Levante</body></html>', encoding='utf-8')
    shutil.copy(os.path.join(ROOT, 'site', 'index.html'), site / 'index.html')
    (site / 'data.json').write_text('{"updated": "2026-12-20"}', encoding='utf-8')
    env = dict(os.environ, SITE_DIR=str(site), SITE_URL='https://simuliga.es/', CF_BEACON='0123456789abcdef0123456789abcdef',
               NEWSLETTER_URL='https://ejemplo.es/alta')
    run = lambda: subprocess.run([sys.executable, os.path.join(ROOT, 'pipeline', 'seo.py')], env=env, check=True, capture_output=True)
    fechas = lambda: dict(re.findall(r'<loc>https://simuliga\.es/([^<]*)</loc><lastmod>([^<]+)</lastmod>', (site / 'sitemap.xml').read_text()))
    run(); f1 = fechas()
    assert set(f1) == {'', 'equipo/', 'equipo/getafe.html', 'partido/', 'partido/getafe-levante.html'}
    assert all(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00', v) for v in f1.values())
    assert 'nlbox' in (site / 'equipo' / 'getafe.html').read_text()  # el contador y la newsletter no cuentan como cambio
    time.sleep(1.1); run()
    assert fechas() == f1
    (site / 'equipo' / 'getafe.html').write_text('<html><body>Getafe, con datos nuevos<!--newsletter--></body></html>', encoding='utf-8')
    (site / 'data.json').write_text('{"updated": "2026-12-21"}', encoding='utf-8')
    time.sleep(1.1); run(); f2 = fechas()
    assert {u for u in f1 if f1[u] != f2[u]} == {'', 'equipo/getafe.html'}  # la portada cambia con los datos


def test_portada_enlaza_a_cada_equipo(tmp_path):
    # La portada es la página que más visita Google: su pie enlaza a las 20 páginas de equipo para que no se
    # queden en «Descubierta: actualmente sin indexar». Lo pone seo.py al publicar.
    import re, shutil
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import pages
    d = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    site = tmp_path / 'site'; site.mkdir()
    pages.generate(d, str(site), 'https://simuliga.es/')
    for f in ('index.html', 'data.json'):
        shutil.copy(os.path.join(ROOT, 'site', f), site / f)
    env = dict(os.environ, SITE_DIR=str(site), SITE_URL='https://simuliga.es/')
    for _ in range(2):  # dos veces: no se duplica
        subprocess.run([sys.executable, os.path.join(ROOT, 'pipeline', 'seo.py')], env=env, check=True, capture_output=True)
    s = (site / 'index.html').read_text(encoding='utf-8')
    assert s.count('aria-label="Equipos"') == 1
    enlaces = re.findall(r'href="(equipo/[a-z-]+\.html)"', s)
    assert len(enlaces) == len(set(enlaces)) == 20
    assert all((site / e).exists() for e in enlaces)
    assert 'Real&nbsp;Madrid</a>' in s


def test_compartir_en_x(tmp_path):
    # Las páginas de equipo llevan «Compartir en X» con el post ya escrito, el enlace a esa página y «vía @simuliga_es»
    # (así cada post compartido trae visitas a la cuenta), y cabe en un post. Solo ahí (y en «Tu equipo» y «Juega tú»
    # de la portada): decisión del 20/12, para no cargar la web.
    import re, urllib.parse
    sys.path.insert(0, os.path.join(ROOT, 'pipeline'))
    import pages, temas, cronica
    d = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    pages.generate(d, str(tmp_path), 'https://simuliga.es/')
    temas.generate(d, str(tmp_path), 'https://simuliga.es/')
    lider = d['teams'][0]
    s = (tmp_path / 'equipo' / f"{pages.slug(lider['name'])}.html").read_text(encoding='utf-8')
    assert s.count('class="xb"') == 1 and '<!--compartir-->' not in s
    q = urllib.parse.parse_qs(urllib.parse.urlparse(re.search(r'href="(https://x\.com/intent/tweet\?[^"]+)"', s).group(1).replace('&amp;', '&')).query)
    assert q['via'] == ['simuliga_es'] and len(q['text'][0]) <= 200  # + enlace (23) + «via @simuliga_es» < 280
    assert q['related'] == ['simuliga_es']  # tras publicar, X propone seguir a la cuenta
    assert q['url'] == [f"https://simuliga.es/equipo/{pages.slug(lider['name'])}.html"] and q['text'][0].startswith(lider['name'] + ':')
    for f in ('equipo/index.html', 'quien-gana-la-liga/index.html'):  # ni el listado ni las preguntas
        assert 'class="xb"' not in (tmp_path / f).read_text(encoding='utf-8')
    portada = open(os.path.join(ROOT, 'site', 'index.html'), encoding='utf-8').read()
    assert portada.count('class="xb"') == 2  # «Tu equipo» y «Juega tú»
    assert 'x.com/intent/follow?screen_name=simuliga_es' in portada  # el botón de X sigue a la cuenta con un clic
    assert pages.recorta('a' * 300).endswith('…') and len(pages.recorta('a' * 300)) == 200
    assert pages.recorta('Uno dos. ' * 30) == ('Uno dos. ' * 22).strip()  # corta por la última frase entera
    # la crónica de X lleva la imagen de la pregunta que protagoniza el partido (en X no va el enlace)
    assert cronica.IMAGEN == {'quien-gana-la-liga/': 'titulo.png', 'quien-va-a-la-champions/': 'champions.png',
                              'quien-baja-a-segunda/': 'descenso.png'}


def test_titulo_de_la_portada_para_google(tmp_path):
    # Google enseña la portada para «simulador de laliga» muy abajo porque el título no lo decía (Search Console, 22/12).
    # El título lleva la temporada de data.json, título y descripción no se cortan, y hay datos estructurados válidos.
    import re, shutil
    site = tmp_path / 'site'; site.mkdir()
    shutil.copy(os.path.join(ROOT, 'site', 'index.html'), site / 'index.html')
    (site / 'data.json').write_text(json.dumps({'season': '2031-32', 'names': {}}), encoding='utf-8')
    env = dict(os.environ, SITE_DIR=str(site), SITE_URL='https://simuliga.es/')
    subprocess.run([sys.executable, os.path.join(ROOT, 'pipeline', 'seo.py')], env=env, check=True, capture_output=True)
    s = (site / 'index.html').read_text(encoding='utf-8')
    titulo = re.search(r'<title>([^<]*)</title>', s).group(1)
    assert titulo == 'Simulador de LaLiga 2031-32 y probabilidades | Simuliga' and len(titulo) <= 60
    assert re.findall(r'<h1[^>]*>([^<]*)</h1>', s) == ['Simulador de LaLiga 2031-32']  # el titular dice lo mismo
    assert 110 <= len(re.search(r'<meta name="description" content="([^"]*)"', s).group(1)) <= 160
    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', s, re.S).group(1))
    assert ld['@type'] == 'WebSite' and ld['name'] == 'Simuliga' and ld['url'] == 'https://simuliga.es/'


def test_portada_lleva_las_cifras_en_el_html(tmp_path):
    # ChatGPT y otras IA leen la portada sin ejecutar JavaScript: la tabla, el titular y la fecha van ya en el HTML.
    import re, shutil
    d = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    site = tmp_path / 'site'; site.mkdir()
    for f in ('index.html', 'data.json'):
        shutil.copy(os.path.join(ROOT, 'site', f), site / f)
    env = dict(os.environ, SITE_DIR=str(site), SITE_URL='https://simuliga.es/')
    vistas = []
    for _ in range(2):  # dos veces: no se duplica
        subprocess.run([sys.executable, os.path.join(ROOT, 'pipeline', 'seo.py')], env=env, check=True, capture_output=True)
        vistas.append((site / 'index.html').read_text(encoding='utf-8'))
    assert vistas[0] == vistas[1]
    s = vistas[1]
    filas = re.findall(r'<tr>.*?</tr>', re.search(r'<tbody id="tb">(.*?)</tbody>', s, re.S).group(1), re.S)
    assert len(filas) == 20
    columnas = len(re.findall(r'<th\b', re.search(r'<thead>(.*?)</thead><tbody id="tb">', s, re.S).group(1)))
    for t, f in zip(d['teams'], filas):
        assert t['name'] in f and f'<td class="num">{t["pts"]}</td>' in f and len(re.findall(r'<td\b', f)) == columnas
    lider = max(d['teams'], key=lambda t: t['title'])
    assert f'gana la Liga en {int(100 * lider["title"] + .5)} de cada 100' in re.search(r'id="lead">([^<]*)', s).group(1)
    assert f'{d["matches_played"]} partidos jugados, {d["matches_left"]} por jugar · 100.000 simulaciones' in re.search(r'id="meta">([^<]*)', s).group(1)


def test_temporada_desde_cero(tmp_path):
    # «Tu temporada»: calendario completo, ascendidos con el nivel de los más flojos y el navegador da lo mismo que Python.
    import temporada, sources
    path = os.path.join(ROOT, 'site', 'temporada.json')
    T = json.load(open(path, encoding='utf-8'))
    ms = [m for j in T['rounds'] for m in j]
    ids = [t['id'] for t in T['teams']]
    assert len(T['rounds']) == 38 and all(len(j) == 10 and len({t for m in j for t in m[:2]}) == 20 for j in T['rounds'])
    assert len({(m[0], m[1]) for m in ms}) == 380 and all(sum(m[0] == t for m in ms) == 19 for t in ids)
    code = f"""
globalThis.self = globalThis; self.LigaSim = require({json.dumps(os.path.join(ROOT, 'site', 'sim.js'))}); require({json.dumps(os.path.join(ROOT, 'site', 'tu-temporada', 'calculo.js'))});
const T = require({json.dumps(path)}), h = T.rounds.map(j => j.map(() => [1, 0]));
const cero = self.calculaTemporada(T, [], 10000, 3), fin = self.calculaTemporada(T, h, 10000, 3);
console.log(JSON.stringify([cero, fin]));
"""
    cero, fin = json.loads(subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout)
    r = simulate_season(ids, [], [(m[0], m[1]) for m in ms], [score_matrix(m[2], m[3], T['rho']) for m in ms], n_sims=10000, seed=5)
    for i, t in enumerate(ids):
        d = r['pos_dist'][i]
        for k, v in (('title', d[0]), ('top4', d[:4].sum()), ('releg', d[17:].sum())):
            assert abs(cero[t][k] - v) < 0.03, (t, k, cero[t][k], v)
        assert abs(cero[t]['xpts'] - r['exp_pts'][i]) < 0.6
        assert abs(fin[t]['xpts'] - 57) < 1e-9 and max(fin[t]['pos']) == 1  # sin partidos por jugar, el puesto es fijo
    peores = sorted(ids, key=lambda t: cero[t]['xpts'])[:3]
    assert sorted(peores) == T['promoted']  # sin datos suyos en Primera, parten como los más flojos

    # solo se vuelve a escribir si cambia la temporada o el calendario, y nunca con un calendario a medias
    cal = [(int(x['round'].split()[-1]), sources.canon(x['team1']), sources.canon(x['team2']))
           for x in json.load(open(os.path.join(ROOT, 'data', 'es1_2026-27.json')))['matches']]
    (tmp_path / 'temporada.json').write_text(json.dumps(T))
    assert temporada.generate(cal, [], '2026-27', '2026-08-15', str(tmp_path)) is False
    assert temporada.generate(cal[:-1], [], '2027-28', '2027-08-15', str(tmp_path)) is False
    assert temporada.generate([(None, h, a) for _, h, a in cal], [], '2027-28', '2027-08-15', str(tmp_path)) is False
    assert json.loads((tmp_path / 'temporada.json').read_text()) == T


def test_temporada_tipica():
    # Los partidos que se dejan en blanco salen de una temporada normal: nada de Barça hundido o Betis campeón por azar.
    code = f"""
globalThis.self = globalThis; self.LigaSim = require({json.dumps(os.path.join(ROOT, 'site', 'sim.js'))}); require({json.dumps(os.path.join(ROOT, 'site', 'tu-temporada', 'calculo.js'))});
const T = require({json.dumps(os.path.join(ROOT, 'site', 'temporada.json'))}), out = [];
for (let s = 1; s <= 60; s++) out.push(self.temporadaTipica(T, s, 1000));
console.log(JSON.stringify([out, self.temporadaTipica(T, 7, 1000), self.calculaTemporada(T, [], 10000, 3)]));
"""
    out, otra, cifras = json.loads(subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout)
    T = json.load(open(os.path.join(ROOT, 'site', 'temporada.json'), encoding='utf-8'))
    ids = [t['id'] for t in T['teams']]
    assert otra == out[6] and len({json.dumps(x) for x in out}) == 60  # misma semilla, misma temporada; otra semilla, otra
    suma, empates = dict.fromkeys(ids, 0), 0
    for temp in out:
        assert len(temp) == 38 and all(len(j) == 10 and all(0 <= g <= 9 for m in j for g in m) for j in temp)
        pts = dict.fromkeys(ids, 0)
        for r, (cal, res) in enumerate(zip(T['rounds'], temp)):
            for m, (x, y) in zip(cal, res):
                empates += x == y
                pts[m[0]] += 3 if x > y else x == y
                pts[m[1]] += 3 if y > x else x == y
            if r == 9:  # a las diez jornadas ya no hay disparates
                assert sum(v > pts['BAR'] for v in pts.values()) < 10
        orden = sorted(ids, key=lambda t: -pts[t])
        fuertes = sorted(ids, key=lambda t: -cifras[t]['xpts'])
        assert set(fuertes[:2]) <= set(orden[:5]) and orden[0] in fuertes[:4], orden
        for t in ids:
            suma[t] += pts[t] / 60
    assert 0.20 < empates / (60 * 380) < 0.28  # los resultados sueltos siguen siendo los del modelo
    assert all(abs(suma[t] - cifras[t]['xpts']) < 3 for t in ids)


def test_temporada_desde_cero_en_el_sitemap(tmp_path):
    import shutil
    site = tmp_path / 'site'; (site / 'tu-temporada').mkdir(parents=True)
    for f in ('index.html', 'temporada.json', 'tu-temporada/index.html', 'tu-temporada/calculo.js'):
        shutil.copy(os.path.join(ROOT, 'site', *f.split('/')), site / f)
    (site / 'data.json').write_text('{"season": "2027-28"}', encoding='utf-8')
    subprocess.run([sys.executable, os.path.join(ROOT, 'pipeline', 'seo.py')], check=True, capture_output=True,
                   env=dict(os.environ, SITE_DIR=str(site), SITE_URL='https://simuliga.es/'))
    assert '<loc>https://simuliga.es/tu-temporada/</loc>' in (site / 'sitemap.xml').read_text()
    assert '<title>Juega LaLiga 2027-28 desde cero' in (site / 'tu-temporada' / 'index.html').read_text(encoding='utf-8')
    portada = (site / 'index.html').read_text(encoding='utf-8')
    assert 'href="tu-temporada/"' in portada and 'id="ysel"' in portada
    # con un tope de un carácter no se podía cambiar el 0 que se pone solo al visitante (23/12/2026)
    assert 'maxlength' not in (site / 'tu-temporada' / 'index.html').read_text(encoding='utf-8')
