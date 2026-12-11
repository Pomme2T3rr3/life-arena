# Client desktop — prototype M1

Prototype **jouable en local** : un joueur humain contre 3 bots, dans une arène
160×160, avec le moteur C et la simulation autoritaire exécutés dans le même
processus.

## Lancer

Depuis la racine du dépôt :

```powershell
# une fois : compiler le moteur et installer pygame
mingw32-make -C engine all       # Windows
make -C engine all               # Linux / macOS
python -m pip install pygame

# jouer
python clients/desktop/main.py
```

Options utiles :

```powershell
python clients/desktop/main.py --bots 4 --seed 12
python clients/desktop/main.py --overview          # vue d'ensemble
python clients/desktop/main.py --frames 300 --screenshot shot.png
```

`--frames` et `--screenshot` servent aux tests headless
(`SDL_VIDEODRIVER=dummy`).

## Contrôles

| Action | Touche |
|---|---|
| Déplacement | ZQSD / WASD |
| Visée | souris |
| Tir | clic gauche ou Espace |
| Construction | clic droit (position sous la souris) |
| Bloc / eater / graine | `1` / `2` / `3` |
| Caméra suivi / vue d'ensemble | `C` |
| Zoom (caméra suivi) | molette |
| Pause | `P` |
| Recommencer | `R` |
| Quitter | Échap |

## Ce qui fonctionne

- Simulation Life à 30 Hz via `liblife`, snapshots et rendu 60 fps.
- Déplacement sur la grille, collision avec les structures, dash non inclus.
- Tirs de gliders, dégâts, mort et respawn.
- Bloc, eater et graine (zone de danger).
- Bots déterministes qui se déplacent, tirent et construisent.
- Caméra au choix, zoom, minimap, HUD, kill feed, écran de fin.
- Traînées de vaisseau et blocs 2×2 laissés dans le monde.

## Limites actuelles (M1)

- Pas de réseau : le serveur autoritaire est simulé dans le client.
- Pas de power-up, de tutoriel complet ni d'audio.
- Les bots sont volontairement simples.
- L'équilibrage est celui des valeurs de départ du game design.

La M2 branchera ce client sur le serveur WebSocket et ajoutera le mode Purist.
