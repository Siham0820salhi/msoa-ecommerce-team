# LAB 6 : conteneurisation de Catalog et Inventory (Siham SALHI)

## Q4. Environnement
- Langage : Python 3.11. Dépendances : FastAPI, Uvicorn ; Inventory ajoute gRPC (`grpcio`) et `protobuf`.
- Image de base : `python:3.11-slim`.
- Justification : même version que le développement ; environ 120 Mo contre environ 1 Go pour l'image complète ; `alpine` est plus petite mais utilise musl, ce qui complique l'installation de `grpcio`.
- `FROM python:3.11-slim`

## Q5. Fichiers
- Nécessaires : `main.py`, la base de départ ; Inventory ajoute `grpc_server.py`, `inventory_pb2.py`, `inventory_pb2_grpc.py`.
- Exclus (`.dockerignore`) : `venv/` (l'image réinstalle les dépendances), `__pycache__`, `.env` (secrets), `.git`, sauvegardes `*.backup.db`, scripts SQL et README (inutiles à l'exécution).
- `WORKDIR /app`

## Q6. Dépendances et cache
- Commande : `pip install --no-cache-dir -r requirements.txt`.
- Les dépendances sont installées **avant** de copier le code. Docker met en cache chaque instruction : tant que `requirements.txt` ne change pas, la couche `pip install` est réutilisée, même quand le code change. Les reconstructions sont rapides.

## Q7. Exécution
- Catalog : port 8082 ; Inventory : 8083 (REST) et 50051 (gRPC).
- Commande : `uvicorn main:app --host 0.0.0.0 --port <port>`. L'adresse `0.0.0.0` est indispensable : avec `127.0.0.1`, le service serait injoignable depuis l'extérieur du conteneur.
- `EXPOSE` ne rend **pas** le service accessible depuis l'hôte : c'est de la documentation. Il faut publier le port (`-p 8082:8082`, ou `ports:` dans Compose).

## Q8. Optimisation
- Aucune phase de compilation : Python est interprété, et le code gRPC est déjà généré.
- Un build multi-étapes gagnerait peu : il n'y a ni compilateur ni artefact de build à écarter. Il aurait un intérêt seulement si des dépendances devaient être compilées. Nous gardons donc `python:3.11-slim` avec `--no-cache-dir`.

## Q9. Build et validation
```bash
docker build -t sihamsalhi/msoa-catalog:1.0 catalog
docker run --rm -p 8082:8082 sihamsalhi/msoa-catalog:1.0
```
Tests : `GET /products` (6 produits), `GET /v2/products/1`, `GET /products/999` (404). Pour Inventory : `GET /api/inventory/1`, puis `grpc_client_test.py` contre le conteneur gRPC (6 résultats identiques au LAB 4). Captures : `docs/tests/lab6/`.