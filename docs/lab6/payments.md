# LAB 6 : conteneurisation du microservice Payments

Service : **Payments**, port **8085**, producteur RabbitMQ (LAB 4).
Fichiers : [`payments/Dockerfile`](../../payments/Dockerfile), [`payments/.dockerignore`](../../payments/.dockerignore).

---

## Q4. Environnement d'exécution

### a. Langage, version et dépendances

| | |
|---|---|
| Langage | Python |
| Version testée en local | 3.13.5 |
| Version de l'image | 3.12 (voir justification ci-dessous) |
| Framework web | FastAPI 0.115.5 servi par Uvicorn 0.32.1 |
| ORM | SQLAlchemy 2.0.36 sur SQLite |
| Client AMQP | pika 1.3.2 |
| Autres | pydantic 2.10.1, python-dotenv 1.0.1, httpx 0.28.0 |

Aucune dépendance système : pas de compilateur, pas de bibliothèque native à
installer. SQLite est inclus dans la bibliothèque standard de Python.

### b. Choix de l'image de base

`python:3.12-slim`.

- **Compatibilité.** Le code utilise la syntaxe `str | None` (Python ≥ 3.10) et
  `dict[str, str]` (≥ 3.9). La version 3.12 les accepte et dispose de roues
  (*wheels*) précompilées pour toutes les dépendances épinglées, y compris
  `uvloop` et `httptools` tirés par `uvicorn[standard]`. Choisir 3.12 plutôt
  que 3.13 évite une compilation depuis les sources si une roue manque, ce qui
  exigerait d'installer `gcc` dans l'image.
- **Taille.** La variante `slim` pèse environ 120 Mo contre environ 1 Go pour
  l'image `python` complète : elle retire la documentation, les en-têtes de
  développement et la chaîne de compilation, inutiles ici puisque rien n'est
  compilé. Une image `alpine` serait encore plus petite, mais elle utilise
  `musl` au lieu de `glibc`, ce qui invalide les roues binaires courantes et
  rallonge la construction.

### c. Instruction FROM

```dockerfile
FROM python:3.12-slim
```

---

## Q5. Fichiers de l'application

### a. Fichiers nécessaires à l'exécution

| Fichier ou dossier | Rôle |
|---|---|
| `app/` | Le code du service : routes, modèles, schémas, services, `events/` (producteur RabbitMQ) |
| `main.py` | Point d'entrée secondaire, pratique en local |
| `requirements.txt` | Liste des dépendances |
| `schema.sql`, `seed.sql` | Appliqués au démarrage par `init_db()` |

### b. Fichiers exclus du contexte de construction

Le fichier [`.dockerignore`](../../payments/.dockerignore) les écarte. Chaque
exclusion a une raison précise :

| Exclusion | Justification |
|---|---|
| `.env` | **Secret.** `INTERNAL_API_KEY` y figure. Une image publiée sur Docker Hub est publique : la clé serait lisible par tout le monde avec `docker history`. Elle est fournie à l'exécution. |
| `*.db` | L'état appartient à un volume, pas à l'image. Copier le `payments.db` d'un développeur diffuserait ses données de test et masquerait les bogues d'initialisation du schéma. |
| `__pycache__/`, `*.pyc` | Octets compilés pour une autre version de Python ; ils seraient ignorés, voire nuisibles. |
| `tests/`, `.pytest_cache/` | Inutiles à l'exécution. Les retirer réduit la taille et la surface d'attaque ; les tests sont lancés sur l'hôte. |
| `.git/` | Volumineux, et **change à chaque commit** : sa présence invaliderait le cache de la couche `COPY . .` sans raison. |
| `*.log`, `.vscode/`, `.idea/` | Bruit local. |

### c. Répertoire de travail

```dockerfile
WORKDIR /app
```

Le code est donc en `/app`, et la base de données dans un répertoire distinct,
`/data`, pour que le volume monté ne recouvre jamais le code.

---

## Q6. Dépendances et cache de couches

### a. Commande d'installation

```dockerfile
RUN pip install --no-cache-dir -r requirements.txt
```

`--no-cache-dir` empêche pip de conserver les archives téléchargées dans
l'image : elles ne servent plus une fois l'installation faite.

### b. Avant ou après la copie du code ?

**Avant**, et c'est le point central de l'optimisation.

Docker met en cache chaque instruction sous forme de couche. Une couche est
réutilisée tant que son entrée est inchangée ; dès qu'une couche est
invalidée, **toutes les suivantes le sont aussi**.

- Si l'on écrit `COPY . .` puis `RUN pip install`, la moindre modification
  d'une ligne de code change le contexte copié, invalide la couche `COPY`,
  donc aussi la couche `pip install` : **toutes les dépendances sont
  réinstallées à chaque construction**, pour une minute ou plus à chaque fois.
- En copiant d'abord `requirements.txt` seul, la couche `pip install` ne
  dépend que de ce fichier. Modifier le code n'invalide que la couche
  `COPY . .`, qui est quasi instantanée. Les dépendances ne sont réinstallées
  que lorsqu'on les change réellement.

