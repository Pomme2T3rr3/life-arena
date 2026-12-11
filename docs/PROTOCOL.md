# Life Arena — protocole réseau (v1, brouillon)

## 1. Transport

- **WebSocket binaire**, un message WebSocket = une frame de protocole.
- Pas de texte : tout est little-endian.
- TLS obligatoire en production (`wss://`).
- Taille maximale d'une frame : 65 535 octets de payload.

## 2. Frame

```
u8   type
u16  payload_len
u8[] payload
```

`payload_len` ne compte pas l'en-tête. Une frame tronquée ou avec un type
inconnu est une erreur fatale pour la connexion.

## 3. Types de messages

| Type | Nom | Sens |
|---|---|---|
| `0x01` | `HELLO` | client → serveur |
| `0x02` | `JOIN` | client → serveur |
| `0x03` | `INPUT` | client → serveur |
| `0x04` | `PING` | client → serveur |
| `0x05` | `CHAT` | client → serveur |
| `0x81` | `WELCOME` | serveur → client |
| `0x82` | `ROOM_STATE` | serveur → client |
| `0x83` | `SNAPSHOT` | serveur → client |
| `0x84` | `EVENT` | serveur → client |
| `0x85` | `PONG` | serveur → client |
| `0xFF` | `ERROR` | serveur → client |

## 4. Énumérations

### `ClientKind`

| Valeur | Client |
|---|---|
| 0 | desktop |
| 1 | web |
| 2 | bot |

### `mode` (pilotage)

| Valeur | Mode |
|---|---|
| 0 | Arcade |
| 1 | Purist |

### `format`

| Valeur | Format |
|---|---|
| 0 | Duel 1v1 |
| 1 | FFA 2–10 |
| 2 | Équipes |

### `phase`

| Valeur | Phase |
|---|---|
| 0 | Lobby |
| 1 | Countdown |
| 2 | Running |
| 3 | Sudden death |
| 4 | Finished |

### `EntityKind`

| Valeur | Entité |
|---|---|
| 0 | Vaisseau |
| 1 | Projectile |
| 2 | Structure |
| 3 | Power-up |

### `shape`

| Valeur | Pattern |
|---|---|
| 0 | Vaisseau Arcade (5×5) |
| 1 | Glider |
| 2 | LWSS |
| 3 | Block |
| 4 | Eater |
| 5 | R-pentomino |
| 6 | Beehive (mine) |
| 7 | Beacon |
| 8 | Wall |
| 9 | Glider gun |

### `EventKind`

| Valeur | Événement |
|---|---|
| 0 | Kill |
| 1 | Construction |
| 2 | Destruction |
| 3 | Power-up |
| 4 | Arrivée |
| 5 | Départ |
| 6 | Chat |
| 7 | Fin de partie |
| 8 | Info / annonce |

## 5. Messages client → serveur

### 5.1 `HELLO` (0x01)

```
u16  protocol_version
u8   client_kind
u8   name_len
u8[] name (UTF-8)
```

- `name_len` ≤ 24 octets, pas de caractères de contrôle.
- Doit être le premier message. Le serveur répond `WELCOME` après `JOIN`, ou
  `ERROR` si la version ne correspond pas.

### 5.2 `JOIN` (0x02)

```
u8   code_len
u8[] code (ASCII, 0 = partie publique)
u8   mode
u8   format
```

- `code` : 4–8 caractères alphanumériques pour une salle privée.
- Le serveur crée la salle si elle n'existe pas (salle privée) ou place le
  joueur dans la file publique.
- Réponse : `WELCOME` puis `ROOM_STATE`.

### 5.3 `INPUT` (0x03)

```
u32  sequence
u32  client_tick
u8   move        # bits: 1=haut, 2=bas, 4=gauche, 8=droite
u8   aim         # 0..7, 0 = est, sens horaire
u8   actions     # bits: 1=tir, 2=construire, 4=compétence, 8=dash
u8   build_id    # index dans la table des constructions
i16  build_x     # coordonnée absolue dans l'arène
i16  build_y
```

- Envoyé à 30 Hz maximum. Le serveur garde le dernier input par joueur.
- `sequence` strictement croissant ; un input plus ancien est ignoré.
- `client_tick` sert au diagnostic et à la réconciliation, pas à l'autorité.

### 5.4 `PING` (0x04)

```
u32  client_time_ms
u32  client_tick
```

### 5.5 `CHAT` (0x05)

```
u8   text_len
u8[] text (UTF-8)
```

- 120 octets max, filtré côté serveur, rate limit 2 messages/s.

## 6. Messages serveur → client

### 6.1 `WELCOME` (0x81)

```
u16  player_id
u16  room_id
u16  arena_w
u16  arena_h
u32  tick
u8   mode
u8   format
u16  duration_s
```

Taille fixe : 16 octets. Le client initialise sa caméra et son rendu avec les
dimensions de l'arène.

### 6.2 `ROOM_STATE` (0x82)

```
u32  tick
u32  time_left_ms
u8   phase
u8   player_count
Player[player_count]
```

`Player` = 12 octets, voir §7.3. Envoyé à 1 Hz et à chaque changement de
composition.

### 6.3 `SNAPSHOT` (0x83)

