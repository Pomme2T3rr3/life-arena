# Life Arena

[![CI](https://github.com/Pomme2T3rr3/life-arena/actions/workflows/ci.yml/badge.svg)](https://github.com/Pomme2T3rr3/life-arena/actions/workflows/ci.yml)

> Jeu d'arène multijoueur en temps réel construit sur le Jeu de la Vie de
> Conway. **M0 terminé** : conception, protocole et fondations publiés.

Life Arena n'est pas encore jouable. Ce dépôt contient le game design,
l'architecture, le protocole réseau et les premières briques serveur. Le
moteur cellulaire vient du dépôt
[Projet_Jeu_de_la_vie](https://github.com/Pomme2T3rr3/Projet_Jeu_de_la_vie),
ajouté en submodule et épinglé sur le tag `engine-v1.0.3`.

## Le concept

Deux à dix joueurs s'affrontent dans une arène où la Vie continue d'évoluer.
Chaque joueur pilote un vaisseau-pattern, tire de vrais gliders, construit des
structures (blocs, eaters, murs, graines chaotiques) et sabote les défenses
adverses. Les parties durent 3, 5 ou 10 minutes.

- **Deux modes de pilotage** : *Arcade* (déplacement libre, accessible) et
  *Purist* (vrais vaisseaux Life, déplacement automatique, maîtrise du timing).
- **Deux plateformes** : client desktop pygame et client web sans build.
- **Serveur autoritaire** : la simulation et les collisions tournent côté
  serveur ; les clients envoient des intentions et interpolent les snapshots.
- **Licence MIT**.

## Décisions actées

| Sujet | Décision |
|---|---|
| Plateformes | Desktop (Windows/Linux/macOS) + navigateur |
| Pilotage | Mode Arcade + mode Purist, salles séparées |
| Joueurs | 2 à 10 (FFA, équipes, duel) |
| Durée | 3, 5 ou 10 minutes |
| Rythme | Action : simulation 30 Hz, snapshots 15 Hz, rendu 60 fps |
| Réseau | Serveur autoritaire, WebSocket binaire |
| Dépôt | Nouveau dépôt `life-arena`, moteur en submodule |
| Licence | MIT |

## Structure

```
engine/            submodule -> Projet_Jeu_de_la_vie (commit épinglé)
server/            serveur autoritaire Python (simulation, salles, réseau)
  src/life_arena/  config, protocole binaire, pont ctypes vers le moteur
  tests/           tests unitaires et intégration moteur
clients/
  desktop/         client pygame (M1)
  web/             client navigateur sans build (M4)
docs/              game design, architecture, protocole, roadmap
tools/             bots et tests de charge
packaging/         Docker serveur, bundle desktop
```

## Démarrage

```powershell
git clone --recurse-submodules https://github.com/Pomme2T3rr3/life-arena.git
cd life-arena

# Construire le moteur C (une fois par plateforme)
mingw32-make -C engine all     # Windows
make -C engine all             # Linux / macOS

# Tests serveur (sans dépendance externe)
python -m unittest discover -s server/tests -v
```

Le pont ctypes cherche `engine/bin/liblife.{dll,so,dylib}`. En développement, on
peut pointer vers une autre compilation avec `LIFE_LIB=/chemin/liblife.so`.

## Jouer au prototype M1

Une fois le moteur compilé et pygame installé :

```powershell
# Arcade : 1 humain contre 3 bots
python clients/desktop/main.py

# Purist : vrai glider, virages par fin de 3 cellules
python clients/desktop/main.py --mode purist
```

En Arcade, contrôle au clavier/souris (ZQSD/WASD, clic gauche pour tirer,
clic droit pour construire, `1`/`2`/`3` pour choisir le motif). En Purist, le
glider avance seul et `D`/`E` déclenche un virage à droite quand `TURN READY` ;
le jeu place la fin de 3 cellules à la génération exacte. Voir
`clients/desktop/README.md` et `docs/GLIDER_STEERING.md`.

## Documentation

- [Game design](docs/GAME_DESIGN.md) — boucle de jeu, modes, chiffres, feel.
- [Architecture](docs/ARCHITECTURE.md) — serveur, clients, réseau, déploiement.
- [Protocole](docs/PROTOCOL.md) — messages binaires et snapshots.
- [Pilotage d'un vrai glider](docs/GLIDER_STEERING.md) — recette de virage
  Purist validée avec le moteur C.
- [Steam, web et rémunération](docs/STEAM_WEB.md) — distribution, monétisation,
  fiscalité, RGPD, checklist de lancement.
- [Roadmap](docs/ROADMAP.md) — jalons M0 à M5 et critères de sortie.

## État

| Jalon | Contenu | Statut |
|---|---|---|
| M0 | Design, dépôt, protocole, pont moteur | **terminé** |
| M1 | Prototype solo desktop vs bots | **prototype jouable** |
| M2 | Multijoueur LAN + mode Purist | à venir |
| M3 | En ligne 10 joueurs, lobby, équipes | à venir |
| M4 | Client web et mobile | à venir |
| M5 | Polish, audio, release | à venir |

## Licence

MIT. Le moteur `Projet_Jeu_de_la_vie` est public et sous la même licence ; le
submodule est épinglé sur le tag `engine-v1.0.3`.
