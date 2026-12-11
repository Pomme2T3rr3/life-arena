# Client desktop (M1)

Client pygame de Life Arena. Il ne contient **aucune règle de jeu** : il envoie
des inputs et rend les snapshots du serveur.

Modules prévus :

```
main.py     boucle, menus, connexion
net.py      WebSocket dans un thread + queue
state.py    snapshots, interpolation, prédiction locale
render.py   bitmap Life (1 px/cellule), entités, effets
hud.py      PV, énergie, scoreboard, kill feed
input.py    clavier/souris, remapping
audio.py    sons et musique
```

Première étape : mode solo contre bots, serveur lancé en local. Le client se
connecte à `ws://127.0.0.1:8000/ws`.

Le rendu Life réutilise l'idée du bac à sable : un bitmap d'arène, agrandi en
nearest-neighbor, avec les entités dessinées par-dessus. Les thèmes et réglages
du dépôt moteur pourront être adaptés (licence MIT).
