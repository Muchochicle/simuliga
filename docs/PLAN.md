# Plan de lanzamiento de Simuliga

## Qué está hecho

- **Modelo**: Dixon-Coles con goles y xG a partes iguales. Probado con 1.140 partidos de tres temporadas sin mirar el futuro: RPS 0,193, frente a 0,194 sin xG y 0,189 de las casas de apuestas.
- **Simulación**: 100.000 temporadas con el reglamento de desempates completo (art. 201 RFEF). Hay pruebas automáticas en Python y JavaScript.
- **Web**:
  - Directo, con lo que está en juego en cada partido, el escenario del marcador actual y el aviso de «recalculando».
  - Últimos cambios, tabla de probabilidades por puesto y página de cada equipo con su calendario y su dificultad.
  - Simulador «¿Y si…?», fiabilidad comparada con las casas de apuestas y demo del directo.
- **Automatización**: cada 5 minutos consulta el estado de los partidos; al acabar uno, vuelve a simular y publica. Hay un repaso diario y el cambio de temporada se detecta solo.
- **Redes**: con cada actualización se generan cuatro imágenes verticales (título, Champions, descenso y jornada), un texto para cada una y un resumen para la newsletter.
- **SEO**: descripción, vista previa al compartir, icono, `robots.txt`, `sitemap.xml`, una página estática por equipo y otra por partido («Elche – Sevilla: pronóstico y probabilidades»), que es lo que más se busca antes de cada jornada. Tras el partido, la misma página enseña el resultado y lo que decía el modelo.
- **Directo durante el partido**: con el marcador y el minuto, el 1X2 actualizado y cómo quedaría la Liga si sigue así.
- **Registro de aciertos**: cada pronóstico se guarda antes del partido y se puntúa al acabar. Esta temporada (151 partidos reconstruidos): el favorito del modelo acertó el 54 %, con un RPS de 0,195 frente a 0,235 de la referencia.
- **Difusión**: enlaces para compartir escenarios, widget incrustable, publicación automática en Telegram y Bluesky (opcional) y avisos al momento cuando un resultado mueve 5 puntos o más una probabilidad.
- **Directo al minuto** (opcional): servicio gratuito en Cloudflare Workers ya escrito y probado (`worker/`); la web lo usa durante los partidos y, si falla, vuelve a lo de GitHub.
- **Legal y privacidad**: página de privacidad publicada (`/privacidad/`, la genera `pages.py`); borradores de aviso legal y cookies en `docs/legal/`. La web no usa cookies; el contador de visitas (Cloudflare Web Analytics) no guarda nada en el dispositivo.
- **Dominio propio**: simuliga.es (DonDominio), con GitHub Pages detrás. Newsletter semanal con Brevo (martes 08:37 UTC) y remitente hola@simuliga.es.
- **En marcha desde el 10 de diciembre**: web pública en GitHub Pages, datos de football-data.org (plan gratuito: los marcadores llegan con retraso), «Vigilante del directo» que hace de reloj, Google Search Console con el sitemap enviado, canal de Telegram @simuliga con bot que publica solo y cuenta de Bluesky @simuliga.bsky.social con la presentación fijada.
- **Páginas para buscadores por pregunta**: «¿Quién gana la Liga?», «¿Quién va a la Champions?» y «¿Quién baja a Segunda?», con la cifra del día, la evolución y preguntas frecuentes. Las publicaciones en redes y los avisos enlazan a la página de su tema.

## Fase 0: esta semana (antes de la jornada 17, del 11 al 14 de diciembre)

