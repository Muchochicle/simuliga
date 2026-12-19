# Simuliga: instrucciones para Claude

Simuliga es una web estática en español con las probabilidades de LaLiga (título, Champions, descenso),
recalculadas tras cada partido. Se publica en https://muchochicle.github.io/simuliga/ desde `site/`.
El README explica el modelo y la automatización; aquí va lo necesario para trabajar en el diseño.

## Antes de tocar nada

- **GitHub Actions hace commits cada pocos minutos** (datos en directo). Antes de subir cambios:
  `git pull --rebase` y luego `git push`. No edites ni subas a mano `site/*.json`, `site/share/`,
  `sitemap.xml` ni `robots.txt`: los regenera el flujo.
- **Qué se edita dónde:**
  - Portada: `site/index.html` (HTML + CSS + JS en un solo archivo, sin dependencias). Simulador «¿Y si…?» en `site/sim.js`.
  - Páginas de equipo: plantilla y CSS en `pipeline/pages.py` → genera `site/equipo/`.
  - Páginas de partido: `pipeline/partidos.py` → `site/partido/`.
  - Páginas «¿Quién gana / Champions / baja?»: `pipeline/temas.py` → `site/quien-*/`.
  - Imágenes para redes: `pipeline/share.py`. Tarjeta para incrustar: `site/widget.html`.
  - Si cambias una plantilla de `pipeline/`, no subas el HTML generado: se regenera en la siguiente
    ejecución de «Simuliga en directo» (o a mano: Actions → Simuliga en directo → Run workflow → forzar).
- Si tocas `pipeline/`, `site/sim.js` o `tests/`, pasa las pruebas: `python -m pytest -q tests`.

## Identidad que hay que respetar (salvo que el usuario pida cambiarla)

- Azul marino `#0A1B3D` con el amarillo de marca `#FFD23F`; colores por equipo y por pregunta
  (azul título, verde Champions, naranja descenso) en las variables de `:root` de `site/index.html`.
- Tipografías propias Archivo (titulares) e Inter (texto) en `site/fonts/`. Nada de CDN ni fuentes externas.
- Tema claro y oscuro con `light-dark()`; respeta `prefers-reduced-motion`.
- Textos en español claro y directo. Nunca inventes datos, cifras ni funciones: los números salen del modelo.
- Es sobre todo una web de lectura y consulta de datos: prima la claridad de las cifras sobre los efectos.

## Cómo mejorar el diseño (flujo de trabajo)

Este proyecto trae tres skills de diseño y un navegador para que Claude revise su propio trabajo:

| Herramienta | Para qué | Cómo |
|---|---|---|
| **impeccable** (`.claude/skills/impeccable`) | Sistema de diseño, tipografía, espaciado, color; auditar, criticar y pulir | `/impeccable audit`, `/impeccable critique`, `/impeccable polish`, `/impeccable typeset`, `/impeccable layout`… |
| **emil-design-eng** (`.claude/skills/emil-design-eng`) | Detalles finos de interfaz y animaciones (criterio de Emil Kowalski) | Úsala al tocar transiciones, estados, interacción y microdetalles |
| **design-taste-frontend** (Taste Skill) | Criterio visual y referencias, evitar el aspecto «hecho por IA» | Ver «Instalar Taste» abajo |
| **Playwright** (`.mcp.json`) | Abrir la web, probarla y hacer capturas | Herramientas `browser_*` del MCP, o `python scripts/capturas.py` |

Pasos para cualquier encargo de «mejora la web»:

1. **Contexto.** Si no existe `PRODUCT.md`, ejecuta `/impeccable init` (hace 2-3 preguntas al usuario
   y guarda el contexto del producto). Pregunta si tiene webs de referencia que le gusten; si las da,
   estúdialas antes de proponer nada.
2. **Antes.** Haz capturas del estado actual: `python scripts/capturas.py --nombre antes` (portada) y,
   según el encargo, otras páginas, p. ej. `equipo/real-madrid.html quien-gana-la-liga/`.
   Míralas (ordenador y móvil, claro y oscuro) y empieza por el problema más grande.
3. **Cambios.** Aplica las skills: `impeccable` para la estructura visual, `design-taste-frontend` para
   el criterio y `emil-design-eng` para animaciones y detalles. Cambios acotados; enseña el plan si es
   un rediseño grande.
4. **Comprobar.** `python scripts/capturas.py --nombre despues …` con las mismas páginas, compáralas con
   las de antes y revisa los avisos (errores de consola, páginas que se salen de lado en el móvil).
   Prueba también lo interactivo (pestañas, simulador «¿Y si…?», demo del directo) con Playwright.
   Corrige y repite hasta que esté bien.
5. **Entregar.** Resume qué cambió con capturas de antes y después, y sube los cambios solo cuando el
   usuario lo apruebe (`git pull --rebase && git push`; la web se publica sola en unos minutos).

### Instalar Taste (una vez por sesión, si no aparece la skill `design-taste-frontend`)

Pesa más de 100 MB, así que no está en el repositorio (`.gitignore`). Se instala así:

```bash
npx -y skills add Leonxlnx/taste-skill --skill design-taste-frontend --agent claude-code -y
```

Luego lee `.claude/skills/design-taste-frontend/SKILL.md` y síguelo. En Claude Code en tu ordenador
también puedes instalarla como plugin: `.claude/settings.json` ya registra su marketplace.

### Figma (opcional)

Si el usuario diseña en Figma, que conecte Figma (conector de Figma en claude.ai, o
`claude mcp add --transport http figma https://mcp.figma.com/mcp` en Claude Code) y pase el enlace
del diseño: úsalo como referencia principal.

### En Claude Code en Windows

Si el MCP de Playwright no arranca, cámbialo a `"command": "cmd", "args": ["/c", "npx", "-y", "@playwright/mcp@latest", "--headless"]`
en tu copia local. Para `scripts/capturas.py`: `pip install playwright` y `playwright install chromium`.
