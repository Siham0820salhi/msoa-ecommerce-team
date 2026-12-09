# LAB 6 : image Docker du service Orders

Zineb ABRABRI. Service Orders, port 8084.

## Fichiers

| Fichier | Rôle |
|---|---|
| `orders/Dockerfile` | Construction de l'image |
| `orders/.dockerignore` | Exclut `.env`, `*.db`, `__pycache__`, `tests/`, `venv/` du contexte de build |
| `orders/docker.env.example` | Valeurs des variables dans le réseau Docker Compose |

## Image

- Base : `python:3.13-slim`.
- Dépendances installées avant la copie du code, pour profiter du cache de build.
- Le conteneur tourne avec un utilisateur non-root (`appuser`).
- Commande : `uvicorn app.main:app --host 0.0.0.0 --port 8084`.
- `HEALTHCHECK` sur `GET /health`.
- Taille obtenue : 324 Mo (`docker images`).

## Configuration

Aucune valeur n'est écrite dans le code : tout passe par des variables d'environnement.

| Variable | Valeur en Docker | Valeur en local |
|---|---|---|
| `AUTH_URL` | `http://auth:8081` | `http://localhost:8081` |
| `CATALOG_URL` | `http://catalog:8082` | `http://localhost:8082` |
| `INVENTORY_URL` | `http://inventory:8083` | `http://localhost:8083` |
| `SHIPPING_URL` | `http://shipping:8086` | `http://localhost:8086` |
| `INVENTORY_GRPC_TARGET` | `inventory-grpc:50051` | `localhost:50051` |
| `KAFKA_BOOTSTRAP_SERVERS` | `kafka:29092` | `localhost:9092` |
| `DATABASE_URL` | `sqlite:////data/orders.db` | `sqlite:///./orders.db` |

`DATABASE_URL` et `PORT` ont une valeur par défaut dans l'image. Les six autres sont à fournir au lancement (Compose ou `--env-file`). Sans elles, Orders garde les valeurs `localhost`, qui ne fonctionnent pas dans un conteneur.

## Données

La base SQLite est dans `/data`, déclaré comme volume. Les commandes survivent ainsi à la suppression du conteneur. Dans Compose : un volume nommé monté sur `/data`.

## Construire et tester l'image seule

```bash
cd orders
docker build -t zinebabrabri/msoa-orders:1.0 .

# Test isolé : sans les autres services, on coupe l'authentification distante.
docker run --rm -d --name orders-test -p 8084:8084 -e AUTH_MODE=disabled -v orders-data:/data zinebabrabri/msoa-orders:1.0
curl http://localhost:8084/health        # {"service":"orders","status":"UP"}
docker exec orders-test ls /data          # orders.db
docker exec orders-test sh -c "ls -a /app; find /app -name '*.db' -o -name '.env' -o -name __pycache__"
docker stop orders-test
```

La dernière commande `docker exec` vérifie qu'il n'y a ni `.env`, ni `.db`, ni `__pycache__` dans `/app`.

## Publier

Image publiée le 9 décembre 2026 : `zinebabrabri/msoa-orders:1.0`.

```bash
docker login
docker push zinebabrabri/msoa-orders:1.0
```

## Réponses aux questions Q4 à Q9 (service Orders)

### Q4. Environnement d'exécution

**a. Langage, version et dépendances.**
Orders est écrit en Python et tourne avec Python 3.13. Ses dépendances sont listées dans `orders/requirements.txt` :

| Dépendance | Rôle dans Orders |
|---|---|
| `fastapi`, `uvicorn` | API REST et serveur web |
| `sqlalchemy` | Accès à la base SQLite des commandes |
| `pydantic` | Validation des requêtes |
| `httpx` | Appels REST vers Auth, Catalog, Inventory et Shipping |
| `grpcio`, `protobuf` | Appels gRPC vers Inventory (réservation du stock) |
| `kafka-python` | Publication des événements `OrderCreated` vers Kafka |
| `python-dotenv` | Lecture d'un fichier `.env` en local |
| `pytest`, `pytest-asyncio`, `anyio`, `grpcio-tools` | Tests et génération du code gRPC : utiles au développement seulement |

