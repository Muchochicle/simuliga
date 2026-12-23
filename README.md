# Simuliga

**La web: [simuliga.es](https://simuliga.es/)**

Web en directo que juega el resto de LaLiga 100.000 veces con un modelo de goles y goles esperados (xG). Publica la probabilidad de cada equipo de ser campeón, entrar en el top 4 o descender. Durante la jornada marca los partidos que se están jugando, enseña lo que está en juego con cada resultado y vuelve a simular la temporada en cuanto termina cada partido.

Páginas principales: [¿Quién gana la Liga?](https://simuliga.es/quien-gana-la-liga/) · [¿Quién va a la Champions?](https://simuliga.es/quien-va-a-la-champions/) · [¿Quién baja a Segunda?](https://simuliga.es/quien-baja-a-segunda/) · [Pronósticos de cada partido](https://simuliga.es/partido/) · [Probabilidades por equipo](https://simuliga.es/equipo/)

## Qué la diferencia

- **En directo**: estado y marcador de cada partido. Mientras se juega, las cifras oficiales quedan congeladas, pero la web calcula con el marcador y el minuto quién gana el partido y cómo quedaría la Liga si sigue así. Al acabar, se recalcula todo.
- **Lo que está en juego**: antes de cada partido se calcula cómo quedaría la Liga si gana el local, si hay empate o si gana el visitante. Durante el partido se resalta el escenario del marcador actual.
- **Lo que cambió**: tras cada resultado, la web enseña qué probabilidades se han movido más.
- **¿Y si…?**: cualquiera puede fijar resultados y volver a jugar la Liga en su navegador. Con el desplegable se elige un equipo y salen todos los partidos que le quedan.
- **Desde cero** (`site/tu-temporada/`): se elige equipo y se juega la temporada desde la jornada 1, poniendo solo los resultados de ese equipo o los de todos (lo que se deja en blanco sale de una temporada normal: la que más se acerca a lo que el modelo espera de cada equipo, entre 1.000 jugadas enteras). Tras cada jornada el navegador simula 10.000 veces lo que falta. El nivel de los equipos es el que daba el modelo antes de la jornada 1 y no cambia con los resultados que se ponen. La partida se guarda en el dispositivo.
- **Tu equipo**: cada club tiene su vista (`#equipo-bet`, `#equipo-rma`…) con su distribución de puestos, su evolución, el calendario que le queda y su dificultad.
- **Para compartir**: con cada actualización se generan cuatro imágenes verticales para redes, un texto para cada una y un resumen para la newsletter (`site/share/`).
- **Transparencia**: la web publica su fiabilidad frente a las casas de apuestas, incluidos sus fallos, y un registro de cómo va acertando esta temporada (`site/predictions.json`): cada pronóstico se guarda antes del partido.
- **Para buscadores**: una página estática por equipo (`site/equipo/getafe.html`…) y otra por partido (`site/partido/elche-sevilla.html`): antes del partido, el pronóstico, los marcadores más probables y lo que se juega cada equipo; después, el resultado junto a lo que decía el modelo. Y tres páginas que responden a lo que más se busca: «¿Quién gana la Liga?», «¿Quién va a la Champions?» y «¿Quién baja a Segunda?» (`site/quien-gana-la-liga/`…), con la cifra del día en la primera línea, la tabla, la evolución de la temporada y preguntas frecuentes. Las publicaciones en redes enlazan a la página de su tema. Todas van en el `sitemap.xml`.
- **Escenarios para compartir**: cada «¿Y si…?» tiene su enlace (`#ysi-rmabar1-mcfbarx`).
- **Widget**: tarjeta para incrustar en otras webs (`widget.html#titulo`, `#descenso` o `#equipo-bet`); en «Para compartir» se genera el código.
- **Privacidad**: sin cookies y sin servicios de terceros. La tipografía se sirve desde la propia web.

## Qué hay dentro

```
pipeline/engine.py     Modelo Dixon-Coles con goles + xG y simulación con los desempates del reglamento
pipeline/sources.py    Datos: historia con xG y cuotas, resultados de football-data.org, xG de la temporada
pipeline/build.py      Reajusta el modelo, simula 100.000 temporadas, calcula lo que está en juego -> site/data.json
pipeline/live.py       Estado de los partidos de hoy -> site/live.json (cada 5 minutos)
pipeline/backtest.py   Prueba de fiabilidad -> site/backtest.json
pipeline/share.py      Imágenes y textos para redes -> site/share/ (lo llama build.py)
pipeline/pages.py      Páginas estáticas por equipo -> site/equipo/ (lo llama build.py)
pipeline/partidos.py   Páginas estáticas por partido -> site/partido/ (lo llama build.py)
pipeline/temas.py      Páginas «¿Quién gana / va a la Champions / baja?» -> site/quien-*/ (lo llama build.py)
pipeline/temporada.py  Calendario completo y nivel de cada equipo antes de la jornada 1 -> site/temporada.json (lo llama build.py)
pipeline/newsletter.py Correo semanal con Brevo (lo lanza el vigilante los martes)
pipeline/ledger.py     Registro de pronósticos; --backfill reconstruye los partidos ya jugados
pipeline/social.py     Publica una imagen o un texto (la previa del día, el miércoles y el jueves) en Telegram, Bluesky y/o X (si hay secretos)
pipeline/cronica.py    Tras cada partido, en Bluesky y X: el resultado y lo que cambia para los dos equipos
pipeline/avisos.py     Aviso en Telegram cuando un resultado mueve mucho una probabilidad
pipeline/vigilante.py  Hace de reloj: mira los partidos cada 3 minutos y lanza el directo cuando cambia algo
worker/                Directo al minuto en Cloudflare Workers (opcional; instrucciones en worker/LEEME.md)
site/widget.html       Tarjeta para incrustar en otras webs
docs/legal/            Borradores de aviso legal, privacidad y cookies
pipeline/seo.py        robots.txt, sitemap.xml y vista previa con la dirección real (lo llama el flujo)
pipeline/fonts/        Tipografías Archivo e Inter (licencia OFL) para las imágenes
tests/                 Pruebas: reglamento de desempates en Python y JavaScript, coherencia del motor
docs/PLAN.md           Plan de lanzamiento, contenidos, costes, ingresos y lista legal
docs/LANZAMIENTO.md    Textos listos para las redes, respuestas a críticas, guion de vídeo y primera newsletter
scripts/poner-en-marcha.sh  Sube el proyecto a GitHub y activa la web de una vez
site/index.html        La web (sin dependencias)
site/tu-temporada/     LaLiga desde cero: la página y su cálculo en segundo plano
site/sim.js            El mismo motor en JavaScript (¿Y si…? y demo del directo)
.github/workflows/directo.yml   La automatización
.github/workflows/pruebas.yml   Ejecuta las pruebas cada vez que cambia el código
.github/workflows/redes.yml     Publica en redes lo que le pide el vigilante (calendario semanal más abajo)
.github/workflows/vigilante.yml Vigilante del directo: corre ~5,5 h, se relanza solo y lanza «Simuliga en directo» cuando hace falta
```

## Ponerlo en marcha (unos 20 minutos)

1. **Clave de datos**: regístrate en <https://www.football-data.org/client/register>. Para el directo de verdad, contrata el plan «Free w/ Livescores» (12 €/mes); con el plan gratuito los marcadores llegan con retraso.
2. **Repositorio**: crea un repositorio **público** en GitHub y sube esta carpeta. En los repositorios públicos los minutos de GitHub Actions son gratis.
3. **Secreto**: Settings → Secrets and variables → Actions → New repository secret. Nombre `FOOTBALL_DATA_TOKEN`, valor tu clave.
4. **Pages**: Settings → Pages → Source: **GitHub Actions**.
5. **Arranque**: Actions → «Simuliga en directo» → Run workflow. En unos 2 minutos tendrás la web en `https://TU_USUARIO.github.io/NOMBRE_REPO/`.
6. **Dominio propio** (opcional, unos 10-15 € al año): Settings → Pages → Custom domain.

**Atajo**: con [GitHub CLI](https://cli.github.com) instalado, `bash scripts/poner-en-marcha.sh` hace los pasos 2 a 5 de una vez (te pide la clave sin mostrarla y la guarda como secreto).

Probar en tu ordenador sin clave:

```bash
pip install -r requirements.txt
python pipeline/build.py --source local --force
cd site && python -m http.server 8000          # http://localhost:8000 → botón «Ver demo del directo»
```

## Por qué hay un «vigilante»

Los horarios de GitHub Actions (`schedule`) llegan con horas de retraso, o no llegan, en repositorios y cuentas nuevos. Por eso el flujo «Vigilante del directo» hace de reloj: duerme cuando no hay partidos, consulta la API cada 3 minutos durante los partidos y lanza «Simuliga en directo» cuando empieza un partido, hay gol o acaba (y una vez al día, para el repaso). Cada turno dura unas 5,5 horas y se relanza solo. Si un día los horarios de GitHub funcionan bien, los dos sistemas conviven sin problema.

Para arrancarlo: Actions → «Vigilante del directo» → Run workflow. Para pararlo: en esa misma página, ··· → Disable workflow.

## Directo al minuto (opcional)

Sin nada más, el marcador se actualiza cada 5-15 minutos. Con un pequeño servicio gratuito en Cloudflare se actualiza cada minuto: instrucciones en `worker/LEEME.md`. Al acabar, añade su dirección como variable `LIVE_URL` del repositorio.

## Publicar en redes automáticamente (opcional)

Añade estos secretos en el repositorio (Settings → Secrets and variables → Actions) y el flujo «Publicar en redes» publicará solo:

- **Telegram**: crea un bot con @BotFather (te da `TELEGRAM_TOKEN`), añádelo como administrador de tu canal y usa el nombre del canal (por ejemplo `@simuliga`) como `TELEGRAM_CHAT`.
- **Bluesky**: `BSKY_HANDLE` (por ejemplo `simuliga.bsky.social`) y una contraseña de aplicación creada en Ajustes → Privacidad y seguridad → Contraseñas de aplicación (`BSKY_APP_PASSWORD`). Nunca la contraseña principal.

- **X**: crea una app en console.x.com (pago por uso: compra créditos y pon un límite de gasto), dale permiso de lectura y escritura y genera sus claves: `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN` y `X_ACCESS_SECRET`. En X no se ponen enlaces, porque un post con enlace cuesta unas 13 veces más.

Cada vez que acaba un partido se publica en Bluesky y X una crónica corta con el resultado y lo que cambia para los dos equipos, en frases normales (`pipeline/cronica.py`), por ejemplo:

```
El Betis no pasa del empate ante el Racing (1-1) y se le complica entrar en la Champions: se clasifica en el 50 % de las temporadas simuladas (antes del partido, en el 58 %). El Racing respira un poco: su riesgo de descenso baja del 18 % al 14 %.
```

El tono depende de cuánto cambia la cifra y desde qué nivel (con un 96 % de plaza de Champions, perder un punto es «sigue muy bien encarrilada», no «se le complica»), y la Champions es siempre clasificarse, nunca jugarla. Solo se cuentan los resultados que entran en esa misma actualización.

En Telegram solo se avisa, con el mismo texto, de los partidos que mueven 5 puntos o más una probabilidad (ganar la Liga, entrar en la Champions o descender).

Calendario semanal (lo lanza el vigilante; hora UTC, en Madrid es una más en invierno):

| Día | Qué sale | Dónde |
|---|---|---|
| Martes, 08:07 | Cómo queda la Liga (imágenes del título y del descenso) | Telegram y Bluesky |
| Martes, 08:37 | Newsletter | Correo (Brevo) |
| Miércoles sin partido, 10:07 | Una semana «¿Cuántos puntos hacen falta para salvarse?» y la siguiente «El equipo de la semana» (los 20, por orden alfabético) | Telegram y Bluesky |
| Jueves sin partido, 10:07 | «El partido clave»: el que más se juega en los 5 días siguientes | Telegram y Bluesky |
| Viernes, 09:07 | La jornada (imagen) | Telegram y Bluesky |
| Días con partido (menos el viernes), 10:07 | «Hoy en LaLiga» | Telegram y Bluesky |

Los textos de Bluesky caben en X (280 caracteres, el enlace cuenta 23) para copiarlos tal cual; Telegram lleva una versión más larga.

Para probar sin publicar: `python pipeline/social.py titulo --dry-run` (o `hoy`, `puntos`, `equipo`, `clave`, `anuncio`), `python pipeline/cronica.py --dry-run` y `python pipeline/avisos.py --dry-run`.

## Contador de visitas y newsletter (opcional)

Se activan solos al rellenar estas **variables** del repositorio (Settings → Secrets and variables → Actions → Variables) y, para la newsletter, un **secreto**:

| Nombre | Tipo | Qué es |
|---|---|---|
| `CF_BEACON` | variable | Código del contador de Cloudflare Web Analytics (gratis, sin cookies). Se añade a todas las páginas. |
| `NEWSLETTER_URL` | variable | Página de alta de la newsletter (formulario de Brevo). Pone una caja «El resumen de LaLiga, cada martes por correo» junto a la de Telegram. |
| `BREVO_LIST_ID` | variable | Número de la lista de suscriptores en Brevo. |
| `BREVO_SENDER_EMAIL` | variable | Remitente verificado en Brevo (por ejemplo `hola@simuliga.es`). |
| `RESPONSABLE` | variable | Nombre del responsable que aparece en la página de privacidad (si no está, pone «El editor de Simuliga»). |
| `BREVO_API_KEY` | secreto | Clave de la API de Brevo. |

La newsletter (`pipeline/newsletter.py`) sale los martes a las 08:37 UTC (el lunes suele haber partido): cómo queda la Liga, lo que más ha cambiado en 7 días, los resultados de la semana con lo que decía el modelo y los partidos que vienen. Para verla sin enviarla: `python pipeline/newsletter.py --dry-run correo.html`.

## Cómo funciona el directo

```
cada 5 min  live.py ──► live.json cambia ───────────────────────► se publica la web (≈1 min)
                    └─► ¿ha terminado un partido? ─► build.py ─► data.json nuevo ─► se publica
el navegador consulta live.json y data.json cada 30 s y avisa cuando hay datos nuevos
```

- **Retraso real**: entre 5 y 15 minutos. GitHub ejecuta las tareas programadas como muy pronto cada 5 minutos, y en horas de mucha carga a veces las retrasa. La web lo avisa: al acabar un partido muestra «Final · recalculando con los nuevos datos, puede tardar unos minutos» y se actualiza sola, sin recargar, cuando están listos.
- **Más rápido**: para tener el marcador al minuto, el siguiente paso sería un pequeño servicio en Cloudflare Workers (gratis) que consulte la API cada minuto y sirva `live.json`. La web ya está preparada: solo cambiaría la dirección de `live.json`.
- **Seguridad**: si la clasificación calculada no coincide con la oficial (por ejemplo, porque la API aún no ha cerrado el partido), no se publica nada y se reintenta en la siguiente pasada.
- **Sin directo**: si `live.json` no existe, la web deduce el estado por el horario del partido y muestra «En juego» sin marcador.

## El modelo

- **Fuerza de cada equipo**: ataque y defensa estimados con los partidos de Liga desde 2019. Goles y xG pesan a partes iguales; un partido de hace un año cuenta la mitad. A los recién ascendidos se les supone, de partida, el nivel de los equipos más flojos.
- **Marcadores**: distribución de Poisson con ventaja de local y la corrección de Dixon-Coles para los marcadores cortos.
- **Temporadas**: 100.000 simulaciones del calendario que falta, con los desempates del art. 201 del Reglamento General de la RFEF:
  - Dos clubes empatados: diferencia de goles en sus partidos, diferencia general y goles a favor.
  - Más de dos: puntos entre ellos, diferencia de goles entre ellos, diferencia general y goles a favor.
  - Si un criterio separa a alguno, los que siguen empatados vuelven a empezar con las reglas de dos o de más clubes, según cuántos queden.
  - El fair play no se modela: en su lugar se sortea.
- **Cambio de temporada**: se detecta solo por la fecha (empieza en julio). Si sube un equipo con un nombre nuevo, `build.py` se para y dice qué línea añadir en `pipeline/sources.py`.
- **Lo que está en juego**: tres simulaciones de 20.000 temporadas por partido (gana el local, empate o gana el visitante), con los mismos números aleatorios para que la diferencia sea solo el efecto del resultado.

### Fiabilidad (1.140 partidos de 2023-24 a 2025-26, sin mirar el futuro)

| | RPS (más bajo, mejor) | Log-loss |
|---|---|---|
| Simuliga (goles + xG) | 0,1933 | 0,969 |
| El mismo modelo, solo goles | 0,1943 | 0,972 |
| Cuotas de cierre de las casas de apuestas | 0,1888 | 0,954 |
| Referencia (frecuencias medias de la Liga) | 0,2253 | 1,065 |

El peso del xG se eligió con 2023-24 y 2024-25 y se comprobó en 2025-26, que se dejó aparte: también mejoraba ahí. También se probó una ventaja de local distinta para cada equipo; mejoraba 2025-26 pero empeoraba las temporadas de elección, así que se descartó. Las casas de apuestas siguen por delante; el xG recorta más o menos una quinta parte de la distancia. Punto débil conocido: el modelo se queda corto con los favoritos muy claros.

## Datos y licencias, antes de monetizar

- **Resultados y directo**: football-data.org. Sus condiciones (actualizadas en 2018) no hablan del uso comercial: pregúntalo por escrito a info@football-data.org antes de poner anuncios. Sí obligan a (7.1) mostrar «Football data provided by the Football-Data.org API», que ya está en el pie de todas las páginas; (6.1) no guardar la clave en el código, por eso va en los secretos de GitHub; y (9.1) dejar de mostrar sus datos si se cancela la suscripción.
- **xG**: la historia (2020-21 a 2025-26) y el principio de esta temporada usan los xG de Understat que publica el repositorio abierto `anthonyliao77/Football-Match-Prediction`, que dejó de actualizarse el 1 de noviembre de 2026. Desde el 12 de diciembre, los partidos que faltan se completan con los xG que publica football-data.co.uk en su CSV de LaLiga (columnas HxG/AxG, desde 2026-27, se actualiza dos veces por semana). Como salen algo más bajos que los de Understat (un 11 % menos en los 69 partidos que tienen los dos), se multiplican por 1,11 (`FD_XG_SCALE`). Si falta el xG de un partido, el modelo usa solo los goles. Ninguna de las dos fuentes da derecho expreso de uso comercial: para un producto con ingresos, lo serio es una fuente con licencia (Sportmonks, por ejemplo, ofrece LaLiga con xG como complemento de pago).
- **Marcas**: usa solo los nombres de los equipos; nada de escudos, el logo de LaLiga ni fotos con derechos.
- **Apuestas**: solo se pueden promocionar operadores con licencia de la DGOJ, y la ley de publicidad del juego se está reformando. Consulta con un abogado antes de hacer afiliación.
