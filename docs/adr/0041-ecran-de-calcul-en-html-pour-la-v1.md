# ADR 0041 — Écran de calcul en HTML pour la v1

Amende l’[ADR 0006](0006-portes-http-fastapi-et-react-aria.md) (React et API JSON reportés en v2) et l’[ADR 0024](0024-aisance-du-bonnet.md) (point 4) ; complète l’[ADR 0028](0028-rangs-du-bonnet-et-bonnet-a-plat.md) pour les rangs non mesurés.

## Contexte

Le moteur calcule le bonnet, mais aucune tricoteuse ne peut l’essayer : il faut un terminal et du YAML. L’écran prévu demandait une API et une seconde application React avant le premier essai. Un formulaire et un résultat n’en ont pas besoin.

## Décision

Décisions d’Isabelle du 27/12/2026.

1. **HTML rendu par FastAPI.** La v1 est un parcours de calcul en français, d’abord pour mobile, en gabarits Jinja découpés en composants. Il marche sans JavaScript. L’API JSON, React et l’anglais forment la v2.
2. **Cinq questions, le reste proposé** : pour qui, tour de tête, mailles pour 10 cm, échantillon lavé ou non, taille des aiguilles. L’échantillon est en jersey, et la question le dit.
3. **Une valeur proposée s’applique si la personne ne la change pas.** Elle est montrée avant le calcul, modifiable, et marquée « Proposé » ou « Référence », jamais « Votre choix ». La porte YAML garde ses questions et ses décisions (ADR 0039).
4. **Rangs non mesurés** : la jauge en rangs de DROPS Children 49-25 sert d’estimation, « À VÉRIFIER », si l’échantillon est proche de celui du patron. Sinon l’écran donne le montage et demande les rangs.

| Valeur proposée | Retenue | Données |
|---|---|---|
| Revers, côtes, aiguilles | 5 cm replié, 2/2, double pointe | `0041-modele-propose.yaml` |
| Rangs | 30 rangs / 10 cm, pour 20 à 24 m / 10 cm | `0041-jauge-en-rangs.yaml` |
| Hauteur | ligne choisie de la table Knit Picks, hors prématurés | ADR 0020, ADR 0031 (point 7) |
| Serrage | −5 %, jamais demandé en pourcentage | ADR 0031 |

## Alternatives écartées

- **React dès la v1** : plus demandé sur un CV, mais une seconde application avant tout essai réel.
- **DROPS 49-25 pour tout échantillon** : avec une laine épaisse, la calotte serait fausse de plusieurs centimètres.
- **Formulaire complet, sans valeurs proposées** : quatorze réponses, trop pour une première visite.

## Conséquences

- `web` importe `app` et `domain` seulement ; il met en forme et ne calcule rien.
- Les origines vivent dans `app`, à côté de la demande : le format YAML de `calc` ne change pas.
- Rien n’est conservé côté serveur.
