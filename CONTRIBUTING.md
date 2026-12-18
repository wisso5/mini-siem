# Conventions de contribution

Projet individuel avec Pull Requests et peer review.

## Principe général
- Une issue = une branche = une Pull Request.
- On ne pousse jamais directement sur `main` (branche protégée).
- Chaque PR est fusionnée avec **Squash and merge**, puis sa branche est supprimée.

## Nommage des branches
Format : `type/numero-description-courte`

| Type | Usage | Exemple |
|---|---|---|
| `feature` | Nouvelle fonctionnalité | `feature/3-detection-bruteforce` |
| `fix` | Correction de bug | `fix/12-validation-ip` |
| `test` | Tests | `test/5-pytest-api` |
| `ci` | Pipeline, Docker, publication | `ci/7-github-actions` |
| `docs` | Documentation | `docs/16-readme` |
| `chore` | Maintenance, configuration | `chore/2-gitignore` |

## Messages de commit (Conventional Commits)
Format : `type: description courte à l'impératif` (en anglais, sans point final).

Types : `feat`, `fix`, `test`, `ci`, `docs`, `chore`, `refactor`.

Exemples :
- `feat: add POST /events endpoint with validation`
- `fix: reject invalid IP addresses`
- `ci: add pytest job to workflow`

## Pull Requests
- Titre au même format que les commits (`feat: add alerts endpoint`).
- Description basée sur le modèle `.github/pull_request_template.md`.
- `Closes #N` dans la description pour fermer l'issue au merge.
- Pour les PR importantes, demander une review au binôme.
- Répondre aux commentaires avant de fusionner.

## Cycle de travail
1. Choisir une issue et passer sa carte à **In Progress**.
2. Créer la branche depuis `main` à jour.
3. Développer par petits commits.
4. Pousser la branche et ouvrir la PR (carte en **In Review**).
5. Corriger selon les retours, puis fusionner.
6. Supprimer la branche, vérifier que l'issue est fermée (carte en **Done**).

## Definition of Done
- Les critères d'acceptation de l'issue sont remplis.
- Les tests passent (en local et dans la CI).
- La documentation est mise à jour si nécessaire.
- Aucun secret ni donnée sensible dans les commits.
- La PR est relue (si importante) puis fusionnée.

## Relecture (peer review)
- Commentaires précis, respectueux, avec une proposition d'amélioration.
- Signaler aussi ce qui est bien fait.
- Vérifier : lisibilité, tests, sécurité, cohérence avec l'issue.
