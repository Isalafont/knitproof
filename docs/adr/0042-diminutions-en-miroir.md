# ADR 0042 — Diminutions de la calotte en miroir

Amende l’[ADR 0019](0019-calotte-du-bonnet.md) (règles 1, 2 et 4) et l’[ADR 0028](0028-rangs-du-bonnet-et-bonnet-a-plat.md) (règle 5).

## Contexte

La calotte plaçait 8 `k2tog` à intervalles réguliers : toutes les diminutions penchaient à droite, et les intervalles étaient inégaux dès que le compte n’était pas multiple de 8. En voyant l’écran, Isabelle a refusé cette répartition : un bonnet diminue à droite et à gauche, « pour que ça soit beau ».

## Décision

Décisions d’Isabelle du 28/12/2026, sur schéma.

1. **Quatre lignes.** Les 8 diminutions se groupent par deux autour de 4 lignes, avec 2 mailles entre les deux. Avant la ligne : `k2tog`, qui penche à droite. Après : `ssk`, qui penche à gauche.
2. **Quart.** Le rang commence sur une ligne. D’une ligne à la suivante : 1 m, `ssk`, le milieu, `k2tog`, 1 m.
3. **Reste.** Il se répartit entre les 4 quarts par la formule de l’ADR 0019, avec 4 au lieu de 8. En côtes 2/2, les quarts sont toujours égaux.
4. **Inchangé.** 8 diminutions par rang, rythme, nombre de rangs, comptes, seuils, et `k2tog` partout au dernier rang.
5. **Rang d’ajustement.** Il garde sa répartition (ADR 0025).
6. **À plat.** Même placement hors lisières, `ssk` et `k2tog` à l’endroit seulement.

Sur l’écran, en français : « 2 ens. » et « surjet simple », expliqués dans un glossaire. La version anglaise (v2) écrira tous les termes en anglais, `k2tog` et `ssk` ; son glossaire décrira le geste du `ssk` (2 mailles glissées, puis tricotées ensemble par le brin arrière), pas celui du surjet simple.

`ssk` entre dans les opérations du domaine : il consomme 2 mailles et en produit 1. `verify` l’accepte aussi.

## Comparaison

Lus le 28/12/2026, sans en faire une source de la règle :

- [DROPS 242-22](https://www.garnstudio.com/pattern.php?id=11639&cid=8) : `k2tog`, 4 m autour du marqueur, puis une diminution à gauche par maille glissée passée par-dessus ; 3 marqueurs, tous les 2 rangs.
- [DROPS 260-24](https://www.garnstudio.com/pattern.php?id=12435&cid=8) : 1 maille diminuée de chaque côté d’une maille centrale ; 3 marqueurs, tous les 2 rangs.

## Alternatives écartées

- Une maille au milieu de la ligne : ligne plus fine, écartée sur schéma.
- Huit points espacés, une diminution à droite puis une à gauche : pas de ligne nette.
- « ssk » sur l’écran français : un terme anglais à côté de « 2 ens. ». Le glossaire décrit le surjet simple par maille glissée passée par-dessus ; mêmes comptes et même penchant que `ssk`.

## Conséquences

- `CrownRule` refuse un nombre impair de diminutions, et un seuil de dernier rang qui laisserait moins de 6 mailles par quart.
