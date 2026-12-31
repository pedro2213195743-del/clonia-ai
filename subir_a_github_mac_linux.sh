#!/usr/bin/env bash
set -e
echo "========================================================"
echo "  CLONIA AI v1.0.0 — Subida Automática a GitHub"
echo "========================================================"
read -rp "Pega la URL de tu repositorio (ej. https://github.com/TU_USUARIO/clonia-ai.git): " REPO_URL
git init -b main
git add .
git commit -m "Release inicial CLONIA AI v1.0.0 completo"
git branch -M main
git remote remove origin 2>/dev/null || true
git remote add origin "$REPO_URL"
git push -u origin main
echo "¡Listo! Revisa las pestañas Actions y Releases en tu GitHub."