Orders dépend aussi de services extérieurs au conteneur : Auth, Catalog, Inventory (REST et gRPC), Shipping et Kafka. Leurs adresses sont données par des variables d'environnement.

**b. Image de base.**
`python:3.13-slim`.

- Compatibilité : c'est la version de Python utilisée en développement, et toutes les dépendances fournissent des paquets précompilés pour cette version sur Debian. Aucune compilation n'est nécessaire.
- Taille : la variante `slim` pèse environ 120 à 150 Mo, contre environ 1 Go pour `python:3.13` complète, qui contient des compilateurs et des outils inutiles ici.
- `python:3.13-alpine` est encore plus petite, mais elle utilise une autre bibliothèque C (musl). `grpcio` y est plus difficile à installer et le build peut devenir très long. On ne la retient pas.

**c. Instruction.**

```dockerfile
FROM python:3.13-slim
```

### Q5. Fichiers de l'application

**a. Fichiers nécessaires à l'exécution.**
- `requirements.txt` : la liste des dépendances.
- le dossier `app/` : le code du service (configuration, routes, modèles, clients REST, gRPC et Kafka).
- `main.py` : le point d'entrée utilisé en local.

**b. Fichiers exclus du contexte de build.**

| Exclu | Pourquoi |
|---|---|
| `.env`, `.env.*` | Ils peuvent contenir des secrets et des adresses `localhost`. La configuration doit être donnée au lancement, pas figée dans l'image. |
| `*.db` | Une base locale contient des données de test. Les données doivent vivre dans un volume, pas dans l'image. |
| `__pycache__/`, `*.pyc`, `.pytest_cache/` | Fichiers générés par Python sur la machine de développement. Ils alourdissent l'image et peuvent ne pas correspondre à la version de Python du conteneur. |
| `venv/` | L'environnement virtuel local est très lourd et propre à la machine. Les dépendances sont réinstallées dans l'image. |
| `tests/`, `README.md` | Inutiles pour faire tourner le service. |
| `.git`, `Dockerfile`, `.dockerignore` | Inutiles dans l'image. |

Le fichier est `orders/.dockerignore`. Exclure ces fichiers rend aussi le build plus rapide, car Docker envoie moins de fichiers au moteur.

**c. Répertoire de travail.**

```dockerfile
WORKDIR /app
```

### Q6. Dépendances et cache

**a. Commande d'installation.**

```bash
pip install -r requirements.txt
```

**b. Avant ou après la copie du code ?**
Avant. Docker construit l'image couche par couche et réutilise une couche tant que ce qu'elle copie n'a pas changé. Dès qu'une couche change, toutes les couches suivantes sont reconstruites.

Le code change souvent, `requirements.txt` change rarement. Si on copie d'abord seulement `requirements.txt` puis qu'on installe, la couche d'installation reste en cache quand on modifie le code. Le build prend alors quelques secondes. Si on copiait tout le code avant, chaque petite modification relancerait toute l'installation.

**c. Instructions.**

```dockerfile
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY main.py .
```

La variable `PIP_NO_CACHE_DIR=1` évite de garder les archives téléchargées par pip dans l'image.

### Q7. Exécution

**a. Port.**
Orders écoute sur le port 8084.

```dockerfile
EXPOSE 8084
```

**b. Commande de lancement.**

```dockerfile
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8084"]
```

`--host 0.0.0.0` est indispensable. Avec la valeur par défaut `127.0.0.1`, le service n'écouterait que l'intérieur du conteneur et resterait injoignable depuis l'extérieur.

