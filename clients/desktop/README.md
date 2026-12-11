# Client desktop — prototype M1

Prototype **jouable en local** avec deux modes :

- **Arcade** : un joueur humain contre 3 bots, arène 160×160, vaisseau 5×5.
- **Purist** : un vrai glider de 5 cellules dans B3/S23, virages par fin de
  3 cellules, sans re-seed ni téléportation.

## Lancer

Depuis la racine du dépôt :

```powershell
# une fois : compiler le moteur et installer pygame
mingw32-make -C engine all       # Windows
make -C engine all               # Linux / macOS
python -m pip install pygame

# Arcade (défaut)
python clients/desktop/main.py

# Purist
python clients/desktop/main.py --mode purist
```

Options utiles :

```powershell
python clients/desktop/main.py --mode purist --seed 12
python clients/desktop/main.py --overview          # vue d'ensemble
python clients/desktop/main.py --frames 300 --screenshot shot.png
```

`--frames` et `--screenshot` servent aux tests headless
(`SDL_VIDEODRIVER=dummy`).

## Contrôles

### Arcade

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

### Purist

| Action | Touche |
|---|---|
| Avancer | automatique (le glider avance seul) |
| Virage à droite | `D` ou `E` (quand TURN READY) |
| Caméra suivi / vue d'ensemble | `C` |
| Zoom | molette |
| Pause | `P` |
| Recommencer | `R` |
| Quitter | Échap |

Le virage est **assisté au niveau du timing** : le jeu met le virage en file
et pose la fin de 3 cellules à la génération exacte, car une fenêtre d'une
génération à 30 Hz est trop courte pour un humain. Le déplacement des cellules
reste une vraie réaction B3/S23. Pour l'instant, seul le virage à droite est
disponible ; les virages à gauche viendront ensuite.

## Ce qui fonctionne

- Arcade : simulation Life 30 Hz, tirs de gliders, dégâts, respawn, bloc,
  eater, graine, bots déterministes.
- Purist : glider réel, table de virages, fantôme de fin, placement à la bonne
  génération, obstacles, respawn.
- Rendu 60 fps, caméra au choix, zoom, minimap, HUD, kill feed, écran de fin.
- Traînées de vaisseau et blocs 2×2 laissés dans le monde.

## Limites actuelles (M1)

- Pas de réseau : le serveur autoritaire est simulé dans le client.
- Purist : solo, virages à droite uniquement, pas encore de guns/duel.
- Pas de power-up, de tutoriel complet ni d'audio.
- Les bots Arcade sont volontairement simples.
- L'équilibrage est celui des valeurs de départ du game design.

La M2 branchera les clients sur le serveur WebSocket et étendra le Purist
(virages à gauche, duel de gliders, recettes pour les quatre caps).
