@echo off
chcp 65001 >nul
echo ========================================================
echo   CLONIA AI v1.0.0 — Subida Automatica a GitHub
echo ========================================================
set /p REPO_URL="Pega la URL de tu repositorio (ej. https://github.com/TU_USUARIO/clonia-ai.git): "
git init -b main
git add .
git commit -m "Release inicial CLONIA AI v1.0.0 completo"
git branch -M main
git remote remove origin 2>nul
git remote add origin %REPO_URL%
git push -u origin main
echo.
echo Listo! Revisa las pestanas Actions y Releases en tu GitHub.
pause