**c. `EXPOSE` suffit-il pour accéder au service depuis la machine hôte ?**
Non. `EXPOSE` est seulement une information : il indique le port sur lequel le service écoute. Il n'ouvre rien sur la machine hôte. Pour y accéder, il faut publier le port au lancement avec `-p 8084:8084` (ou `ports:` dans Compose). Entre conteneurs du même réseau Docker, le port est joignable sans publication, par le nom du service : `http://orders:8084`.

### Q8. Optimisation de l'image

**a. Phase de compilation ?**
Non. Python est un langage interprété : le code source est exécuté directement. Les dépendances qui contiennent du code compilé (`grpcio`, `pydantic`, `sqlalchemy`) sont téléchargées déjà compilées.

**b. Un build multi-étapes réduirait-il la taille ?**
Très peu. Un build multi-étapes sert surtout à laisser dans une première étape les outils de compilation (compilateur, JDK, Node) et à ne garder que le résultat. Ici il n'y a ni compilateur ni résultat de compilation à séparer : l'image finale contiendrait le même Python et les mêmes dépendances.

On garde donc un Dockerfile à une seule étape, plus simple à lire. La taille est réduite autrement :
- image de base `slim` ;
- `PIP_NO_CACHE_DIR=1`, pour ne pas garder le cache de pip ;
- `.dockerignore`, pour ne pas copier `venv/`, les tests et les caches.

Une amélioration possible serait de séparer les dépendances de test (`pytest`, `grpcio-tools`) dans un fichier à part, pour ne pas les installer dans l'image.

### Q9. Construction et validation

**a. Construire l'image.**

```bash
cd orders
docker build -t zinebabrabri/msoa-orders:1.0 .
```

**b. Lancer un conteneur.**

```bash
docker run -d --name orders -p 8084:8084 -e AUTH_MODE=disabled -v orders-data:/data zinebabrabri/msoa-orders:1.0
```

- `-p 8084:8084` publie le port sur la machine hôte.
- `-v orders-data:/data` garde la base SQLite dans un volume.
- `-e AUTH_MODE=disabled` sert uniquement au test de l'image seule, quand Auth n'est pas lancé. Dans Compose on garde `AUTH_MODE=remote`.

**c. Tests des endpoints.**

| Test | Commande | Résultat attendu |
|---|---|---|
| Santé | `curl http://localhost:8084/health` | 200, `{"service":"orders","status":"UP"}` |
| Liste des commandes | `curl "http://localhost:8084/api/orders?userId=1"` | 200, liste JSON (vide au premier lancement) |
| Paramètre manquant | `curl http://localhost:8084/api/orders` | 400, `{"message":"Query parameter userId is required"}` |
| Authentification active | même requête avec `AUTH_MODE=remote` et sans jeton | 401, `{"message":"Authentication required"}` |
| Base dans le volume | `docker exec orders ls /data` | `orders.db` |
| Image propre | `docker exec orders sh -c "find /app -name '*.db' -o -name '.env' -o -name __pycache__"` | aucune ligne |
| Persistance | créer une commande, `docker rm -f orders`, relancer le conteneur, relire la liste | la commande est toujours là |

Ces tests ont été exécutés le 9 décembre 2026 sur l'image construite. Tous donnent le résultat attendu, et le conteneur est déclaré `healthy`. La sortie complète est dans `docs/tests/lab6/zineb-build-tests.txt`. Le test de persistance (dernière ligne) reste à faire dans Compose.

### Captures (Zineb ABRABRI)

Chaque capture porte mon nom dans le nom du fichier, dans le titre de la fenêtre et dans la dernière ligne affichée.

| Question | Capture |
|---|---|
| Q9a : build de l'image | ![Build de l'image Orders](../tests/lab6/zineb-orders-build.png) |
| Q9b et Q9c : conteneur et tests des endpoints | ![Conteneur Orders et tests](../tests/lab6/zineb-orders-container-tests.png) |
| Q10a : publication sur Docker Hub | ![Publication sur Docker Hub](../tests/lab6/zineb-dockerhub-push.png) |
