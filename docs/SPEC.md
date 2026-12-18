\# Mini-SIEM : spécification



\## 1. Contexte et objectif

Service REST qui reçoit des événements d'authentification et détecte les

tentatives de brute force (MITRE ATT\&CK T1110) par une règle de seuil sur

fenêtre glissante. Il reproduit, en version minimale, la corrélation d'un SIEM

(collecte → corrélation → alerte).



\## 2. Modèle d'événement

| Champ | Type | Obligatoire | Règle |

|---|---|---|---|

| ip | string | oui | IPv4/IPv6 valide |

| user | string | oui | 1 à 64 caractères |

| success | bool | oui | false = échec d'authentification |

| timestamp | string (ISO 8601) | non | défaut : heure du serveur |



\## 3. Endpoints

| Méthode | Route | Description | Succès | Erreurs |

|---|---|---|---|---|

| POST | /events | Enregistre un événement | 201 | 422 (données invalides) |

| GET | /alerts | Liste les IP en alerte | 200 | - |

| GET | /ips/{ip} | Historique et état d'une IP | 200 | 404 (IP inconnue), 422 (IP invalide) |

| GET | /stats | Totaux et top des IP | 200 | - |

| GET | /health | Sonde liveness/readiness | 200 | - |

| GET | /metrics | Métriques Prometheus | 200 | - |



\### Exemples

POST /events

```json

{"ip": "203.0.113.7", "user": "admin", "success": false}

```

Réponse 201 :

```json

{"recorded": true, "alert": false}

```



GET /alerts

```json

\[{"ip": "203.0.113.7", "failures": 6, "window\_seconds": 60,

&#x20; "first\_seen": "2026-12-18T12:00:01Z", "last\_seen": "2026-12-18T12:00:20Z"}]

```



GET /stats

```json

{"total": 120, "success": 40, "failed": 80, "active\_alerts": 1,

&#x20;"top\_ips": \[{"ip": "203.0.113.7", "failures": 6}]}

```



\## 4. Règle de détection

\- Seul `success=false` est compté.

\- Une IP passe en alerte quand elle cumule \*\*≥ THRESHOLD échecs\*\* dans une

&#x20; fenêtre glissante de \*\*WINDOW\_SECONDS\*\* secondes.

\- Valeurs par défaut : THRESHOLD=5, WINDOW\_SECONDS=60

&#x20; (variables d'environnement).

\- Une seule alerte active par IP : de nouveaux échecs mettent à jour

&#x20; `failures` et `last\_seen`, sans créer de doublon.

\- L'alerte disparaît quand le nombre d'échecs dans la fenêtre repasse

&#x20; sous le seuil.



\## 5. Configuration

| Variable | Défaut | Rôle |

|---|---|---|

| THRESHOLD | 5 | Nombre d'échecs déclenchant l'alerte |

| WINDOW\_SECONDS | 60 | Taille de la fenêtre glissante |

| LOG\_LEVEL | INFO | Niveau des logs |

| PORT | 8000 | Port d'écoute |



\## 6. Contraintes

\- Code applicatif < 150 lignes (observabilité comprise).

\- Données en mémoire (dict d'IP vers deque de timestamps).

\- Jamais de mot de passe dans les événements ni dans les logs.



\## 7. Hors périmètre

Base de données, persistance, authentification de l'API, collecte réelle de

logs, haute disponibilité (instance unique), notifications externes.



\## 8. Limites connues (à discuter à l'oral)

\- Les données sont perdues au redémarrage du pod.

\- Avec plusieurs réplicas, chaque pod a son propre état (détection partielle).

\- Pas de détection de password spraying (une IP, beaucoup de comptes).

\- Au-delà de 1000 événements par IP, les plus anciens sont oubliés (borne mémoire) : un afflux d'événements peut masquer d'anciens échecs.
