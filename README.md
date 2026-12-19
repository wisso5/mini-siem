Conventions de contribution : [CONTRIBUTING.md](CONTRIBUTING.md)
## Lancer l'API en local

    python -m venv .venv
    source .venv/Scripts/activate   # Linux/macOS : source .venv/bin/activate
    pip install -r requirements.txt
    uvicorn app.main:app --port 8000

La documentation interactive est disponible sur http://localhost:8000/docs
## Lancer les tests

    pip install -r requirements-dev.txt
    pytest -v
    pytest --cov=app --cov-report=term-missing   # avec la couverture
## Docker

Construire et lancer l'image seule :

    docker build -t mini-siem:dev .
    docker run --rm -p 8000:8000 mini-siem:dev

Avec Docker Compose :

    docker compose up --build -d
    docker compose ps          # le statut doit passer à "healthy"
    docker compose down

Variables d'environnement : `THRESHOLD` (défaut 5) et `WINDOW_SECONDS` (défaut 60).
[![CI](https://github.com/wisso5/mini-siem/actions/workflows/ci.yml/badge.svg)](https://github.com/wisso5/mini-siem/actions/workflows/ci.yml)## Image Docker publiée

    docker pull wissal17/mini-siem:latest
    docker run --rm -p 8000:8000 wissal17/mini-siem:latest

Chaque fusion dans `main` publie les tags `latest` et `<sha du commit>` sur Docker Hub.
## Observabilité : métriques

    docker compose up --build -d

| Service | URL |
|---|---|
| Métriques brutes de l'API | http://localhost:8000/metrics |
| Prometheus | http://localhost:9090 |
| Grafana (admin / admin, usage local) | http://localhost:3000 |

Métriques exposées : `http_requests_total`, `http_request_duration_seconds` (HTTP), `siem_events_total` (événements reçus) et `siem_active_alerts` (IP en alerte).

## Observabilité : logs

Chaque requête produit un log JSON (méthode, chemin, statut, durée). Les erreurs serveur sont au niveau ERROR, les erreurs client au niveau WARNING. Le niveau se règle avec la variable `LOG_LEVEL` (défaut `INFO`). Exemple : `docs/sample-logs.json`.

## Observabilité : traces

Le service est instrumenté avec OpenTelemetry (export OTLP/HTTP). Les traces s'affichent dans Jaeger : http://localhost:16686 (service `mini-siem`). Le `trace_id` est présent dans chaque log JSON, ce qui permet de relier un log à sa trace. L'adresse du collecteur se règle avec `OTEL_EXPORTER_OTLP_ENDPOINT`.

## Sécurité : analyse statique (SAST)

Chaque PR est analysée par Bandit (job `sast` de la CI). Le build échoue si un problème de sévérité moyenne ou supérieure est détecté. Le rapport JSON est téléchargeable dans les artefacts du run. En local : `pip install bandit && bandit -r app -ll`.
