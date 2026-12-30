# knitproof — guide de développement

## Commandes

- Installer : `uv sync`, puis `uv run pre-commit install`
- Tests : `uv run pytest`
- Lint : `uv run ruff check .` et `uv run ruff format --check .` (corriger : `uv run ruff check --fix .`, formater : `uv run ruff format .`)
- Contrats de couches : `uv run lint-imports`
- Types : `uv run mypy`
- Les hooks pre-commit et la CI lancent ces outils en `uv run --locked` : après un changement de dépendances dans `pyproject.toml`, lancer `uv lock`, sinon le commit est refusé ; après tout autre changement de `pyproject.toml`, `uv lock --check` le confirme.

## Principes d’architecture

- Le cœur de calcul et les validateurs sont du Python pur, testables sans appel à un modèle.
- Le LLM ne produit que des structures typées (Pydantic), jamais de nombres non vérifiés.
- Une valeur déduite d’un modèle ou d’une photo est une hypothèse, avec sa provenance.

## Couches

Détail et schéma dans `docs/architecture.md`, section 5. Les contrats vivent dans `[tool.importlinter]` de `pyproject.toml`.

| Couche | Rôle |
|---|---|
| `domain` | Modèles de données et invariants, aucune dépendance interne |
| `engine` | Calculs purs, ni fichier, ni réseau, ni modèle |
| `library` | Bibliothèques YAML sourcées |
| `llm` | Extraction par les modèles, jamais importé par `engine` |
| `sources` | Données externes (Ravelry), optionnelles |
| `app` | Cas d’usage, seul point d’entrée des portes |
| `cli`, `api`, `web` | Portes d’entrée, sans logique métier |
| `evals` | Données d’évaluation (cas, manifestes) ; les modèles de cas et la mesure vivent dans `app` (ADR 0035) |

- Une couche dépend de celles du dessous, jamais de celles du dessus ni de ses voisines de même niveau.
- `cli`, `api`, `web` et `evals` peuvent importer `domain`. Ils n’atteignent `engine`, `library`, `llm` et `sources` que par `app` (et `llm` pour `evals`).
- `cli` résout le chemin des données d’`evals` et le passe à `app` : `app` ne nomme jamais `evals`.
- Supprimer le paquet d’une couche casse volontairement le contrat : mettre à jour le contrat et l’architecture dans la même PR.

## Typage

- Annotations partout, tests compris ; `mypy --strict` sur `src` et `tests` (voir les ADR 0001 et 0012).
- Aucun `float` dans `engine` : `Decimal`.

## Code Python

Ce que ruff et mypy ne vérifient pas :

- Dans une classe : méthodes spéciales, puis publiques, puis privées ; l’appelant au-dessus de l’appelé ; jamais d’ordre alphabétique.
- Données métier : un modèle Pydantic, pas un `dict`.

## Tests

- TDD : un test qui échoue avant chaque comportement, avec pytest.
- Hypothesis pour les invariants du moteur.
- Les adaptateurs LLM se testent sans réseau.
- `tests/test_layer_contracts.py` prouve que les contrats mordent : ne jamais l’affaiblir.
- `tests/` n’a pas d’`__init__.py` : deux fichiers de test de même nom font échouer mypy (« Duplicate module »), donc des noms uniques.
- `tests/test_adr_format.py` et `tests/test_library_data.py` gardent le format des ADR et des données : ne jamais les affaiblir ; les exemptions d’ADR ne font que diminuer.

## Règles pour tous les agents

