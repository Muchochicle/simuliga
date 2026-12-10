# Borradores legales

Tres borradores para cuando Simuliga tenga actividad económica (anuncios, patrocinios, afiliación) o recoja correos (newsletter):

- `aviso-legal.md`: lo exige la LSSI (Ley 34/2002, art. 10) a las webs con actividad económica.
- `privacidad.md`: borrador original. **La versión publicada** es `/privacidad/`, que genera `pipeline/pages.py` (función `privacidad`); el nombre del responsable sale de la variable del repositorio `RESPONSABLE`.
- `cookies.md`: la web **no usa cookies** hoy. Solo guarda en el navegador el equipo elegido, a petición del usuario, y el contador de visitas (Cloudflare Web Analytics) no guarda nada en el dispositivo. Esta política hará falta si se añaden anuncios o analítica con cookies; entonces también habrá que poner un banner de consentimiento.

Los huecos para rellenar van entre corchetes, `[ASÍ]`. **Son borradores, no asesoramiento legal**: revísalos con un profesional antes de publicarlos, sobre todo si hay afiliación con casas de apuestas, porque esa publicidad tiene normas propias de la DGOJ.

Para publicarlos, convierte cada uno en una página (`site/aviso-legal.html`, etc.) y enlázalos desde el pie de la web.
