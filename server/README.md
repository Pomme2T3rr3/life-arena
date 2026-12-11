# Serveur Life Arena

Serveur autoritaire : simulation Life en C, entités et règles en Python,
WebSocket binaire. Cette partie est encore en M0 : elle contient la config, le
protocole et le pont moteur, pas encore de boucle de salle.

```
src/life_arena/
  config.py    constantes, patterns, constructions
  protocol.py  frames et messages binaires
  world.py     pont ctypes vers engine/bin/liblife
tests/         tests unitaires + intégration moteur
```

Tests (depuis la racine du dépôt) :

```powershell
python -m unittest discover -s server/tests -v
```

Le test moteur est ignoré si `liblife` n'est pas compilé. Pour le pointer vers
une compilation existante :

```powershell
$env:LIFE_LIB = "..\Projet_Jeu_de_la_vie\bin\liblife.dll"
python -m unittest discover -s server/tests -v
```