### c. Instructions correspondantes

```dockerfile
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
```

---

## Q7. Exécution

### a. Port et instruction EXPOSE

Le service écoute sur **8085**.

```dockerfile
EXPOSE 8085
```

### b. Commande de lancement

```dockerfile
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8085"]
```

Deux points importants :

- `--host 0.0.0.0` est **obligatoire**. Avec la valeur par défaut `127.0.0.1`,
  Uvicorn n'écouterait que sur la boucle locale du conteneur : ni l'hôte ni les
  autres conteneurs ne pourraient l'atteindre, et le service paraîtrait
  injoignable alors qu'il tourne.
- La **forme exec** (tableau JSON) fait d'Uvicorn le processus PID 1. Il reçoit
  donc `SIGTERM` directement lors d'un `docker compose down`, et le
  `OutboxWorker` lancé dans le *lifespan* FastAPI est arrêté proprement. La
  forme *shell* interposerait `/bin/sh`, qui ne transmet pas le signal : le
  conteneur serait tué de force après le délai de grâce.

### c. EXPOSE suffit-il à rendre le service accessible depuis l'hôte ?

**Non.** `EXPOSE` est purement déclaratif : il documente le port à l'intention
des lecteurs et des outils, et permet à `docker run -P` de choisir un port au
hasard. Il n'ouvre rien.

Pour atteindre le service depuis la machine hôte, il faut une **publication**
explicite :

- `docker run -p 8085:8085 ...`
- ou, dans Compose : `ports: ["8085:8085"]`

En revanche, les autres conteneurs du même réseau Docker joignent Payments
**sans aucune publication**, par `http://payments:8085`.

---

## Q8. Optimisation de l'image

### a. Le service a-t-il une phase de compilation ?

**Non.** Python est interprété, il n'y a ni étape de *build*, ni binaire à
produire, ni fichiers d'actifs à compiler.

### b. Un *multi-stage build* réduirait-il l'image finale ?

**Non, pas de façon utile ici**, et le Dockerfile reste donc en une seule
étape. Le *multi-stage* sert à écarter de l'image finale des outils présents
uniquement pour construire : compilateur C, JDK, `node_modules` de
développement. Ici, l'image finale ne contient que l'interpréteur, les
dépendances d'exécution et le code source — toutes choses nécessaires au
démarrage. Une seconde étape se contenterait de recopier la même chose.

Le gain réel vient d'ailleurs, et il est déjà appliqué :

