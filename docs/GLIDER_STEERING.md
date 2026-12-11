# Purist — piloter un vrai glider

> Recherche menée avec le moteur C du jeu (B3/S23). Objectif : un mode Purist
> qui reste **du Jeu de la Vie pur**, sans re-seed ni téléportation.

## 1. Le problème

Un glider ne se pilote pas : sa direction est fixée par sa phase. Pour tourner,
il faut modifier réellement le motif avec des cellules, puis laisser B3/S23
faire le reste.

Question testée : **une seule cellule suffit-elle ?**

### Résultat de la recherche

- Une cellule ajoutée à n'importe quelle position autour du glider, à
  n'importe quelle génération testée (0 à 12), ne produit **pas** de virage
  propre à 90° après 48 générations.
- Une cellule **retirée** ne produit pas non plus de virage propre.
- Un domino (2 cellules) ou un bloc 2×2 ne produit pas de virage propre dans
  les fenêtres testées.
- **Un L de 3 cellules fonctionne** : le glider repart à 90° en 2 générations,
  avec exactement 5 cellules, sans débris.

Autrement dit : l'idée « poser une cellule au bon endroit » est la bonne, mais
il faut un **petit motif de 3 cellules** (une « fin » de virage), pas une
cellule seule.

## 2. Recette validée

Glider de référence, ancre `(0,0)`, cap **sud-est** :

```
.O.
..O
OOO
```

Coordonnées : `(1,0) (2,1) (0,2) (1,2) (2,2)`.

### Étapes

1. Avancer d'**une génération**. Le glider devient :
   `(0,1) (1,2) (1,3) (2,1) (2,2)`.
2. Poser une fin en **L** sur les trois cellules :
   `(2,3) (3,2) (3,3)`.
3. Avancer de **deux générations**. Le motif est alors un glider de 5 cellules
   orienté **sud-ouest** ; sur les 4 générations suivantes, son centre se
   déplace de `(-1, +1)`.

Forme finale normalisée :
`(0,0) (0,1) (1,1) (1,2) (2,0)`.

C'est un vrai virage Life : la fin est consommée, le glider continue, il n'y a
ni téléportation ni changement de règle.

### Variantes

- Une rotation de 90° du glider et de la fin donne les autres caps.
- Le miroir de la fin donne le virage dans l'autre sens.
- Le jeu peut précalculer une table `(phase, cap) -> cellules de la fin` et
  afficher un fantôme de 3 cellules pendant la fenêtre valide.

## 3. Gameplay proposé pour le mode Purist

### Avatar

- Le joueur est un **vrai glider** (5 cellules), pas un vaisseau 5×5.
- Il avance automatiquement à c/4 (une case toutes les 4 générations à 30 Hz).
- Aucun déplacement libre, aucun re-seed, aucune téléportation.
- La caméra suit le glider ; le serveur identifie le motif pour le HUD et le
  scoring, mais la physique reste celle de la grille.

### Virage

- Pendant une **fenêtre d'une génération**, le jeu affiche un fantôme de fin
  (3 cellules) à l'endroit exact où la poser.
- Le joueur clique pour poser la fin ; `A`/`D` (ou `Q`/`E`) choisit le sens
  gauche/droite (fin miroir).
- Si le timing et la position sont corrects : virage à 90° en 2 générations.
- Si le joueur se trompe : le glider peut mourir, dévier ou laisser des débris.
  C'est du vrai Life, pas une animation scriptée.
- Coût : 3 cellules / 10 énergie, recharge 2 s. La fin est consommée.

### Combat et sabotage

Le mode Purist ne tire pas de projectiles artificiels. Les interactions sont
des motifs réels :

- un joueur peut poser une cellule ou une fin pour dévier un glider adverse ;
- les collisions de gliders s'annihilent ;
- les **guns** (Gosper) produisent de vrais gliders ;
- les **eaters** absorbent, les blocs et réflecteurs dévient ;
- un vaisseau détruit laisse des débris qui deviennent du terrain.

Cela ouvre plusieurs formats :

- **Duel** : deux gliders, le dernier survivant gagne.
- **Course** : checkpoints à atteindre en enchaînant les virages.
- **Survie** : éviter des guns et des eaters, tenir le plus longtemps.
- **Combat Purist** : construire un gun et détruire celui de l'adversaire.

L'Arcade reste le mode shooter accessible ; le Purist est le mode « vrai Life ».

## 4. Pourquoi c'est plus proche du Jeu de la Vie

- Une seule règle : B3/S23.
- Toutes les actions sont des cellules.
- Le vaisseau est un motif réel, pas une entité qui se déplace hors grille.
- Les virages sont des réactions cellulaires, pas des changements d'état.
- Les erreurs ont des conséquences réelles (mort, débris, déviation).

## 5. Questions à trancher

1. Faut-il imposer le clic sur le fantôme, ou accepter un placement libre
   (plus difficile, plus « pur ») ?
2. Fenêtre d'une génération ou de deux générations (plus accessible) ?
3. Coût en énergie ou en « cellules disponibles » ?
4. Le mode Purist doit-il avoir des guns construits, ou rester un duel de
   gliders sans tir ?
5. Comment gérer un glider détruit : respawn au centre, nouvelle vague, ou
   élimination ?
6. Faut-il ajouter le LWSS (vaisseau horizontal) comme second vaisseau Purist ?

## 6. Reproduction

La recette est couverte par `server/tests/test_steering.py` : le test pose le
glider, avance d'une génération, ajoute la fin, avance de deux générations et
vérifie 5 cellules + un déplacement `(-1, +1)`. Il utilise le moteur C, pas une
simulation Python, pour garantir que la règle réelle du jeu est utilisée.
