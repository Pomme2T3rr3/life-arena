# Life Arena — game design (v0.1)

> Document de travail. Les chiffres sont des valeurs de départ à équilibrer
> par le playtest, pas des vérités. Toute modification de règle doit être
> répercutée dans `server/src/life_arena/config.py`.

## 1. Fiche projet

| | |
|---|---|
| Genre | Arène / shooter temps réel, bac à sable cellulaire |
| Plateformes | Desktop (Windows, Linux, macOS) et navigateur |
| Joueurs | 2 à 10 par salle |
| Formats | Duel 1v1, FFA 2–10, équipes 2v2 à 5v5 |
| Durées | 3, 5 ou 10 minutes |
| Rythme | Action : simulation 30 Hz, snapshots 15 Hz, rendu 60 fps |
| Règle cellulaire | Conway B3/S23 |
| Licence | MIT |

**Titre de travail :** Life Arena. Le nom peut changer sans impact technique.

### Décisions validées (2026-12-11)

- Les structures construites bloquent le **déplacement et les tirs**. Une
  variante future (grille/portail) ne bloquera que les tirs.
- Le mode **Purist n'a pas de dash** : la mobilité vient uniquement des virages
  cellulaires (fin de 3 cellules).
- La **caméra est au choix** du joueur : suivi du vaisseau ou vue d'ensemble.

## 2. Pitch

La Vie est l'arène. Vous êtes un pilote de pattern : un vaisseau vivant qui se
déplace, tire de vrais gliders et construit des structures dans un monde qui
n'arrête jamais d'évoluer. Utilisez le chaos comme arme, transformez le terrain
en piège et sabotez les usines adverses. Des manches courtes, lisibles et
violentes, où la meilleure position compte plus que le meilleur clic.

## 3. Piliers

1. **La Vie est le terrain.** Les motifs sont authentiques : gliders, blocs,
   eaters, graines. Le monde évolue réellement à 30 Hz.
2. **Lisible avant tout.** Un joueur doit comprendre qui tire, qui est touché et
   ce qui est destructible en une fraction de seconde.
3. **Le sabotage récompense.** Détruire une défense, renvoyer un tir, poser une
   graine dans une base est plus fort qu'un duel de précision.
4. **Deux niveaux de maîtrise.** Arcade pour jouer tout de suite, Purist pour
   ceux qui veulent piloter la Vie elle-même.
5. **Sessions courtes.** Une partie complète en 3 à 10 minutes, relançable
   immédiatement.

## 4. Boucle de jeu

Spawn → se déplacer et tirer → gagner de l'énergie → construire → saboter →
tuer ou être tué → respawn. La boucle tourne en 10 à 25 secondes ; une manche
contient 10 à 30 boucles.

**Progression d'une manche**

1. **0–10 s** : countdown, spawns répartis sur le périmètre, protection 1,5 s.
2. **10 s–milieu** : exploration, premiers blocs, premiers duels.
3. **Milieu** : les structures apparaissent, les graines créent du chaos, les
   power-ups attirent les joueurs.
4. **Dernières 60 s** : *sudden death* — un anneau d'entropie ronge l'arène des
   bords vers le centre et force les affrontements.
5. **Fin** : score le plus élevé, ou limite de score atteinte.

## 5. Les deux modes de pilotage

Les deux modes partagent le combat, l'économie et les constructions. Ils ne se
mélangent pas dans une même salle (files et classements séparés).

### 5.1 Arcade — mode par défaut

Le vaisseau est un pattern 5×5 piloté librement, case par case.

| Action | Desktop | Web / tactile |
|---|---|---|
| Déplacement 4 directions | ZQSD / WASD | joystick virtuel |
| Visée | souris | doigt / second stick |
| Tir | clic gauche ou Espace | bouton Tir |
| Dash (2 cases) | Maj ou Q | bouton Dash |
| Construction | clic droit ou B | roue de construction |
| Compétence | E | bouton capacité |

- Vitesse : **6 cases/s** (une case toutes les 5 ticks à 30 Hz).
- Le déplacement est aligné sur la grille ; le rendu interpole entre deux cases.
- Le vaisseau laisse derrière lui l'empreinte de son pattern : une traînée de
  cellules qui devient un vrai terrain Life.
- Dash : 2 cases en 100 ms, 3 s de recharge, 10 énergie. Traverse les tirs mais
  pas les structures.
- C'est le mode de référence pour l'onboarding et le mode compétitif.

### 5.2 Purist — mode expert, très proche du Jeu de la Vie

Le joueur incarne un **vrai glider** (5 cellules). Il avance automatiquement à
c/4 ; il n'y a ni déplacement libre, ni re-seed, ni téléportation. Toutes les
actions sont des cellules posées dans la grille, et B3/S23 fait le reste.

