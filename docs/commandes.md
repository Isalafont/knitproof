# Commandes et développement

Détail des commandes de knitproof, de l’organisation du code et de la contribution. Le README en donne l’essentiel.

## Organisation du code

`domain` et `engine` portent le modèle de patron, le calcul du bonnet et la vérification des comptes de mailles ; `app` et `cli` portent les commandes `knitproof calc`, `knitproof verify` et `knitproof eval` ; `web` porte l’écran de calcul (voir « Ouvrir l’écran de calcul ») ; `llm` porte la configuration, la fabrique d’agents et l’appel de sortie structurée (voir « Modèles ») ; les autres paquets de `src/knitproof/` sont vides pour l’instant. Ils fixent les contrats de couches, que `uv run lint-imports` vérifie. Les deux exemples de la section « Ce que ça donne » vivent dans `examples/` ; leurs sorties de référence vivent dans `examples/sorties/` et un test garde les blocs du README contre elles (balise `<!-- sortie : … -->` avant chaque bloc). Les patrons synthétiques justes vivent dans `examples/synthetiques/`, et la CI les vérifie tous.

## Données Ravelry

Pour les données Ravelry, copier `.env.example` en `.env` et y renseigner ses identifiants d’API. Le fichier `.env` n’est jamais versionné.

## Modèles

La couche `llm` appelle Anthropic, Mistral, OpenAI, OpenRouter, Kimi (Moonshot AI) et un modèle local (Ollama) par pydanticAI ([ADR 0033](adr/0033-anthropic-et-mistral-en-direct.md), [ADR 0034](adr/0034-openai-openrouter-kimi-et-modele-local.md)). Les variables se lisent dans l’environnement ; `.env.example` les liste, sans valeur.

| Variable | Rôle |
|---|---|
| `ANTHROPIC_API_KEY`, `MISTRAL_API_KEY`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `MOONSHOTAI_API_KEY` | clé du fournisseur, obligatoire pour lui |
| `KNITPROOF_ANTHROPIC_MODEL`, `KNITPROOF_MISTRAL_MODEL`, `KNITPROOF_OPENAI_MODEL`, `KNITPROOF_OPENROUTER_MODEL`, `KNITPROOF_MOONSHOTAI_MODEL` | identifiant figé du modèle, obligatoire ; `-latest` refusé |
| `KNITPROOF_ANTHROPIC_BASE_URL`, `KNITPROOF_MISTRAL_BASE_URL`, `KNITPROOF_OPENAI_BASE_URL` | adresse de l’API, facultative |
| `KNITPROOF_OPENROUTER_HOST` | slug OpenRouter de l’hébergeur unique, obligatoire pour OpenRouter (`provider[/variant][/region][/tier]`, par exemple `deepinfra`), copié sur la page du modèle ; aucun repli ; la trace garde le nom que rend la réponse, qui peut différer du slug ; `KNITPROOF_OPENROUTER_BASE_URL` est refusée |
| `KNITPROOF_OLLAMA_MODEL`, `KNITPROOF_OLLAMA_BASE_URL` | modèle local : nom avec étiquette explicite (`qwen3:8b`, ni `:latest` ni nom sans étiquette) et adresse, obligatoires ; aucune clé |
| `KNITPROOF_MOONSHOTAI_BASE_URL` | adresse de Kimi, facultative ; `https://api.moonshot.ai/v1` par défaut, `https://api.moonshot.cn/v1` pour une clé de la console chinoise |
| `KNITPROOF_LLM_TEMPERATURE` | entre 0 et 1, facultative |
| `KNITPROOF_ANTHROPIC_TEMPERATURE`, `KNITPROOF_MISTRAL_TEMPERATURE`, `KNITPROOF_OPENAI_TEMPERATURE`, `KNITPROOF_OPENROUTER_TEMPERATURE`, `KNITPROOF_MOONSHOTAI_TEMPERATURE`, `KNITPROOF_OLLAMA_TEMPERATURE` | température du fournisseur, facultative ; prime sur la globale, même vide ; `omit` n’envoie aucune température |
| `KNITPROOF_LLM_RETRIES` | relances de sortie, obligatoire (0 ou plus) |
| `KNITPROOF_LLM_HTTP_RETRIES` | réessais après une erreur passagère (429, 5xx), obligatoire (0 ou plus) |
| `KNITPROOF_LLM_HTTP_WAIT` | attente avant le premier réessai, en secondes, obligatoire (de 0 à 60) ; elle double à chaque réessai |

