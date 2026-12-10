# Directo al minuto (opcional)

Sin esto, el marcador en directo se actualiza cada 5-15 minutos (lo que tardan los flujos de GitHub). Con este pequeño servicio gratuito en Cloudflare, se actualiza **cada minuto**, y las probabilidades durante el partido siguen el marcador casi al momento.

La web lo usa solo mientras hay algún partido en su horario. Si el servicio no está o falla, sigue con el `live.json` de GitHub sin que se note nada raro.

**Requisito**: el plan «Free w/ Livescores» de football-data.org (12 €/mes). Con el plan gratuito los marcadores llegan con retraso, y un servicio al minuto no adelanta nada.

## Montarlo desde el panel de Cloudflare (sin instalar nada)

1. Crea una cuenta gratuita en <https://dash.cloudflare.com>.
2. **Storage & Databases → KV → Create**: un espacio llamado `simuliga-directo`.
3. **Workers & Pages → Create → Worker**: nómbralo `simuliga-directo` y despliega el de ejemplo. Después, **Edit code**: borra lo que hay, pega el contenido de `directo.mjs` y pulsa **Deploy**.
4. En el Worker, **Settings**:
   - **Bindings → Add → KV namespace**: nombre de la variable `LIVE`, espacio `simuliga-directo`.
   - **Variables and Secrets → Add → Secret**: `FOOTBALL_DATA_TOKEN` con tu clave.
   - **Triggers → Cron Triggers → Add**: `* * * * *` (cada minuto).
5. Comprueba que responde: abre `https://simuliga-directo.<tu-subdominio>.workers.dev/live.json`. Al principio puede salir `{"matches":[]}`; al minuto ya aparecen los partidos de ayer a mañana.
6. En GitHub, **Settings → Secrets and variables → Actions → Variables → New repository variable**: `LIVE_URL` con esa dirección completa (acabada en `/live.json`). Desde la siguiente actualización, la web lo usará.

## Con la línea de comandos (alternativa)

```
cd worker
npx wrangler kv namespace create LIVE      # copia el id que devuelve en wrangler.toml
npx wrangler secret put FOOTBALL_DATA_TOKEN
npx wrangler deploy
```

## Por qué cabe en el plan gratuito

- Una consulta por minuto a football-data.org (el plan de 12 € admite 20).
- Solo escribe en KV cuando algo cambia: unas 500 escrituras en una jornada completa, por debajo del límite gratuito de 1.000 al día.
- Cada visitante con la web abierta durante un partido hace 2 peticiones por minuto (unas 240 por partido). El plan gratuito admite 100.000 peticiones al día, unas 400 personas siguiendo un partido entero. Si la web crece más, el plan de pago de Workers cuesta 5 $/mes, y si se pasa del límite la web vuelve sola al `live.json` de GitHub.
