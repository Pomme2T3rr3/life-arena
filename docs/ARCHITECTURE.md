# Life Arena — architecture technique (v0.1)

## 1. Objectifs

- **Serveur autoritaire** : le serveur possède l'état du monde ; les clients
  n'envoient que des intentions.
- **Une seule implémentation des règles** : la simulation tourne côté serveur,
  dans le moteur C existant, jamais dans le client.
- **Deux clients** : pygame (desktop) et navigateur, sans dupliquer la logique
  de jeu.
- **10 joueurs, 30 Hz, fluide en LAN et jouable en ligne.**
- **Réutilisation maximale du moteur** : chunks creux, `step`, `dump_rect`,
  hash, RLE, catalogue de motifs.

## 2. Vue d'ensemble

```
┌────────────────────┐        WebSocket binaire        ┌──────────────────────────┐
│ Client desktop     │ ──────────────────────────────► │ Serveur autoritaire      │
│ pygame + ctypes?   │ ◄────────────────────────────── │ asyncio + websockets     │
│ (pas de simulation)│        snapshots 15 Hz          │                          │
└────────────────────┘                                 │  ┌────────────────────┐  │
                                                       │  │ Room loop 30 Hz    │  │
┌────────────────────┐                                 │  │  entités + règles  │  │
│ Client web         │ ──────────────────────────────► │  └─────────┬──────────┘  │
│ ES modules, Canvas │ ◄────────────────────────────── │            │ ctypes      │
└────────────────────┘                                 │  ┌─────────▼──────────┐  │
                                                       │  │ liblife (C)        │  │
                                                       │  │ chunks creux       │  │
                                                       │  └────────────────────┘  │
                                                       └──────────────────────────┘
```

Le client desktop **ne charge pas** `liblife` : il ne fait que rendre des
snapshots. Cela garantit qu'aucune divergence de règle n'est possible et évite
de devoir embarquer le moteur avec chaque client.

## 3. Serveur

### 3.1 Processus et boucle

Un processus Python héberge plusieurs salles. Chaque salle a sa tâche asyncio et
sa boucle à pas fixe :

```
while room.running:
    await wait_until(next_tick)
    room.tick()                 # synchrone, C + Python léger
    next_tick += 1 / 30
```

`room.tick()` est volontairement synchrone : le pas Life et les collisions
prennent largement moins d'une milliseconde à 224×224. Si le nombre de salles
devient un problème, on déplace les salles dans des threads/processus dédiés
(voir §10).

### 3.2 Ordre d'un tick

1. **Inputs** : appliquer la dernière intention de chaque joueur (mouvement,
   visée, tir, construction, compétence).
2. **Vaisseaux** : déplacement sur la grille, dash (Arcade) ou virage cellulaire
   (Purist), écriture de la traînée dans le monde, collisions avec les
   structures (blocage + dégâts) et vaisseau-vaisseau.
3. **Projectiles** : avance le long de la diagonale, collisions avec vaisseaux
   et structures, expiration.
4. **Structures** : apparition, dégâts, effondrement, tourelles.
5. **Life** : `chunk_store_step` une génération.
6. **Zones dangereuses** : graines, mines, anneau d'entropie.
7. **Power-ups, événements, score, respawn.**
8. **Snapshot** : toutes les 2 ticks (15 Hz).

Le déterminisme est important : mêmes inputs + même seed = même partie. On
n'utilise pas de randomness non seedée dans la simulation.

### 3.3 Modèle de données

```python
Room
  id, code, config, phase, tick, time_left
  world: LifeWorld            # moteur C
  players: dict[int, Player]
  ships: dict[int, Ship]      # un par joueur vivant
  projectiles: dict[int, Projectile]
  structures: dict[int, Structure]
  powerups: dict[int, PowerUp]
  hazards: list[Hazard]       # graines, mines, anneau
  events: deque[Event]        # kill feed, annonces
```

Les entités sont des objets Python légers (dataclasses). La couche Life ne
contient que des cellules ; l'appartenance et les PV restent côté entités.

### 3.4 Le pont moteur (`server/src/life_arena/world.py`)

Le pont ctypes expose uniquement ce dont le jeu a besoin :

