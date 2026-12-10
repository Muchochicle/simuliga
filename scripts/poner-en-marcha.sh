#!/usr/bin/env bash
# Pone Simuliga en GitHub y activa la web, todo de una vez (pasos 2 a 5 del README).
# Necesita git y GitHub CLI (https://cli.github.com). Si no has iniciado sesión, te lo pedirá.
# Uso, desde la carpeta del proyecto:  bash scripts/poner-en-marcha.sh [nombre-del-repositorio]
set -euo pipefail
REPO="${1:-simuliga}"
cd "$(dirname "$0")/.."

command -v git >/dev/null || { echo "Falta git: https://git-scm.com/downloads"; exit 1; }
command -v gh >/dev/null || { echo "Falta GitHub CLI: https://cli.github.com"; exit 1; }
gh auth status >/dev/null 2>&1 || gh auth login --web
OWNER="$(gh api user --jq .login)"

echo "1/5 · Repositorio público $OWNER/$REPO"
[ -d .git ] || git init -q -b main
git add -A
git -c user.name="$OWNER" -c user.email="$OWNER@users.noreply.github.com" commit -qm "Simuliga" || true
if git remote get-url origin >/dev/null 2>&1; then git push -q -u origin main
else gh repo create "$REPO" --public --source . --push --description "LaLiga en directo: 100.000 temporadas simuladas"; fi

echo "2/5 · Clave de football-data.org (no se ve al escribirla; se guarda como secreto en GitHub)"
read -rsp "Clave: " TOKEN; echo
[ -n "$TOKEN" ] && printf %s "$TOKEN" | gh secret set FOOTBALL_DATA_TOKEN --repo "$OWNER/$REPO"
unset TOKEN

echo "3/5 · Activo GitHub Pages con GitHub Actions"
gh api -X POST "repos/$OWNER/$REPO/pages" -f build_type=workflow >/dev/null 2>&1 \
  || gh api -X PUT "repos/$OWNER/$REPO/pages" -f build_type=workflow >/dev/null 2>&1 || true

echo "4/5 · Primera actualización"
sleep 5
gh workflow run directo.yml --repo "$OWNER/$REPO"

echo "5/5 · Listo. En 2-3 minutos la web estará en:"
gh api "repos/$OWNER/$REPO/pages" --jq .html_url 2>/dev/null || echo "https://$OWNER.github.io/$REPO/"
echo "Para ver cómo va: gh run watch --repo $OWNER/$REPO   (o la pestaña Actions del repositorio)"
