# Packaging

- `Dockerfile` : serveur Python + `liblife.so` compilé depuis le submodule.
- `desktop.spec` : bundle PyInstaller one-folder du client pygame.
- `server.env.example` : variables d'environnement (port, log level, limite de
  salles).

Le client web n'a pas de build : il est servi tel quel par le serveur.