| Action | Desktop | Web / tactile |
|---|---|---|
| Avancer | automatique | automatique |
| Choisir le sens du virage | A / D | boutons gauche / droite |
| Poser la fin de virage | clic sur le fantôme | tap sur le fantôme |
| Construire un motif | clic droit | bouton Construction |

- **Virage par fin de 3 cellules** : le jeu affiche un fantôme en L à l'endroit
  exact où poser la fin pendant la fenêtre valide. Si le timing et la position
  sont bons, le glider repart à 90° en 2 générations, sans débris. Une erreur
  peut le tuer, le dévier ou laisser du chaos. Voir
  `docs/GLIDER_STEERING.md` pour la recette validée avec le moteur C.
- **Pourquoi 3 cellules et pas une** : une cellule seule, un domino ou un bloc
  ne produisent pas de virage propre dans nos tests. Le L de 3 cellules est le
  plus petit motif trouvé ; c'est déjà très proche de Life, et le joueur pose
  des cellules réelles.
- **Pas de tir artificiel** : les projectiles sont de vrais gliders, produits
  par des guns construits (Gosper) ou par des collisions. L'Arcade reste le
  mode shooter ; le Purist est le mode « vrai Life ».
- **Pas de dash** : la mobilité vient uniquement des virages cellulaires.
- Vaisseaux : **Glider** au lancement ; LWSS (horizontal) plus tard, avec ses
  propres recettes de virage.
- Le mode Purist a son propre tutoriel, son propre classement et ses formats
  (duel de gliders, course, survie, combat de guns).

## 6. Combat

> Les chiffres de cette section décrivent l'**Arcade**. En **Purist**, il n'y a
> pas de PV ni de projectiles artificiels : les motifs réels se heurtent, se
> dévient ou s'annihilent selon B3/S23. Les guns produisent de vrais gliders.

### 6.1 Vaisseau

| Statistique | Valeur de départ |
|---|---|
| PV | 100 |
| Vitesse Arcade | 6 cases/s |
| Taille | pattern 5×5 |
| Respawn | 3 s |
| Protection au spawn | 1,5 s |
| Énergie max | 100 |
| Régénération | 10 énergie/s |

### 6.2 Projectiles

Le tir est un **vrai glider** (6 cellules) qui avance en diagonale à c/4.

| Statistique | Valeur |
|---|---|
| Dégâts | 22 |
| Vitesse | 7,5 cases/s (c/4 à 30 Hz) |
| Portée / durée de vie | ~18 cases / 2,5 s |
| Cadence | 1 tir / 0,4 s |
| Coût | 8 énergie |
| Orientations | 4 diagonales |

Règles de collision :

- Un projectile touche un vaisseau si une de ses cellules recouvre le pattern du
  vaisseau ; il est détruit et inflige ses dégâts.
- Un projectile touche une **structure** (bloc, eater, mur, mine, balise) et lui
  inflige 15 dégâts ; il est détruit.
- Les **débris Life** ordinaires ne bloquent pas les projectiles. C'est un choix
  de lisibilité : seules les structures construites et les vaisseaux arrêtent
  les tirs. La Vie reste dangereuse via les graines et les mines.
- Le tir allié est désactivé en mode équipes (pas de friendly fire).

### 6.3 Dégâts et mort

| Source | Dégâts |
|---|---|
| Glider | 22 |
| Collision vaisseau-vaisseau | 10 à chacun, recul d'une case |
| Collision vaisseau-structure | 10 au vaisseau, il est repoussé d'une case |
| Graine / nuage instable | 8 / s au contact |
| Mine | 60 dans un rayon de 5 cases |
| Mur / structure qui s'effondre | 15 |
| Anneau d'entropie | 20 / s |

À 0 PV : explosion de cellules, kill credit à l'auteur du dernier dégât,
respawn après 3 s, perte de 25 % de l'énergie et des constructions les plus
anciennes au-delà de la limite.

### 6.4 Power-ups

Un power-up apparaît toutes les 40–50 s à un point annoncé 5 s à l'avance.

| Power-up | Effet | Durée |
|---|---|---|
| Overclock | cadence de tir ×2 | 8 s |
| Aegis | bouclier 50 PV | 8 s |
| Gun | déploie une tourelle-glider qui tire automatiquement | 20 s |
| Vacuum | efface les débris non structurés dans un rayon de 12 | instantané |
| Quasar | pluie de graines au centre de l'arène | instantané |
| Phase | téléportation de 12 cases dans la direction visée | instantané |

## 7. Économie et construction

L'énergie est la ressource unique. On la gagne en survivant, en détruisant et en
tuant ; on la dépense en tirant et en construisant.