| Fonction C | Usage |
|---|---|
| `chunk_store_new/free` | cycle de vie du monde |
| `chunk_store_get/set/set_cells` | écriture des traînées, graines, structures |
| `chunk_store_step` | une génération par tick |
| `chunk_store_population` | plafond de population |
| `chunk_store_dump_rect` | bitmap envoyé aux clients |
| `chunk_store_hash` | hash de désync / replay |
| `chunk_store_clone` | snapshots de debug, replays |

Chargement de la bibliothèque :

1. `LIFE_LIB` (variable d'environnement) ;
2. `engine/bin/liblife.{dll,so,dylib}` ;
3. `bin/liblife.{dll,so,dylib}` à la racine du dépôt.

En production, l'image Docker compile le moteur et copie `liblife.so` dans
`/app/lib/`.

### 3.5 Écritures dans le monde et propriété

Le moteur ne connaît pas les propriétaires. Pour éviter d'ajouter des
métadonnées par cellule :

- les **traînées** de vaisseau sont écrites telles quelles ;
- les **structures** sont écrites une fois, puis évoluent ; leur propriétaire
  est l'entité `Structure`. Elles bloquent le déplacement et les projectiles
  tant qu'elles ont des PV : le blocage est porté par l'entité, pas par les
  cellules Life. Une future structure pourra ne bloquer que les projectiles
  (`blocks_movement = False`) ;
- les **graines** sont des entités avec un rayon de danger, même si leur motif
  Life évolue ;
- les **projectiles** ne sont pas écrits dans le monde : ils sont rendus comme
  entités, ce qui évite de polluer la Vie et rend les collisions déterministes.

Cette séparation « couche Life (terrain, chaos) + couche entités (combat) » est
le choix central de l'architecture. Elle garde le jeu lisible et réutilise le
moteur sans le modifier.

### 3.6 Snapshots

Un snapshot contient :

- le bitmap de l'arène (1 octet par cellule, compressé zlib) ;
- les entités (vaisseaux, projectiles, structures, power-ups) ;
- l'état des joueurs (PV, énergie, score, respawn).

À 224×224 : 50 176 octets bruts, ~1–4 Ko compressés selon la densité. À 15 Hz,
le budget réseau reste sous ~60 Ko/s par client, entités comprises. C'est
confortable pour 10 joueurs et pour le web.

Pas de gestion d'intérêt au lancement : tout le monde voit toute l'arène. Si
besoin, on découpera en régions plus tard.

### 3.7 Réseau

- **Transport** : WebSocket binaire (un message = une frame).
- **Protocole** : `u8 type`, `u16 longueur`, payload little-endian. Voir
  `docs/PROTOCOL.md`.
- **Client → serveur** : `HELLO`, `JOIN`, `INPUT` (30 Hz), `PING`, `CHAT`.
- **Serveur → client** : `WELCOME`, `ROOM_STATE` (1 Hz), `SNAPSHOT` (15 Hz),
  `EVENT`, `PONG`, `ERROR`.
- **Reconnexion** : le client reçoit un `WELCOME` + snapshot complet ; l'état
  local est jeté.
- **Compression** : zlib côté serveur, `DecompressionStream('deflate')` côté web,
  `zlib.decompress` côté desktop.

### 3.8 Prédiction et réconciliation (desktop et web)

- Le client applique immédiatement ses déplacements (prédiction) pour masquer
  la latence.
- Chaque snapshot contient la position autoritaire du vaisseau local.
- Si l'écart dépasse une case, le client se replace en interpolant.
- Les autres entités sont interpolées entre les deux derniers snapshots.
- Les tirs et constructions ne sont **pas** prédits (effet serveur), pour éviter
  les faux positifs.

### 3.9 Anti-triche

- Aucune règle de jeu dans le client.
- Validation serveur : portée, coût, cooldown, propriété, état vivant.
- Rate limit des inputs (max 60/s) et des messages.
- Pseudos nettoyés, longueur max, pas de HTML.
- Pas de secrets dans les snapshots (pas d'adresse IP, pas de token).

## 4. Clients

### 4.1 Client desktop (pygame)

Objectif : le client de développement et de jeu principal au lancement.

```
clients/desktop/
  main.py          boucle, événements, menu
  net.py           WebSocket dans un thread, queue thread-safe
  state.py         dernier snapshot, interpolation, prédiction
  render.py        bitmap Life + entités + effets
  hud.py           PV, énergie, scoreboard, kill feed
  input.py         clavier/souris, remapping
  audio.py         sons et musique
```

- WebSocket via `websockets.sync.client` dans un thread dédié.
- Rendu Life : `pygame.image.frombuffer` sur le bitmap 1 px/cellule, puis
  `pygame.transform.scale` en nearest-neighbor.
- Les thèmes et réglages du bac à sable peuvent être copiés/adaptés depuis le
  dépôt moteur (MIT), mais le HUD est spécifique.
- La caméra est un réglage : suivi du vaisseau (léger retard) ou vue
  d'ensemble. Le zoom reste libre dans les deux cas.
- Packaging PyInstaller one-folder, comme le bac à sable.

### 4.2 Client web

Objectif : zéro build, chargement immédiat, mobile friendly.

```
clients/web/
  index.html
  css/style.css
  js/main.js       bootstrap, boucle de rendu
  js/net.js        WebSocket, reconnexion, ping
  js/protocol.js   DataView : frames, snapshots
  js/render.js     ImageData + transformations caméra
  js/input.js      clavier, souris, tactile (joystick virtuel)
  js/hud.js        DOM/canvas overlay
```

- **Pas de bundler** : modules ES natifs, servis en statique. Un seul fichier
  HTML, pas de `npm install` obligatoire.
- **Rendu Life** : `ImageData` de la taille de l'arène (1 pixel/cellule), puis
  `drawImage` agrandi avec `imageSmoothingEnabled = false`. Rapide et net.
- **Décompression** : `DecompressionStream('deflate')` (Chrome/Edge/Firefox/
  Safari récents), avec fallback « snapshot non compressé » rare.
- **Mobile** : joystick virtuel, boutons Tir/Dash/Build, plein écran,
  orientation paysage.
- **Caméra** : même réglage que le desktop (suivi ou vue d'ensemble), mémorisé
  dans le stockage local.
- **Audio** : WebAudio, sons générés au prototype, assets ensuite.

### 4.3 Parité des fonctionnalités

Le protocole et les règles sont identiques. Les seules différences sont les
contrôles et le rendu. Toute fonctionnalité de gameplay doit être testable via
le client desktop avant d'être portée sur le web.

## 5. Déploiement

### 5.1 Serveur

```
Dockerfile (multi-stage)
  build: gcc, make, sources du submodule -> liblife.so
  runtime: python:3.12-slim, liblife.so, server/
```

- Un conteneur = un processus = N salles.
- Reverse proxy TLS (Caddy/Traefik) devant WebSocket.
- Hébergement initial : Fly.io (WebSocket, régions proches des joueurs) ou un
  petit VPS. Render possible.
- Healthcheck HTTP `/healthz`, métriques Prometheus `/metrics` (phase 2).
- Logs JSON : room id, tick, joueurs, durée, erreurs.

### 5.2 Web

- Le serveur sert `clients/web/` en statique sur `/`.
- WebSocket sur `/ws` (même origine, pas de CORS).
- Build : aucun. `python -m http.server` en développement.
- En production, cache des assets avec hash de version.

### 5.3 Desktop

- PyInstaller one-folder, zips par OS dans les releases GitHub.
- L'exécutable lit l'URL du serveur dans un fichier `server.txt` ou un flag
  `--server`.
- Pas de mise à jour automatique au lancement.

## 6. Performance

| Métrique | Budget |
|---|---|
| Tick serveur (une salle) | < 2 ms |
| Snapshot (224×224 + 150 entités) | < 5 ms, < 60 Ko/s/client |
| Bande passante serveur (10 joueurs) | < 1 Mo/s |
| Rendu client | 60 fps, < 8 ms/frame |
| Mémoire moteur (arène 224²) | < 10 Mo |
| Latence perçue (LAN) | < 50 ms |
| Latence perçue (en ligne) | < 120 ms, prédiction locale |

Le goulot d'étranglement attendu est le nombre de salles par processus, pas la
taille d'une arène. On mesure avant d'optimiser.

## 7. Tests

| Niveau | Contenu |
|---|---|
| Unitaires | config, protocole (roundtrip), patterns, scoring |
| Intégration moteur | chargement de `liblife`, blinker, glider après 4 générations |
| Simulation | tick déterministe, collisions, mort, respawn |
| Protocole | frames invalides, versions, limites de taille |
| Bots | deux bots terminent une manche sans erreur |
| Charge | 10 bots × 10 min, mémoire et CPU stables |
| Client | headless : connexion, réception de snapshots, rendu d'une frame |

Les tests serveur n'ont besoin que de Python et du moteur compilé ; pas de
navigateur ni de pygame. Les tests clients headless utilisent SDL dummy
(desktop) et Playwright (web, plus tard).

## 8. CI/CD (GitHub Actions)

```yaml
jobs:
  server:
    - checkout (submodules: recursive)
    - setup-python 3.12
    - make -C engine test       # tests C du moteur
    - python -m unittest discover -s server/tests
  web:
    - node --check sur les modules JS
  docker:
    - docker build (sur les tags)
```

- `main` protégée : PR + CI verte obligatoires.
- Release : tag `v0.x.y` → zip desktop + image GHCR + déploiement web.
- Le submodule moteur est épinglé sur un tag (`engine-v1.0.3`) au moment de la
  release ; les mises à jour du moteur passent par une PR dédiée.

## 9. Choix structurants et alternatives

### 9.1 Serveur autoritaire vs lockstep

Le moteur est déterministe, donc un lockstep serait tentant : chaque client
simule la Vie et n'échange que les inputs. Mais :

- il faut quand même un snapshot pour les arrivées, la reconnexion et le
  spectateur ;
- la triche est plus facile (le client peut modifier son monde) ;
- la moindre divergence casse la partie.

**Décision : serveur autoritaire.** Le lockstep reste une option pour un mode
LAN « tournoi » plus tard.

### 9.2 Sous-dépôt moteur vs copie

**Décision : submodule.** Une seule source de vérité pour les chunks, les
règles et les tests C. Le jeu épingle un commit/tag stable ; les évolutions du
moteur restent testées dans leur dépôt.

Alternative rejetée : copier les sources dans `life-arena/engine/`. Cela
duplique les corrections de bugs et brouille la licence.

### 9.3 Clients desktop et web

Le desktop est développé en premier (plus rapide à prototyper, pygame déjà
maîtrisé). Le web arrive après la stabilisation du protocole. Les deux clients
partagent le même format de snapshot, donc le web ne bloque pas le desktop.

### 9.4 Pourquoi le client desktop ne charge pas le moteur C

- Une seule implémentation des règles.
- Pas de DLL/so à empaqueter côté client.
- Pas de divergence ni de triche locale.
- Le rendu d'un bitmap est plus simple que le rendu de chunks.

Le bac à sable existant reste le lieu pour tester le moteur en local.

## 10. Évolutions prévues

- **Salles dans des processus séparés** si le CPU d'un processus sature.
- **Intérêt par région** (snapshots partiels) pour les très grandes arènes.
- **Métadonnées par cellule** (propriétaire, âge) pour un mode territoire :
  extension du moteur C, à discuter en amont.
- **WebAssembly** pour un mode solo hors ligne dans le navigateur.
- **Replays** : seed + inputs horodatés, rejoués avec le même moteur.
- **Règles B/S alternatives** par salle privée (HighLife, Day & Night).

## 11. Structure du dépôt

```
life-arena/
├─ engine/                 submodule (moteur C)
├─ server/
│  ├─ src/life_arena/      config.py, protocol.py, world.py, ...
│  ├─ tests/
│  └─ pyproject.toml
├─ clients/
│  ├─ desktop/             pygame (M1)
│  └─ web/                 ES modules (M4)
├─ docs/                   ce document + game design + protocole + roadmap
├─ tools/                  bots, load test
├─ packaging/              Dockerfile, spec PyInstaller
├─ .github/workflows/      CI
├─ Makefile
└─ LICENSE
```

## 12. Décisions à valider

1. Hébergement initial : Fly.io ou VPS ?
2. Faut-il un compte dès la bêta (persistance des stats) ou des invités ?
3. Le serveur doit-il servir le client web, ou un CDN séparé ?
4. Submodule sur un tag par release, ou branche `stable` ?
5. Limite de salles par processus (à mesurer, objectif 20).
