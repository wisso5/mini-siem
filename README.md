# Mini-SIEM

![CI](https://github.com/wisso5/mini-siem/actions/workflows/ci.yml/badge.svg)
![DAST](https://github.com/wisso5/mini-siem/actions/workflows/dast.yml/badge.svg)

API REST de détection de force brute : elle reçoit des événements d'authentification
et lève une alerte quand une IP dépasse un seuil d'échecs dans une fenêtre glissante
(par défaut 5 échecs en 60 secondes). Projet DevOps : API, CI/CD, conteneurs,
Kubernetes, observabilité et sécurité.

## Architecture

```mermaid
flowchart LR
  C[Client / simulate.py] -->|POST /events| API[API FastAPI]
  API -->|/metrics| P[Prometheus]
  P --> G[Grafana]
  API -->|traces OTLP| J[Jaeger]
  API -->|logs JSON| L[stdout]
```
## Configuration

| Variable | Défaut | Rôle |
|---|---|---|
| `THRESHOLD` | `5` | Nombre d'échecs déclenchant une alerte |
| `WINDOW_SECONDS` | `60` | Taille de la fenêtre glissante |
| `LOG_LEVEL` | `INFO` | Niveau des logs |

## Endpoints

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/events` | Enregistrer un événement d'authentification |
| GET | `/alerts` | Lister les IP en alerte |
| GET | `/ips/{ip}` | Détail d'une IP |
| GET | `/stats` | Statistiques globales |
| GET | `/health` | Santé du service |
| GET | `/metrics` | Métriques Prometheus |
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
## Sécurité

### SAST : analyse statique avec Bandit

Un job `sast` de la CI analyse le code (`app/`) à chaque push et chaque PR :

- `bandit -r app -ll` fait **échouer le pipeline** si une vulnérabilité de niveau moyen ou élevé est détectée ;
- le rapport JSON complet est publié comme artefact `bandit-report` du workflow ;
- le job `docker` ne s'exécute que si `test` et `sast` réussissent.

En local :

```bash
pip install bandit
bandit -r app -ll
```

### DAST : analyse dynamique avec OWASP ZAP

L'API tourne en conteneur, puis ZAP la scanne à partir de sa description OpenAPI :

```bash
docker compose up -d --build api
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W)/docs/security:/zap/wrk:rw" -t ghcr.io/zaproxy/zaproxy:stable zap-api-scan.py -t http://host.docker.internal:8000/openapi.json -f openapi -r zap-report.html -I
```

Les rapports sont dans `docs/security/` (`zap-report-before.html` et `zap-report-after.html`).

| Alerte ZAP | Niveau | Avant | Après |
|---|---|---|---|
| X-Content-Type-Options manquant | Low | 5 occurrences | 0 |
| Cross-Origin-Resource-Policy manquant | Low | 5 occurrences | 0 |

**Correction** : un middleware (`security_headers` dans `app/main.py`) ajoute `X-Content-Type-Options: nosniff`, `Cross-Origin-Resource-Policy: same-origin` et `Cache-Control: no-store` à toutes les réponses. Un test (`test_security_headers`) vérifie leur présence.
Rapports complets : `docs/security/zap-report-before.html` et `docs/security/zap-report-after.html`.
## Déploiement Kubernetes (kind)

Prérequis : Docker Desktop démarré, [kind](https://kind.sigs.k8s.io/) et `kubectl` installés.

```bash
# 1. Créer le cluster local
kind create cluster --name mini-siem

# 2. Construire l'image et la charger dans le cluster
docker build -t mini-siem:local .
kind load docker-image mini-siem:local --name mini-siem

# 3. Déployer
kubectl apply -f k8s/
kubectl rollout status deployment/mini-siem
kubectl get pods,svc

# 4. Accéder à l'API (dans un second terminal, à laisser ouvert)
kubectl port-forward svc/mini-siem 8081:80
curl localhost:8081/health
```

Manifestes dans `k8s/` :

- `deployment.yaml` : 1 réplica, sondes `readiness` et `liveness` sur `/health`, `requests` et `limits` de CPU et mémoire ;
- `service.yaml` : expose le Pod sur le port 80 à l'intérieur du cluster.

Si on supprime le Pod (`kubectl delete pod -l app=mini-siem`), le Deployment en recrée un automatiquement.

**Limite connue** : l'état (les événements) est conservé en mémoire, donc le déploiement est limité à un seul réplica. Passer à plusieurs réplicas demanderait un stockage partagé (par exemple Redis).

Nettoyage : `kind delete cluster --name mini-siem`

![Pods et service](docs/screenshots/k8s-pods.png)
![API dans le cluster](docs/screenshots/k8s-api.png)
## Pipeline CI/CD

```mermaid
flowchart LR
  A[push / PR] --> T[test + couverture]
  A --> S[SAST Bandit]
  T --> D[build + push Docker Hub]
  S --> D
  A --> Z[DAST ZAP sur kind]
```

## Démo

```bash
docker compose up -d
python scripts/simulate.py
```
Le script envoie du trafic normal puis une attaque brute force : l'alerte apparaît
dans `/alerts`, les métriques dans Grafana (http://localhost:3001) et les traces
dans Jaeger (http://localhost:16686).

## Limites connues

- État en mémoire : il est perdu au redémarrage.
- Un seul réplica en Kubernetes (l'état n'est pas partagé ; il faudrait Redis).
- Au maximum 1000 événements conservés par IP.
- Pas d'authentification sur l'API.

## Licence

MIT
## Livrables et preuves

| Livrable | Où le trouver |
|---|---|
| Code, Dockerfile, manifestes Kubernetes | `app/`, `Dockerfile`, `k8s/` |
| Pipeline CI/CD | `.github/workflows/` et onglet [Actions](https://github.com/wisso5/mini-siem/actions) |
| Image Docker publiée | https://hub.docker.com/r/<DOCKERHUB_USER>/mini-siem |
| Observabilité | `monitoring/`, `docs/sample-logs.json`, `docs/screenshots/` |
| Scans de sécurité | `docs/security/` et artefacts `bandit-report`, `zap-report` des runs |

## Revues croisées

- Revue reçue : PR #3 (commentaires sur la limite `maxlen`, traités avec `MAX_EVENTS`).