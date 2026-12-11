# Client web (M4)

Client navigateur **sans build** : modules ES natifs, Canvas 2D, WebSocket.

Modules prévus :

```
index.html
js/main.js       bootstrap et boucle de rendu
js/net.js        WebSocket, reconnexion, ping
js/protocol.js   DataView : frames et snapshots
js/render.js     ImageData 1 px/cellule + caméra
js/input.js      clavier, souris, joystick tactile
js/hud.js        overlay DOM/canvas
```

Lancement en développement (depuis la racine) :

```powershell
python -m http.server 8000 --directory clients/web
```

Puis ouvrir `http://localhost:8000/`. En production, le serveur sert ce dossier
en statique et le WebSocket sur `/ws`.

Le bitmap Life est décompressé avec `DecompressionStream('deflate')`, écrit
dans un `ImageData` de la taille de l'arène, puis agrandi avec
`imageSmoothingEnabled = false`. Les vaisseaux, projectiles et effets sont
dessinés par-dessus.
