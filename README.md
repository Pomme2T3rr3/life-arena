# Life Arena

> Jeu d'arène multijoueur en temps réel construit sur le Jeu de la Vie de
> Conway. Travail en cours : **conception + fondations (M0)**.

Life Arena n'est pas encore jouable. Ce dépôt contient le game design,
l'architecture, le protocole réseau et les premières briques serveur. Le
moteur cellulaire vient du dépôt
[Projet_Jeu_de_la_vie](https://github.com/Pomme2T3rr3/Projet_Jeu_de_la_vie),
ajouté en submodule et épinglé sur un commit stable.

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
git clone --recurse-submodules <url-du-depot> life-arena
cd life-arena

# Tests serveur (sans dépendance externe)
python -m unittest discover -s server/tests -v

# Construire le moteur C (une fois par plateforme)
mingw32-make -C engine all     # Windows
make -C engine all             # Linux / macOS
```

Le pont ctypes cherche `engine/bin/liblife.{dll,so,dylib}`. En développement, on
peut pointer vers une autre compilation avec `LIFE_LIB=/chemin/liblife.so`.

## Documentation

- [Game design](docs/GAME_DESIGN.md) — boucle de jeu, modes, chiffres, feel.
- [Architecture](docs/ARCHITECTURE.md) — serveur, clients, réseau, déploiement.
- [Protocole](docs/PROTOCOL.md) — messages binaires et snapshots.
- [Roadmap](docs/ROADMAP.md) — jalons M0 à M5 et critères de sortie.

## État

| Jalon | Contenu | Statut |
|---|---|---|
| M0 | Design, dépôt, protocole, pont moteur | **en cours** |
| M1 | Prototype solo desktop vs bots | à venir |
| M2 | Multijoueur LAN + mode Purist | à venir |
| M3 | En ligne 10 joueurs, lobby, équipes | à venir |
| M4 | Client web et mobile | à venir |
| M5 | Polish, audio, release | à venir |

## Licence

MIT. Le moteur devra recevoir le même fichier `LICENSE` avant la première
release publique ; le submodule sera alors épinglé sur le tag correspondant.