| Gain | Énergie |
|---|---|
| Régénération passive | 10 / s |
| Kill | +20 |
| Structure ennemie détruite | +8 |
| Power-up ramassé | +5 |
| Dégâts infligés | +1 par 10 PV |

| Construction | Coût | PV | Blocage | Rôle |
|---|---|---|---|---|
| Block (2×2) | 10 | 30 | déplacement + tirs | mur, réflecteur de gliders |
| Eater (4×4) | 18 | 40 | déplacement + tirs | absorbe les gliders |
| Wall (3 blocs) | 24 | 60 | déplacement + tirs | barrière large |
| R-pentomino (graine) | 25 | 20 | aucun | chaos, zone denial, sabotage |
| Mine (beehive) | 20 | 25 | déplacement + tirs | explose au contact |
| Beacon (oscillateur) | 15 | 20 | déplacement + tirs | aura d'énergie alliée |

- **Blocage** : une structure construite arrête les vaisseaux et les
  projectiles. Le blocage est porté par l'entité `Structure`, pas par les
  cellules Life : une structure reste solide tant qu'elle a des PV, même si son
  motif évolue. La graine est une zone de danger, pas un obstacle physique.
- Une variante future (grille/portail) pourra ne bloquer que les tirs
  (`blocks_movement = False`), pour créer des couloirs traversables.
