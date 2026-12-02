# Tanjona — Deploiement Render Style · Free Forever 24h/24

## Fonctionnalites incluses
1. **Workflow & Dashboard identique a Render** (`/web/srv-.../deploys`):
   - Manual Deploy (`Deploy latest commit`, `Clear build cache & deploy`, `Deploy specific commit`)
   - Rollback instantane vers un commit precedent
   - Onglets `Deploys`, `Events`, `Logs`, `Environment` (import `.env`), `Settings`, et explorateur de fichiers + apercu `main.py`
2. **Domaine strict sans `.onrender.com`**:
   - Toutes les URLs generees utilisent automatiquement `https://<nomsaisiparutilisateur>.com/`
   - Tout suffixe `.onrender.com` saisi est automatiquement supprime
3. **Interface complete de `main.py` depuis GitHub**:
   - Support WSGI (`app`, `application`, `server`, `web_app`, `create_app()`) et ASGI (`FastAPI` / `Starlette` via `a2wsgi`)
   - Injection `<base href>` et reecriture CSS/JS/Fetch/XHR/EventSource/History API pour afficher `static/`, `templates/` et toutes les routes sans erreur 404
   - Installation isolee dans `.pydeps` sans dependre de `ensurepip`
4. **Free Forever 24h/24**:
   - Thread Keep-Alive automatique + endpoint `/keepalive` et `/health`
   - Workflow GitHub Actions `.github/workflows/keepalive.yml` inclus

## Lancement rapide
```bash
pip install -r requirements.txt
python3 Tanjona.py
```
Ou en production :
```bash
gunicorn Tanjona:app --bind 0.0.0.0:5000 --workers 1 --threads 8 --timeout 120
```