1. **Nombre definitivo.** «Simuliga» es provisional. Otras ideas: «Las 100.000 Ligas», «Probaliga», «Jornada Infinita». Antes de elegir, comprueba que el dominio `.es` o `.com` está libre y busca la marca en la OEPM (<https://www.oepm.es>).
2. ~~**Ponerlo en marcha**~~ Hecho el 10 de diciembre. Con el plan gratuito de football-data.org los marcadores llegan con retraso; el plan de 12 €/mes los da en directo.
3. **Vigilar el primer partido real** (viernes 11, Elche – Sevilla). Comprueba que `live.json` cambia durante el partido y que, tras el final, llega el «Nuevos datos oficiales». Si falla, en la pestaña Actions de GitHub se ve el error.
4. **Crear cuentas** con el mismo nombre en X, Instagram y TikTok (Telegram y Bluesky ya están).

## Fase 1: semanas 1 a 6 (conseguir público)

La web es el producto; las redes llevan a la gente hasta ella. Calendario semanal:

| Día | Qué publicar | Material |
|---|---|---|
| Martes | Cómo ha quedado la Liga tras la jornada y quién se ha movido más | `share/titulo.png`, `descenso.png`, resumen |
| Miércoles | Alternos: «¿Cuántos puntos hacen falta para salvarse?» y «El equipo de la semana» (sale solo si no hay partido) | Texto automático (`social.py miercoles`) |
| Jueves | El partido clave: el que más se juega en los próximos días (sale solo si no hay partido) | Texto automático (`social.py clave`) |
| Viernes | La jornada como una quiniela y el partido con más en juego | `share/jornada.png` y su texto |
| Partidos grandes | Directo: «si acaba así, el Barça se queda en el 95 %» | Captura de la jornada en directo |

- **Newsletter gratuita** semanal (Substack o Beehiiv) con `resumen.txt` y una imagen. Es el activo más valioso, porque los suscriptores son tuyos.
- **Vídeos cortos** (TikTok, Reels): la gráfica de evolución del título o el escenario del Clásico.
- **Diferénciate de Pedro**: él publica un porcentaje en un artículo; Simuliga está viva, responde a cada partido y enseña sus fallos. Ese debe ser el mensaje.
- **Medir**: analítica sin cookies (por ejemplo GoatCounter o Plausible), visitas por día de partido, suscriptores y seguidores.
- **Google**: da de alta la web en Google Search Console y envía `sitemap.xml`. Las páginas de partido responden a búsquedas como «pronóstico Elche Sevilla», que cada jornada hace mucha gente; son la vía más barata para traer visitas sin redes.

## Fase 2: mes 2 en adelante (ingresos)

Por orden de facilidad y riesgo:

1. **Apoyo directo** (Ko-fi o similar): sencillo y sin requisitos legales especiales.
2. **Patrocinio de la newsletter**: a partir de unos cientos de suscriptores fieles.
3. **Widget para medios, podcasts y peñas**: la tabla o la quiniela para incrustar en su web, con enlace a Simuliga. Puede ser de pago o servir de promoción.
4. **Publicidad en la web**: solo compensa con mucho tráfico y obliga a pedir consentimiento de cookies.
5. **Afiliación con casas de apuestas**: la más rentable y la más delicada. Solo operadores con licencia de la DGOJ, con mensajes de juego responsable y después de consultar a un abogado, porque la ley de publicidad del juego se está reformando en 2026.

## Costes mensuales

| Concepto | Coste |
|---|---|
| GitHub (repositorio público, Actions y Pages) | 0 € |
| football-data.org con resultados en directo | 12 €/mes |
| Dominio | unos 10-15 €/año |
| xG con licencia (por ejemplo, el complemento de Sportmonks), solo al monetizar | desde unos 19 €/mes más el plan base |

## Antes de cobrar nada: lista legal

- **Aviso legal** con los datos del titular (lo exige la LSSI a las webs con actividad económica). Borrador en `docs/legal/aviso-legal.md`.
- **Política de privacidad** si recoges correos (newsletter) y **banner de cookies** si usas anuncios o analítica con cookies. Borradores en `docs/legal/`.
- **Datos**: confirma por escrito con football-data.org el uso comercial y cambia a una fuente de xG con licencia.
- **Marcas**: solo nombres de equipos; ni escudos, ni el logo de LaLiga, ni fotos con derechos.
- **Apuestas**: ver el punto 5 de la fase 2.

## Siguientes mejoras de producto (por valor)

1. **Comparación en directo con las casas de apuestas** (el complemento de cuotas de football-data.org cuesta 15 €/mes): mostrar dónde discrepa el modelo.
2. **Otras ligas** con el mismo motor (Premier, Serie A), si el público lo pide.

## Riesgos y cómo se cubren

- **La API devuelve datos incompletos**: la publicación se para si la tabla no cuadra con la oficial y se reintenta sola.
- **El xG gratuito deja de actualizarse**: el modelo sigue solo con goles para esos partidos (pierde algo de precisión, no se rompe).
- **GitHub retrasa las tareas programadas**: la web avisa de que recalcular puede tardar hasta 15 minutos.
- **El modelo falla un pronóstico sonado**: está previsto y es parte del mensaje; la sección de fiabilidad lo explica.