- Placement dans un rayon de **7 cases**, aligné sur la grille, avec aperçu
  fantôme et validation (pas de chevauchement de vaisseau, dans l'arène).
- Recharge de construction : 0,3 s.
- Limite : **12 structures par joueur**. Au-delà, la plus ancienne
  s'autodétruit.
- Une structure est écrite dans le monde Life et évolue. Si moins de 50 % de
  ses cellules d'origine survivent, elle s'effondre (sabotage émergent).
- Les structures sont permanentes jusqu'à destruction ; pas de timer.

## 8. L'arène vivante

### 8.1 Taille

| Joueurs | Arène |
|---|---|
| 1–4 | 160 × 160 |
| 5–8 | 192 × 192 |
| 9–10 | 224 × 224 |

L'arène est entourée d'une bordure vide de 2 cases. Sortir = dégâts puis mort.
Pas de tore au lancement (option de salle privée plus tard).

### 8.2 La couche Life

- La Vie avance d'une génération par tick (30 Hz).
- Les vaisseaux, projectiles et structures sont des **entités** ; la couche Life
  est le terrain, les traînées et les graines.
- Quand un vaisseau quitte une case, son empreinte est écrite dans le monde.
  Elle évolue ensuite normalement : les still lifes deviennent des débris, les
  oscillateurs peuvent servir de couverture visuelle.
- Les graines (R-pentomino, Quasar) sont écrites dans le monde et évoluent.
  Elles créent une **zone de danger** serveur (rayon qui grandit jusqu'à 10
  cases) : les vaisseaux et structures qui s'y trouvent subissent des dégâts.
  Cette approximation évite d'ajouter des métadonnées par cellule au moteur.
- Si la population dépasse **20 %** de l'arène, un événement Vacuum nettoie les
  still lifes isolés du bord. Objectif : garder le rendu et la simulation
  fluides sans punir le jeu.

### 8.3 Événements

Toutes les 40–60 s, un événement global est annoncé 5 s à l'avance :

- **Overclock** : power-up de cadence ;
- **Aegis** : power-up de bouclier ;
- **Seed rain** : graines sur une zone ;
- **Vacuum** : nettoyage des débris ;
- **Sudden death** : à T−60 s, l'anneau d'entropie démarre.

## 9. Score et victoire

| Action | Points |
|---|---|
| Kill | 100 |
| Assist | 50 |
| Structure ennemie détruite | 25 |
| Dégâts de graine / mine | 1 par 10 PV |
| Power-up | 5 |
| Survie | 0 (anti-camping) |

- **FFA** : score individuel, durée choisie. En cas d'égalité, prolongation de
  60 s en sudden death.
- **Équipes** : score partagé, respawn, pas de friendly fire.
- **Duel** : premier à 10 kills ou meilleur score à 3 min.
- **Limite de score** optionnelle (1200 par défaut en FFA) pour écourter.
- Les morts ne terminent pas la partie : on respawn jusqu'à la fin. Un joueur
  peut quitter ; son vaisseau est retiré et son score reste au tableau.

## 10. Progression et cosmétiques (post-MVP)

- Pas de progression au lancement : tout le gameplay est débloqué.
- Plus tard : skins de vaisseau (patterns visuels), traînées, titres, couleurs
  de structure, emotes. Aucun avantage de puissance.
- Statistiques : kills, morts, ratio, structures détruites, graines posées.
- Classements séparés Arcade / Purist, FFA / équipes.

## 11. Lisibilité et « feel »

Objectif : un jeu **satisfaisant** avant d'être profond.

- **Rendu** : 60 fps, interpolation des vaisseaux et projectiles entre snapshots,
  caméra au choix du joueur : suivi avec un léger retard ou vue d'ensemble,
  zoom 1,0–1,5, minimap. Le choix est un réglage persistant, changeable à chaud.
- **Feedback** : screen shake court (80 ms) à l'impact, hitstop de 40 ms sur un
  kill, flash blanc du vaisseau touché, particules de cellules, traînée de
  glider, chiffres de dégâts optionnels.
- **Couleurs** : 10 couleurs de joueurs distinctes + palette daltonienne. Les
  cellules Life sont neutres et désaturées ; les structures ont un liseré à la
  couleur du propriétaire ; les projectiles sont vifs.
- **Audio** : tir, impact, kill, construction, alerte de power-up, musique
  dynamique (calme → intensité). Prototype avec des sons générés, assets CC0
  ensuite.
- **HUD** : PV, énergie, cadence, constructions, cooldowns, timer, kill feed,
  tableau des scores (Tab), indicateur de respawn.
- **Accessibilité** : remapping, réduction du shake, taille de texte, palette
  daltonienne, zoom, mode spectateur.

## 12. Onboarding

1. **Tutoriel en 3 étapes** (2 minutes) : se déplacer et tirer ; poser un bloc
   et un eater ; poser une graine et survivre au chaos.
2. **Partie d'entraînement** contre un bot passif puis un bot facile.
3. **Conseils contextuels** la première fois qu'un power-up ou une mine
   apparaît.
4. **Spectateur** après la mort, avec caméra libre et kill feed.

## 13. Équilibrage initial (à playtester)

| Paramètre | Valeur | Pourquoi |
|---|---|---|
| Tick Life | 30 Hz | glider à 7,5 cases/s, lisible |
| Vitesse vaisseau | 6 cases/s | plus lent que les tirs, dodge possible |
| Portée des tirs | ~18 cases | force à s'approcher |
| Cadence | 2,5 tirs/s | pression sans spam |
| PV | 100 | ~5 tirs pour tuer |
| Respawn | 3 s | retour rapide, pas punitif |
| Énergie | 100, +10/s | 2 tirs/s en régime permanent |
| Limite structures | 12 | évite le mur infini |
| Durée | 5 min | 2–3 boucles de construction |

**Questions à trancher par le playtest :**

- Le vaisseau 5×5 est-il trop gros pour éviter les tirs ? (réduire à 4×4)
- 22 dégâts = 5 tirs ; trop long ou trop court ?
- Quelles structures ne bloquent que les tirs (grille, portail) ?
- L'anneau d'entropie est-il lisible ou frustrant ?

## 14. Périmètre MVP

**Inclus dans la première démo publique :**

- Arène 160–224, mode Arcade et Purist.
- FFA 2–10 et équipes 2v2/3v3.
- 4 constructions : bloc, eater, graine, mine.
- 3 power-ups : Overclock, Aegis, Vacuum.
- Bots pour remplir les salles.
- Client desktop et client web.
- Salles privées par code, pseudo invité, kill feed, scoreboard.

**Exclu du MVP (backlog) :**

- Campagne, progression, cosmétiques payants.
- Matchmaking classé et MMR.
- Éditeur de motifs, règles B/S alternatives par salle.
- Replays publics et spectateur avancé.
- Application mobile native (le web responsive suffit).
- Tournois, clans, chat vocal.

## 15. Risques et parades

| Risque | Parade |
|---|---|
| L'arène se remplit de débris | plafond de population, Vacuum, taille adaptative |
| Le mode Purist est frustrant | file séparée, tutoriel dédié, itération |
| Le netcode casse le plaisir | serveur autoritaire, prédiction locale, bots de test |
| Le web rame | bitmap ImageData, rendu par région, snapshots 15 Hz |
| Scope trop large | prototype solo d'abord, un mode, une arène |
| La Vie rend les combats illisibles | calque gameplay séparé, couleurs, projectiles lumineux |
| Triche | aucune autorité client, validation serveur, rate limit |

## 16. Décisions ouvertes

1. Nom définitif du jeu et du dépôt.
2. Vaisseau Arcade : forme exacte et taille (4×4 ou 5×5).
3. Friendly fire partiel (graines/mines) en équipes ?
4. Respawn à durée fixe ou par vagues ?
5. Règles B/S alternatives en salle privée (B36/S23, HighLife) ?
6. Comptes dès la bêta ou invités jusqu'au lancement ?
7. Quelles structures ne bloquent que les tirs (grille, portail) ?
8. Fenêtre de virage Purist : une génération (experte) ou deux (accessible) ?
