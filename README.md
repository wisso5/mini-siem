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

#### DAST dans la CI

Le workflow `.github/workflows/dast.yml` s'exécute à chaque push sur `main` et à chaque PR :

1. création d'un cluster `kind` sur le runner GitHub ;
2. construction de l'image, chargement dans le cluster, déploiement avec `k8s/` ;
3. scan de l'API déployée avec OWASP ZAP (`zap-api-scan.py`, à partir de `/openapi.json`) ;
4. publication du rapport HTML en artefact `zap-report` du run.

Pour le consulter : onglet **Actions** → dernier run « DAST » → section **Artifacts**.

Analyse du dernier scan : *(décris ici l'alerte analysée et ta décision : correction ou justification).*
Résultat du dernier scan : 0 High, 0 Medium, 0 Low, 2 Informational
(2 alertes Low avant la correction de l'issue #40).

Analyse des deux alertes Informational :

- **Client Error response code (422)** : ZAP envoie des entrées volontairement invalides et
  constate des réponses 422. C'est le comportement attendu de la validation Pydantic :
  l'API rejette proprement les entrées incorrectes. Aucune réponse 500 n'a été observée.
  Décision : justifiée, aucune correction.
- **Non-Storable Content** : les réponses ne sont pas cacheables à cause de l'en-tête
  `Cache-Control: no-store`, ajouté volontairement car l'API manipule des données sensibles
  (adresses IP, utilisateurs, échecs de connexion). Décision : justifiée, aucune correction.
