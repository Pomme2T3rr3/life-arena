# Life Arena — roadmap

> Estimation pour une personne à temps partiel. Les durées sont indicatives ;
> chaque jalon doit produire quelque chose de jouable ou de mesurable.

## M0 — Conception et fondations (terminé)

**Objectif :** valider le concept, poser le dépôt et les contrats techniques.

- [x] Game design v0.1 (`docs/GAME_DESIGN.md`).
- [x] Architecture serveur/clients (`docs/ARCHITECTURE.md`).
- [x] Protocole binaire v1 (`docs/PROTOCOL.md`).
- [x] Dépôt dédié + submodule moteur.
- [x] Config de jeu et table des constructions.
- [x] Pont ctypes vers `liblife` + tests moteur.
- [x] Encodeurs/décodeurs du protocole + tests.
- [x] Design validé : structures bloquantes, Purist sans dash, caméra au choix.
- [x] Licence MIT ajoutée au dépôt moteur (commit `74fdde6`).
- [x] Moteur poussé et tagué `engine-v1.0.3` (CI verte : Ubuntu, Windows,
  ASan/UBSan).
- [x] Submodule bumpé sur `engine-v1.0.3`.
- [x] `Projet_Jeu_de_la_vie` et `life-arena` publiés sur GitHub.

**Critère de sortie :** les tests serveur passent, le design est validé, le
dépôt est publiable. **M0 est terminé.**

## M1 — Tranche verticale solo (en cours — prototype jouable)

**Objectif :** prouver que le jeu est amusant, sans réseau.

- [x] Boucle serveur locale : une arène, un joueur, 3 bots.
- [x] Mode Arcade uniquement.
- [x] Déplacement, tir de gliders, collisions, dégâts, respawn.
- [x] 3 constructions : bloc, eater, graine.
- [ ] 1 power-up : Overclock.
- [x] Client desktop pygame : rendu Life, caméra au choix (suivi ou vue
  d'ensemble), HUD, kill feed.
- [x] Écran de fin et overlay d'aide.
- [ ] Tutoriel minimal complet.
- [x] Tests : simulation déterministe, collisions, manche complète.

**Critère de sortie :** une manche de 5 minutes contre 3 bots donne envie d'être
relancée. 60 fps sur une machine modeste.

**Risque principal :** le plaisir. Si ce n'est pas amusant en solo, le multi ne
sauvera pas le jeu.

## M2 — Multijoueur local et mode Purist (en cours)

**Objectif :** deux à quatre joueurs sur le réseau local, deux modes.

- [ ] Salles, codes, lobby minimal.
- [ ] Snapshots 15 Hz, interpolation, prédiction du vaisseau local.
- [ ] Serveur autoritaire, validation des inputs.
- [x] Purist solo : vrai glider, virage par fin de 3 cellules (pas de re-seed,
  pas de tir artificiel).
- [x] UI de virage : fantôme de fin, placement à la génération exacte, retour
  visuel, cooldown et énergie.
- [x] Recettes de virage pour les quatre caps (rotations, virage à droite).
- [ ] Virages à gauche (chiralité miroir) et duel/race Purist.
- [ ] Équipes 2v2, friendly fire off.
- [ ] Tests réseau : deux clients bots, aucune divergence, reconnexion simple.
- [ ] Outil `tools/bot.py` pour remplir les salles.

**Critère de sortie :** partie 2v2 en LAN fluide (< 50 ms perçus), deux modes
jouables, pas de désync.

## M3 — En ligne et 10 joueurs (3–4 semaines)

**Objectif :** une vraie salle publique de 10 joueurs.

- Matchmaking simple (file par mode, salons publics).
- Salles 2–10, équipes jusqu'à 5v5, équilibrage automatique.
- Reconnexion 30 s, spectateur basique.
- Load test : 10 bots × 10 minutes, CPU/mémoire stables.
- Déploiement Docker + TLS, logs, healthcheck.
- Anti-spam, rate limits, nettoyage des pseudos.
- Statistiques de fin de manche.

**Critère de sortie :** deux humains + huit bots terminent une partie de
10 minutes sans lag ni crash ; coût d'hébergement connu.

## M4 — Client web et mobile (3–4 semaines)

**Objectif :** jouer depuis un navigateur, sans installation.

- Modules ES : protocole, WebSocket, décompression, rendu ImageData.
- Caméra, HUD, kill feed, scoreboard.
- Contrôles clavier/souris + tactile (joystick, boutons).
- Rejoindre par URL `?room=CODE`.
- Parité Arcade ; Purist ensuite.
- Tests Playwright headless sur une manche courte.
- Déploiement statique servi par le serveur.

**Critère de sortie :** une partie à 4 joueurs (2 desktop + 2 web) est fluide
sur un laptop et un téléphone récent.

## M5 — Polish et release publique (3–4 semaines)

**Objectif :** une démo publique stable et agréable.

- Audio : tirs, impacts, kills, musique dynamique.
- Effets : particules, shake, hitstop, traînées.
- Power-ups complets (Aegis, Gun, Vacuum, Quasar).
- Sudden death et anneau d'entropie.
- Écran de résultats, replay simple (seed + inputs).
- Réglages : volume, couleurs, remapping, accessibilité.
- Page Steam : trailer, captures, questionnaire d'âge.
- Version Steam premium : achievements, cloud saves, mode hors ligne.
- Démo web publique : une arène, file d'attente, plafond de coût serveur.
- Conformité : EULA, confidentialité, cookies, modération, licences assets.
- Monétisation validée : pas de pay-to-win, cosmétiques uniquement si activés.
- Bundle desktop signé, image Docker GHCR, page web.
- CI/CD release, documentation joueur.

**Critère de sortie :** un lien public permet de jouer en moins de 30 secondes,
et une release GitHub contient le client desktop.

## Backlog post-MVP

- Classements et MMR, saisons.
- Cosmétiques (aucun avantage de gameplay).
- Éditeur de motifs / salle personnalisée.
- Règles B/S alternatives.
- Spectateur avancé, replays publics.
- Mode survie, mode territoire (nécessite des métadonnées par cellule).
- Application mobile native.
- Mode LAN « tournoi » en lockstep.
- Serveur en Rust/Go si le Python plafonne.

## Ordre de travail recommandé

1. **M1 solo** : ne pas toucher au réseau avant que le jeu soit amusant.
2. **M2 LAN** : valider le netcode avec des bots avant d'inviter des humains.
3. **M3 en ligne** : mesurer avant d'optimiser.
4. **M4 web** : le protocole ne doit plus bouger.
5. **M5 polish** : seulement quand les règles sont stables.

## Définition de « terminé » pour une fonctionnalité

- Testée automatiquement (unitaire ou intégration).
- Jouable sur desktop.
- Documentée si elle change le protocole ou les règles.
- Sans warning, sans fuite, sans TODO bloquant.
- Committée avec un message court en anglais.

## Prochaines actions immédiates

1. Relire le game design et ajuster les chiffres au playtest.
2. Implémenter la boucle de salle M1 et le premier bot.
3. Brancher le client desktop pygame sur le serveur local.