```
u32  tick
u32  time_left_ms
u8   phase
u8   player_count
u16  entity_count
u16  arena_w
u16  arena_h
u32  bitmap_raw_len
u16  bitmap_comp_len
u8[] bitmap_comp       # zlib(RFC 1950) de bitmap_raw
Entity[entity_count]
Player[player_count]
```

- `bitmap_raw` : `arena_w * arena_h` octets, 0 = morte, 1 = vivante, ligne par
  ligne (`y * arena_w + x`).
- `bitmap_comp` : `zlib.compress(bitmap_raw, 6)`.
- En-tête : 22 octets.
- Envoyé toutes les 2 ticks (15 Hz).

### 6.4 `EVENT` (0x84)

```
u8   kind
u8   actor
u8   target
u16  value
u8   text_len
u8[] text (UTF-8)
```

- `actor` / `target` : `player_id`, ou 255 pour « aucun / neutre ».
- `value` : score, dégâts, durée, selon le type.
- Les événements sont fiables (WebSocket) et ordonnés.

### 6.5 `PONG` (0x85)

```
u32  client_time_ms
u32  server_tick
```

Le client calcule le RTT et estime l'offset d'horloge.

### 6.6 `ERROR` (0xFF)

```
u16  code
u8   msg_len
u8[] msg (UTF-8)
```

| Code | Sens |
|---|---|
| 1 | Version de protocole incompatible |
| 2 | Frame invalide |
| 3 | Salle pleine |
| 4 | Salon introuvable |
| 5 | Pseudo invalide |
| 6 | Rate limit |
| 7 | État invalide |
| 100 | Erreur interne |

## 7. Structures binaires

### 7.1 `Entity` (16 octets)

```
u16  id
u8   kind
u8   owner        # player_id, 255 = neutre
u8   shape
u8   flags        # 1=bouclier, 2=invulnérable, 4=touché, 8=allié
f32  x            # coordonnées en cases (centre du pattern)
f32  y
u8   direction    # 0..7
u8   hp_pct       # 0..100
```

Format `struct` : `<HBBBBffBB`.

### 7.2 `Player` (12 octets)

```
u8   id
u8   team
u16  hp
u16  energy
u16  score
u16  respawn_ms
u8   kills
u8   deaths
```

Format `struct` : `<BBHHHHBB`.

### 7.3 Note sur les coordonnées

- L'arène va de `(0, 0)` à `(arena_w - 1, arena_h - 1)`.
- Les entités sont centrées sur leur pattern ; le client connaît les cellules
  du pattern via `shape`.
- Les projectiles sont des entités : ils ne sont pas dans le bitmap.

## 8. Séquence de connexion

```
client                          serveur
  │  HELLO(version, kind, name)   │
  │ ────────────────────────────► │
  │                               │  valide la version
  │  JOIN(code, mode, format)     │
  │ ────────────────────────────► │
  │                               │  crée/rejoint la salle
  │  WELCOME(player, room, dims)  │
  │ ◄──────────────────────────── │
  │  ROOM_STATE(players)          │
  │ ◄──────────────────────────── │
  │  SNAPSHOT                     │
  │ ◄──────────────────────────── │
  │  INPUT(30 Hz)                 │
  │ ────────────────────────────► │
  │  SNAPSHOT(15 Hz) + EVENT      │
  │ ◄──────────────────────────── │
```

## 9. Reconnexion

- Le client se reconnecte avec le même pseudo et un `JOIN` sur le même code.
- Le serveur peut rendre le même `player_id` si le joueur est encore en
  « déconnexion temporaire » (fenêtre de 30 s) ; sinon il crée un nouveau
  joueur.
- Le client jette tout son état et attend `WELCOME` + le prochain snapshot.
- Pas de rejeu d'inputs perdus : la simulation est autoritaire.

## 10. Horloge et interpolation

- `PING` toutes les 2 s ; moyenne glissante du RTT.
- Le client estime `server_tick` à partir de `PONG` et du RTT.
- Il conserve les deux derniers snapshots et interpole les entités avec un
  retard de 100 ms (deux snapshots).
- La position du vaisseau local est prédite puis réconciliée.

## 11. Limites et validation

| Champ | Limite |
|---|---|
| Nom | 24 octets UTF-8 |
| Chat | 120 octets UTF-8 |
| Input | 30/s |
| Messages | 60/s |
| Salle | 10 joueurs |
| Snapshot | 65 535 octets |
| Bitmap | 512 × 512 max |

Toute longueur incohérente, tout type inconnu ou tout dépassement ferme la
connexion avec `ERROR` si possible.

## 12. Versionnement

- `PROTOCOL_VERSION = 1` dans cette version.
- Toute modification incompatible incrémente la version majeure.
- Le serveur refuse un client d'une autre version avec `ERROR 1`.
- Les ajouts compatibles (nouveaux champs en fin de payload, nouveaux types)
  sont autorisés dans une même version majeure.

## 13. Implémentation de référence

- Python : `server/src/life_arena/protocol.py` (source de vérité pour les
  tests).
- JavaScript : `clients/web/js/protocol.js` (mêmes structures `DataView`).
- Les tests Python font des allers-retours sur chaque message et vérifient les
  tailles fixes.