La température est facultative parce que certains modèles la refusent : Sonnet 5.5 répond 400 si `temperature` est posé ([doc Anthropic](https://platform.claude.com/docs/en/models/sonnet-5-5/overview)) et pydanticAI la retire pour Opus 4.7, 4.8, 5 et 5.5 ([doc pydanticAI](https://pydantic.dev/docs/ai/models/anthropic/)). Absente, rien n’est envoyé. Les modèles de raisonnement d’OpenAI peuvent aussi refuser `temperature`, Kimi en direct aussi (non prouvé, à prouver par l’appel `live`) ; Kimi K3.1 Pro par OpenRouter a accepté 0 le 17/11/2026.

`uv run pytest` n’appelle jamais un fournisseur : les requêtes réelles sont interdites en test. L’appel de contrôle, un par fournisseur, se lance à la main :

```sh
uv run --env-file .env pytest -m live -k anthropic
uv run --env-file .env pytest -m live -k mistral
uv run --env-file .env pytest -m live -k openai
uv run --env-file .env pytest -m live -k openrouter
uv run --env-file .env pytest -m live -k moonshotai
uv run --env-file .env pytest -m live -k ollama
```

Kimi : créer un compte sur platform.kimi.ai ; la recharge minimale est de 1 $.

Modèle local : installer Ollama, puis `ollama pull` avec un nom à étiquette explicite (par exemple `ollama pull qwen3:8b`), et renseigner `KNITPROOF_OLLAMA_BASE_URL=http://localhost:11434/v1`.

## Mesurer « LLM seul » et « knitproof »

`knitproof eval` interroge chaque entrée de `--models`, 3 fois par cas, avec le prompt figé `baseline-cast-on-v1`, et juge chaque réponse par le moteur : le tour fini du montage rendu doit tomber à ±1 cm du tour visé ([ADR 0035](adr/0035-ligne-de-base-llm-seul.md)). Une réponse `null` ou refusée est une abstention, juste seulement sur un cas qui attend l’abstention (aucune jauge). À chaque passage, un second appel fait lire la demande par le modèle (prompt `request-reading-v1`, `BeanieReading`) ; le code la convertit en entrées du moteur, qui calcule le montage, jugé de la même façon ([ADR 0040](adr/0040-lecture-de-la-demande-et-colonne-knitproof.md)). Une lecture incomplète (tête, bord, écart ou tour fini manquant, ou écart et tour fini lus ensemble) est une abstention.

```sh
uv run --env-file .env knitproof eval --split dev --models anthropic,openrouter,ollama
```

- `--split` : `dev` (5 cas et l’exemple, N = 18) ou `test` (15 cas, N = 45) ; ne lancer `test` qu’après le gel du prompt.
- `--models` : des entrées `fournisseur[:modèle][@hébergeur]` séparées par des virgules. Fournisseurs : `anthropic`, `mistral`, `openai`, `openrouter`, `moonshotai`, `ollama`. On coupe au dernier `@` (l’hébergeur, OpenRouter seulement), puis au premier `:` : le reste est le modèle, étiquette Ollama ou suffixe OpenRouter compris (`ollama:qwen3:8b`, `openrouter:x:free`). Sans modèle, c’est `KNITPROOF_<P>_MODEL` ; sans hébergeur, `KNITPROOF_OPENROUTER_HOST`. Une entrée se définit par son fournisseur, son modèle et son hébergeur résolus : `openrouter` et `openrouter:<modèle de .env>` sont le même doublon, refusé. Un modèle vide après `:`, un hébergeur vide après `@`, un `@` hors OpenRouter ou un fournisseur inconnu sont refusés, avec l’entrée tapée dans le message. La température reste une par fournisseur : deux modèles OpenRouter partagent `KNITPROOF_OPENROUTER_TEMPERATURE`. Les variantes `:nitro` et `:floor` changent le routage ; leur effet avec `@hébergeur` n’est pas documenté ([variantes OpenRouter](https://openrouter.ai/docs/guides/routing/model-variants)). Exemple : `--models openrouter:mistralai/mistral-small-3.2-24b-instruct@parasail/bf16,openrouter:moonshotai/kimi-k3.1-pro@moonshotai,ollama:qwen3:8b`.
- `--results` : dossier du résultat, `evals/results` par défaut. Le YAML `AAAA-MM-JJTHHMM-<split>.yaml` n’écrase jamais un fichier.
- Chaque entrée demande une température explicite, `KNITPROOF_<P>_TEMPERATURE` ou, à défaut, `KNITPROOF_LLM_TEMPERATURE`, à `0` ou `omit` (modèle qui la refuse : Sonnet 5.5 ; Kimi en direct, non prouvé ; Kimi K3.1 Pro par OpenRouter a accepté 0 le 17/11/2026) ; toute autre valeur est refusée.
- Sortie : une ligne par entrée, nommée `fournisseur:modèle[@hébergeur]` : `LLM seul k/N [bas ; haut]` (intervalle de Wilson à 95 %), `knitproof k/N [bas ; haut]`, `lecture k/N` (champs attendus lus exactement), `inventés n` (champs lus alors que l’attendu est vide) et les abstentions des deux colonnes. Les résultats d’avant CLA-200 n’ont que la première colonne. Code 0 si la mesure est faite, 3 si la configuration est invalide ou si le fournisseur répond par une erreur : aucun YAML partiel n’est écrit (règle d’arrêt de CLA-188).
- Reprise (CLA-203, [ADR 0037](adr/0037-reprise-d-une-mesure-interrompue.md)) : chaque passage (les deux appels ensemble : si le second échoue, le premier est refait à la reprise) est écrit, avec sa lecture, dans `<horodatage>-<split>.partial.jsonl` du dossier des résultats avant l’appel suivant ; le journal naît au premier passage. Après un arrêt (429 épuisé, quota épuisé, 400, 401…), le message nomme le journal : `--resume <journal>` n’appelle que les passages absents, garde `measured_on`, le nom du YAML et le `at` de chaque passage du premier lancement, puis écrit le YAML daté et supprime le journal. Un journal dont le prompt, les passages, le split, les cas ou les entrées `--models` diffèrent est refusé avant tout appel, en nommant le champ (code 3) ; l’ordre des entrées de `--models` doit être le même que celui du premier lancement. Un YAML daté déjà présent est refusé avant tout appel. Une ligne finale coupée est ignorée. `--resume` : chemin du journal ; il n’est pas versionné (`*.partial.jsonl`).
- Réessai (CLA-197, [ADR 0036](adr/0036-reessai-sur-erreur-passagere.md)) : une réponse 429 ou 5xx est réessayée, au plus `KNITPROOF_LLM_HTTP_RETRIES` fois ; les réessais propres aux SDK sont coupés. L’attente est `KNITPROOF_LLM_HTTP_WAIT` × 2^(essai − 1), portée au `Retry-After` du fournisseur s’il est plus long, et plafonnée à 60 s : avec 3 réessais et 2 s, 2 + 4 + 8 = 14 s au pire par appel. Les essais épuisés arrêtent la mesure (code 3, fournisseur et nombre d’essais nommés) ; tout autre statut (400, 401, 404…) n’est appelé qu’une fois. Chaque passage consigne ses `attempts`, et sa latence ne compte que l’essai qui répond. Les essais épuisés lèvent `TransientCallError`.
- Quota (CLA-204, [ADR 0038](adr/0038-arret-sur-quota-epuise.md)) : un 429 d’Anthropic dont `error.details.error_code` vaut `enforced_spend_limit_reached` (plafond de dépense atteint) n’est jamais réessayé : `QuotaExhaustedError`, mesure arrêtée sur « anthropic : quota épuisé » (code 3), reprise possible par `--resume`. Les autres fournisseurs, dont OpenRouter, gardent le réessai d’un 429 de débit ; un 429 `ramp_limit_exceeded` aussi.

### Réglages mesurés

Chaque valeur est relue dans le YAML du résultat, sauf l’hébergeur demandé, noté par la session : les mesures d’avant CLA-199 ne le consignent pas.

| Date | Fournisseur : modèle | Hébergeur demandé | Hôte rendu | T | k/N | Résultat |
|---|---|---|---|---|---|---|
| 17/11/2026 | ollama : qwen3:8b | — | — | 0 | 18/18 | `evals/results/2026-11-17T1409-dev.yaml` |
| 17/11/2026 | openrouter : mistralai/mistral-small-3.2-24b-instruct | mistral/eu (`.env`, lu par la session) | Mistral | 0 | 10/18 | `evals/results/2026-11-17T1428-dev.yaml` |
| 17/11/2026 | anthropic : claude-opus-5-5 | — | — | non envoyée | 18/18 | `evals/results/2026-11-17T1428-dev.yaml` |
| 17/11/2026 | openrouter : mistralai/mistral-large-2512 | mistral/eu | Mistral | 0 | 15/18 | `evals/results/2026-11-17T1435-dev.yaml` |
| 17/11/2026 | openrouter : moonshotai/kimi-k3.1-pro | moonshotai | Moonshot AI | 0 | 18/18 | `evals/results/2026-11-17T1528-dev.yaml` |
| 17/11/2026 | openrouter : mistralai/mistral-small-3.2-24b-instruct | mistral/eu (`.env`, lu par la session) | Mistral | 0 | 9/18 | `evals/results/2026-11-17T1443-dev.yaml` |
| 17/11/2026 | ollama : qwen3:8b | — | — | 0 | 18/18 | `evals/results/2026-11-17T1443-dev.yaml` |
| 17/11/2026 | anthropic : claude-opus-5-5 | — | — | non envoyée | 18/18 | `evals/results/2026-11-17T1443-dev.yaml` |
| 17/11/2026 | openrouter : mistralai/mistral-small-3.2-24b-instruct | mistral/eu (`.env`, lu par la session) | Mistral | 0 | 10/18 | `evals/results/2026-11-17T1458-dev.yaml` |
| 17/11/2026 | ollama : qwen3:8b | — | — | 0 | 18/18 | `evals/results/2026-11-17T1458-dev.yaml` |
| 20/11/2026 | anthropic : claude-opus-5-5 | — | — | non envoyée | 45/45 | `evals/results/2026-11-20T1813-test.yaml` |
| 20/11/2026 | openrouter : mistralai/mistral-large-2512 | mistral/eu | Mistral | 0 | 37/45 | `evals/results/2026-11-20T1815-test.yaml` |
| 20/11/2026 | openrouter : mistralai/mistral-small-3.2-24b-instruct | parasail/bf16 | Parasail | 0 | 12/45 | `evals/results/2026-11-20T1817-test.yaml` |
| 20/11/2026 | openrouter : moonshotai/kimi-k3.1-pro | moonshotai | Moonshot AI | 0 | 45/45 | `evals/results/2026-11-20T1820-test.yaml` |

Les lignes `test` sont quatre mesures, une par modèle. La mesure `test` de `ollama : qwen3:8b` est interrompue (délai HTTP de 600 s dépassé au 3e passage de `bonnet-ado-fille-cotes-2-2`) : son journal `evals/results/2026-11-20T1834-test.partial.jsonl` reste local, pour une reprise par `--resume` après le ticket de suite.

Première mesure des deux colonnes sur `dev` (23/11/2026, CLA-200, prompt de lecture `request-reading-v1` figé sans mise au point, N = 18 par colonne, `evals/results/2026-11-23T1547-dev.yaml`) :

| Entrée | LLM seul | knitproof | Lecture juste | Inventés | Abstentions (knitproof) |
|---|---|---|---|---|---|
| anthropic : claude-opus-5-5 | 18/18 | 18/18 | 183/183 | 0 | 0 |
| openrouter : mistralai/mistral-large-2512 (mistral/eu) | 15/18 | 14/18 | 173/183 | 6 | 4 |
| openrouter : mistralai/mistral-small-3.2-24b-instruct (parasail/bf16) | 9/18 | 17/18 | 171/183 | 0 | 1 |
| openrouter : moonshotai/kimi-k3.1-pro (moonshotai) | 18/18 | 18/18 | 183/183 | 0 | 0 |

## Calculer un bonnet

La commande `knitproof calc` lit une demande YAML (format décrit dans [`docs/architecture.md`](architecture.md), section 9), applique l’aisance, calcule le plan du bonnet, contrôle le montage proposé et les aiguilles, puis rend un rapport unique sur stdout.

```sh
uv run knitproof calc examples/bonnet-3-ans.yaml
```

Le code de sortie dit le résultat, et ne se lit pas comme celui de `verify` :

- `0` : un plan est calculé, avec ou sans alerte ou rejet dans le rapport ;
- `1` : des questions restent en attente (par exemple, pas de jauge en rangs, ou un échantillon d’état de blocage inconnu), pas de plan ; les questions sortent sur stdout, après le montage dès que la jauge est retenue (donc pas tant que l’état de blocage reste inconnu) ;
- `2` : erreur d’usage (fichier non précisé), message sur stderr ;
- `3` : fichier absent, illisible ou invalide (clé inconnue, nombre trop grand), message sur stderr, sans trace Python.

Pour `verify`, `1` veut dire « au moins un constat ».

Le bord, le corps et la calotte sortent en rangs et en cm. La hauteur du corps se mesure depuis le montage, revers déplié. Sans rangs mesurés par la personne, ceux du bord et du corps sont « estimés », avec leur source (patron cité ou étiquette) : la mesure en cm est alors la plus sûre. À plat, finir le corps par un rang envers, le plus proche de la hauteur donnée : la calotte commence à l’endroit.

Les tailles d’aiguilles s’écrivent « 4 mm », « US 6 » ou « US 6 (4 mm) » ; le texte rendu garde la notation saisie et donne les mm de la table, « À VÉRIFIER » sur l’emballage. L’âge, le fil et la fibre ne sont pas lus : leur résolution revient à un ticket de suite et à CLA-121. La jauge se résout : échantillon bloqué, puis non bloqué (« À VÉRIFIER »), puis étiquette (`label_gauge`, « À VÉRIFIER ») ; un échantillon d’état de blocage inconnu (`unknown_blocking`) pose la question « Ton échantillon a-t-il été mesuré après lavage (blocage) ou avant ? » (code et choix affichés sous la question) ; on y répond par une décision de la demande ([ADR 0039](adr/0039-repondre-a-une-question-par-une-decision.md)), ou en renommant la clé.

```yaml
decisions:
  - question: gauge_blocking_unknown
    choice: après lavage        # ou : avant lavage
    decided_on: 2026-11-23      # la date est saisie, jamais lue sur l’horloge
    reason: mesuré après un lavage   # facultatif
```

« après lavage » compte la mesure comme bloquée ; « avant lavage » la compte comme non bloquée, « À VÉRIFIER ». Le rapport cite la décision (bloc « CHOIX », date au format jj/mm/aaaa, « Décidé par : votre choix », « source : votre choix » sur la ligne « Échantillon »). Une option inconnue, une décision sans question posée et une décision sur une question qui ne se répond pas par une décision (par exemple `crown_odd_stitches`) sortent en code 3, en nommant la question.

## Ouvrir l’écran de calcul

```sh
uv run uvicorn knitproof.web.server:app
```

La page s’ouvre sur `http://127.0.0.1:8000`. Elle pose cinq questions et propose le reste du modèle, que l’on peut changer ; le calcul est celui de `knitproof calc` ([ADR 0041](adr/0041-ecran-de-calcul-en-html-pour-la-v1.md)). Elle marche sans JavaScript, ne charge rien d’un autre site et n’enregistre aucune réponse.

- Sans rangs saisis, un échantillon de 20 à 24 mailles pour 10 cm reçoit les 30 rangs pour 10 cm de DROPS Children 49-25, signalés « Rangs estimés ». Hors de cette plage, la page donne le montage et demande les rangs.
- Des aiguilles droites donnent un bonnet à plat : lisières comprises dans le montage, corps fini par un rang envers, couture.
- L’étape « Calotte » place les marqueurs et les deux diminutions en miroir, résume leur rythme, explique les points dans un glossaire et déplie le détail rang par rang, tel que le moteur le donne ([ADR 0019](adr/0019-calotte-du-bonnet.md), [ADR 0042](adr/0042-diminutions-en-miroir.md)).
- Le tour de tête et les hauteurs s’écrivent en cm, à la virgule ou au point, avec une décimale au plus.

`tests/test_web_browser.py` ouvre la page dans un vrai navigateur : clavier, axe-core, largeur de 320 px, texte à 200 %, taille des cibles. Il utilise le Chrome installé, ou le navigateur que désigne `KNITPROOF_BROWSER` (chemin de l’exécutable). Sans navigateur, ces tests sont sautés en local et échouent en CI.

## Vérifier un patron YAML

La commande `knitproof verify` vérifie les comptes de mailles d’un fichier au format décrit dans [`docs/architecture.md`](architecture.md), section 9. Un patron réel se range dans `local-patterns/`, que git ignore : il ne quitte pas votre machine et aucun test de la CI ne le lit.

```sh
uv run knitproof verify local-patterns/mon-bonnet.yaml
```

Le rapport sort sur stdout. Le code de sortie dit le résultat :

- `0` : aucun constat ;
- `1` : au moins un constat, rapporté sur stdout ;
- `2` : erreur d’usage (par exemple, fichier non précisé), message sur stderr ;
- `3` : fichier absent, illisible ou invalide, message sur stderr, sans trace Python.

Les comptes (`cast_on`, `work`, `times`, `start`, `end`, `stated_count`) sont des entiers nus : une chaîne, un nombre à virgule ou un booléen rend le patron invalide (code 3).

Pour vérifier plusieurs fichiers d’un coup, un test à la demande lit ceux que désigne `KNITPROOF_PATTERNS`. Depuis la racine du dépôt, un fichier, puis tous ceux d’un dossier (motif glob, entre apostrophes pour que le shell ne le développe pas) :

```sh
KNITPROOF_PATTERNS=local-patterns/mon-bonnet.yaml uv run pytest tests/test_pattern_files.py
KNITPROOF_PATTERNS='local-patterns/*.yaml' uv run pytest tests/test_pattern_files.py
```

Lire le résultat :

- `1 passed` : aucun constat, chaque compte annoncé est celui que calcule le moteur.
- `1 failed` : une ligne par constat, le fichier, puis le même bloc que `knitproof verify`, avec le rang. Par exemple, sur `examples/bonnet-erreur-rang-33.yaml` : `Rang 33 — nombre de mailles incohérent`, puis `Annoncé : 89 m · Calculé : 90 m`. Pour un `repeat_not_fitting`, le bloc donne les mailles laissées par le rang précédent et celles que consomment les opérations ; la simulation s’arrête à ce rang.
- Un motif qui ne trouve aucun fichier, ou un fichier invalide (opération inconnue, clé en trop), échoue avec la raison.
- Sans la variable, le test est sauté (`1 skipped`) : `uv run pytest` ne lit jamais `local-patterns/`. Préfixer la commande, ne pas exporter la variable.

Limites :

- Seules `work`, `k2tog`, `ssk`, `m1` et `repeat` sont prises en charge ; les diminutions des patrons synthétiques sont toutes écrites en `k2tog`. Un fichier qui emploie une autre opération est rejeté, et ce rejet ne prouve pas une erreur de calcul.
- Le multiple du point (côtes 2/2…) n’est pas vérifié : la commande et le test comptent les mailles, ils ne contrôlent pas le montage. `knitproof calc` calcule et contrôle le montage d’un seul point (multiple et reste saisi), au plus proche, en dessous en cas d’égalité ; `knitproof verify` ne le vérifie pas. Le rang d’ajustement entre bord et corps (ADR 0025) n’est exposé par aucune commande.
- Les tailles d’aiguilles de deux systèmes (US, UK, japonais, mm) ne sont pas converties : le moteur avertit qu’il ne peut pas les comparer, sauf si leur taille en mm est connue des deux côtés (écrite en mm, ou saisie à côté d’une autre notation). `knitproof calc` signale la différence entre l’échantillon et le projet (`swatch_needle_mismatch`) ; `verify` ne compare pas les aiguilles.
- Après un `repeat_not_fitting`, les comptes annoncés suivants ne sont pas comparés ([ADR 0013](adr/0013-format-yaml-fige-et-poursuite-sur-le-compte-calcule.md)).
- Seuls les comptes de mailles sont vérifiés : ni mesures, ni échantillon.

Les patrons synthétiques justes de `examples/synthetiques/` sont vérifiés par la CI à chaque `uv run pytest`, sans variable.

## Contribuer

- GitHub supprime la branche distante au merge ; en local, `git fetch -p` puis `git branch -d <branche>` (sans worktree ouvert : `git fetch -p` déplace les références distantes partagées et annule le lease des worktrees).
- ruff vérifie aussi le nommage (`N`), le style pytest (`PT`), ses propres règles (`RUF`) et les nombres magiques dans `src/` (`PLR2004`) ; l’apostrophe typographique et les espaces insécables sont permis. mypy refuse `Any` ([ADR 0012](adr/0012-interdire-any-avec-mypy.md)). Les conventions que les outils ne vérifient pas sont dans `AGENTS.md`.