- Ne jamais modifier une valeur attendue d’un test ou d’une évaluation pour faire passer un résultat.
- Toute valeur de bibliothèque est sourcée, dans un YAML de `src/knitproof/library/data/` au format de son `README.md`.
- Aucun nombre venu d’un modèle sans passage par le moteur.
- Ne jamais assouplir un contrat import-linter ou une option mypy pour faire passer un changement.
- Dans `.claude/`, seuls `skills/` et `settings.json` sont versionnés ; jamais `.claude/plans/`.
- `.claude/settings.json` pré-autorise les lectures, les cinq contrôles, les commandes git locales, les commandes de worktree, les commandes herdr de `/orchestrate`, le push d’une branche de travail, `--force-with-lease` sur `feature/*` et les PR vers `develop`.
- L’agent commite sans validation, fait relire le diff par un agent neuf (voir `implement-slice`), pousse et ouvre une PR prête (pas de brouillon) vers `develop`. Il la merge dès qu’Isabelle a lancé le test de la PR et dit « ok », CI verte. Les cases producteur du ticket sont publiées dans Linear juste après l’ouverture de la PR, avant « In Review » (cadrage : à l’attente 2) ; les cases testeur et la DOD le sont après le « ok » d’Isabelle (voir `implement-slice`).
- Écrire dans Linear demande toujours un accord, sauf les changements de statut faits par les skills : « In Progress » quand `/plan-ticket` commence la planification, « In Review » quand `/implement-slice` a ouvert la PR et que la CI est verte ; et, seulement lancés par `/orchestrate`, le passage en « Attente Isabelle » avant une validation, hors test de la PR, et le retour après sa réponse. La validation unique d’un ticket de code vaut accord pour publier le ticket réaligné ; les cases producteur se publient sur preuve à l’ouverture de la PR, sans autre accord. Pour un cadrage (titre préfixé `[Cadrage]`), la validation qui précède la PR couvre la publication des cases producteur, du ticket réaligné et des tickets de suite (ADR 0022). Dans les deux cas, le « ok » d’Isabelle sur le test vaut accord pour les cases testeur et la DOD.
- `/orchestrate`, lancé dans une pane herdr, propose les tickets démarrables du cycle (`--max N`, 3 par défaut), puis lance chacun dans son worktree et sa pane ; un ticket occupe sa place jusqu’au merge ; au plus 2 cadrages à la fois, comptés dans N.
- Un ticket `[Cadrage]` suit un parcours court : sources et questions en une validation, plan court ni validé ni relu, brouillon d’ADR vérifié sur ses sources, une relecture du diff, puis une seconde validation qui regroupe ADR, constats et publication (voir `plan-ticket` et `implement-slice`).
- Commits sans mention d’un agent de code (Claude, Codex…) ; aucun lien de session dans une PR.

## Échanges avec Isabelle

- Ce qui est montré à Isabelle tient en 10 lignes au plus, en tableau quand il y a plusieurs éléments ; le détail reste dans `.claude/plans/`, cité par son chemin.
- Un sous-agent rend à la session 35 lignes au plus ; tout brief fixe sa limite sous ce plafond.
- Infos complètes mais concises, tableaux bienvenus ; ni récapitulatif ni précautions.
- Une question à Isabelle seulement si la réponse lui appartient : besoin, valeur métier, priorité, ou accord exigé ici. Sinon, l’agent retient un défaut, le marque « à confirmer » et le montre à la validation suivante.
- Un ticket de code a une seule validation d’Isabelle hors test de la PR, en fin de planification ; un cadrage en a deux (voir « Règles pour tous les agents »). Une question métier reste posée avant le travail. Comptent aussi comme exceptions les attentes d’`implement-slice` : « Rebase en worktree », point 2 (conflit arbitré avec Isabelle) et « Conditions d’arrêt », 2e puce (contrôle rouge corrigé avec Isabelle).

## Branches

- `main` est la production, `develop` l’intégration déployée sur la sandbox.
- Chaque ticket a sa branche, créée depuis `develop` et nommée comme la branche du ticket Linear.
- Une branche de travail revient sur `develop` par une PR ; `develop` passe sur `main` par une PR.
- Jamais de commit ni de push direct sur `main` ou `develop` : un ruleset GitHub le refuse.
- GitHub supprime la branche distante au merge ; en local, `git fetch -p` puis `git branch -d <branche>` (sans worktree ouvert : `git fetch -p` déplace les références distantes partagées et annule le lease des worktrees).
- Une PR ne merge que si la CI (`.github/workflows/ci.yml`) est verte ; `main` n’accepte que des PR depuis `develop`.
- Avec `/orchestrate`, chaque ticket a son worktree `../knitproof-<id>` ; `.claude/plans/` y est un lien vers le checkout principal.
- En worktree, une branche se rebase sur `origin/develop` juste avant le test, puis avant le merge si `develop` a avancé, et se pousse avec `--force-with-lease`, sur `feature/*` seulement ; seules `develop` et `main` sont contrôlées comme cibles, une refspec vers un autre nom n’est pas refusée. Sans conflit et CI reverte, le « ok » d’Isabelle tient ; conflit résolu, nouveau « ok ».
- Vérifier la branche courante (`git branch --show-current`) juste avant chaque commit.

## Conventions

- Code et identifiants en anglais ; documentation et commits en français.
- Apostrophe typographique (’) et guillemets français (« ») dans tout texte.
- Commits courts, à l’impératif, 72 caractères maximum.
- Décisions structurantes : un ADR dans `docs/adr/`.
- Une PR qui change un écran montre ses captures, au format téléphone, dans sa description (décision d’Isabelle, 27/12/2026).
- Chaque PR met à jour le README et `docs/` quand elle change un comportement, une commande, une installation, un process ou une décision. Une doc en retard sur le code est un bug.