- `python:3.12-slim` plutôt que `python:3.12` (environ 120 Mo au lieu d'environ 1 Go) ;
- `pip install --no-cache-dir` ;
- un `.dockerignore` strict (ni `tests/`, ni `.git/`, ni bases locales).

*Nuance honnête :* un *multi-stage* deviendrait pertinent si une dépendance
devait un jour être compilée (installation de `gcc` dans une étape de
construction, puis copie des seules roues produites). Ce n'est pas le cas
avec la liste de dépendances actuelle.

---

## Q9. Construction et validation

### a. Construire l'image

```bash
cd payments
docker build -t msoa-payments:1.0 .
```

### b. Instancier un conteneur

Seul, sans le reste de la plateforme :

```bash
docker run -d --name payments \
  -p 8085:8085 \
  -e OUTBOX_PUBLISHER_ENABLED=false \
  -v payments-data:/data \
  msoa-payments:1.0
```

`OUTBOX_PUBLISHER_ENABLED=false` évite que le publicateur tente d'atteindre un
courtier absent lors d'un essai isolé. Dans la plateforme complète, il reste à
`true`.

Sur le réseau de la plateforme :

```bash
docker run -d --name payments \
  --network msoa-net \
  -p 8085:8085 \
  -e RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672/%2F \
  -e ORDERS_URL=http://orders:8084 \
  -e INTERNAL_API_KEY=msoa-internal-dev-key \
  -v payments-data:/data \
  msoa-payments:1.0
```

### c. Vérifier les points d'entrée REST

```bash
curl http://localhost:8085/health
curl http://localhost:8085/api/payments
curl -X POST http://localhost:8085/api/payments \
  -H "Content-Type: application/json" \
  -d '{"orderId":"order-docker-1","amount":150,"method":"CARD"}'
curl http://localhost:8085/api/payments/order/order-docker-1
curl http://localhost:8085/api/payments/outbox
```

Résultats attendus : `200` sur `/health` et la liste, `201` à la création,
`200` sur la lecture par commande, et un événement `PaymentSucceeded` à l'état
`PENDING` dans l'*outbox* tant que le courtier n'a pas confirmé.

**État d'exécution : exécuté le 2026-12-09.** Image construite (**275 Mo**),
conteneur démarré, points d'entrée vérifiés un par un :

```
docker ps  -> Up (healthy)  0.0.0.0:8085->8085/tcp
docker logs-> INFO: Started server process [1]      <- uvicorn est bien PID 1

GET  /health                      200  {"service":"payments","status":"UP"}
GET  /api/payments                200  [payment-demo-001]   <- seed.sql appliqué
POST /api/payments                201  order-docker-1
GET  /api/payments/order/...      200
GET  /api/payments/outbox         200  PaymentSucceeded / PENDING
POST (même orderId)               409  <- conflit préservé
```

Le conteneur est passé `healthy` de lui-même : le `HEALTHCHECK` inscrit dans
l'image fonctionne.

---

## Chaîne complète en conteneurs

Testée le 2026-12-09 sur le réseau `msoa-net`, avec RabbitMQ conteneurisé et
le consommateur Shipping :

```
POST /api/payments  (order-docker-2, 320.50 MAD)        -> 201
outbox après 2 s    status=PUBLISHED, attempts=1, publishedAt renseigné
consommateur        Created shipment 19bf5a7a... for order order-docker-2
                    Event 4c69496f... -> CREATED, acked
file shipment.requests        0 message en attente
file shipment.requests.dlq    0 message
GET /api/shipments/order/order-docker-2  -> 200, suivi MSOA-A4SZJ35D
```

L'`eventId` de l'*outbox* et celui que le consommateur acquitte sont le même :
le message a bien traversé le courtier. L'adresse provient de Payments, qui
l'a lue sur Orders avec l'en-tête `X-Service-Key` depuis son conteneur.

### Persistance vérifiée (Q12)

Les deux conteneurs ont été **détruits** (`docker rm -f`), puis recréés sur les
mêmes volumes :

```
GET /api/payments/order/order-docker-2   -> 200, même id, même createdAt
GET /api/shipments/order/order-docker-2  -> 200, même suivi MSOA-A4SZJ35D
outbox                                   -> PUBLISHED, attempts=1
```

`attempts` reste à 1 : le publicateur redémarré n'a **pas** réémis l'événement.
Aucun message en double après un redémarrage.

---

## Deux défauts corrigés pendant la conteneurisation

### 1. `init_db()` ignorait `DATABASE_URL`

`app/database.py` fixait le chemin à `BASE_DIR / "payments.db"`. Avec
`DATABASE_URL=sqlite:////data/payments.db`, SQLAlchemy aurait lu `/data` tandis
que le schéma aurait été créé dans l'image : le service démarre, puis échoue
sur `no such table`. Le chemin est maintenant déduit de la même URL que le
moteur, et le répertoire parent est créé s'il manque.

### 2. Conséquence vérifiée sur l'hôte

Avec `DATABASE_URL` pointant vers un répertoire **inexistant**, pour imiter un
volume vide au premier démarrage :

```
répertoire créé automatiquement
tables présentes   : ['payments', 'outbox_events']
POST /api/payments : 201
lignes écrites     : [('order-demo-001', 199.0, 'SUCCESS'),
                      ('lab6-docker-test', 150.0, 'SUCCESS')]
outbox_events      : [('6f185189', 'PaymentSucceeded', 'PENDING')]
base du dépôt      : intacte (non modifiée)
```

Le `seed.sql` est bien appliqué, l'écriture atterrit dans le volume, et
l'événement d'*outbox* est créé comme en LAB 4.

### 3. Tests

`pytest` : **25 tests passés**, soit le même total qu'avant la
conteneurisation. Aucun point d'entrée REST ni aucun comportement de
messagerie n'a été modifié.

---

## Publication (Q10a)

```bash
docker tag msoa-payments:1.0 hasnaeelmir/msoa-payments:1.0
docker login
docker push hasnaeelmir/msoa-payments:1.0
```

Un coéquipier la récupère ainsi :

```bash
docker pull hasnaeelmir/msoa-payments:1.0
```

**État : publiée le 2026-12-09.**

```
hasnaeelmir/msoa-payments:1.0
digest   sha256:b78936dfa619d6891e9df2d623510a95475201787f9560ec84d7b91bf1a3a87f
is_private : False      <- dépôt public, accessible aux coéquipiers
docker pull hasnaeelmir/msoa-payments:1.0  -> Image is up to date
```

Le *digest* distant est exactement celui produit par la construction locale :
l'image publiée est celle qui a été testée, à l'octet près.

---

## Intégration à la composition de l'équipe

Nom de service imposé : **`payments`**. Extrait à reprendre tel quel :

```yaml
  payments:
    image: hasnaeelmir/msoa-payments:1.0
    environment:
      RABBITMQ_URL: amqp://guest:guest@rabbitmq:5672/%2F
      ORDERS_URL: http://orders:8084
      INTERNAL_API_KEY: ${INTERNAL_API_KEY:-msoa-internal-dev-key}
    volumes:
      - payments-data:/data
    depends_on:
      rabbitmq:
        condition: service_started
    ports:
      - "8085:8085"
```

`INTERNAL_API_KEY` doit avoir **la même valeur que celle d'Orders**, sinon les
appels service à service reçoivent `401` et l'enrichissement d'adresse échoue.

La publication du port 8085 n'est utile qu'au diagnostic : en fonctionnement
normal, le navigateur passe par la *gateway* et Payments n'a pas besoin d'être
joignable depuis l'hôte.
