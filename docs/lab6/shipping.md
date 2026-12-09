# LAB 6 : conteneurisation du microservice Shipping

Service : **Shipping**, port **8086**, consommateur RabbitMQ (LAB 4).
Fichiers : [`shipping/Dockerfile`](../../shipping/Dockerfile), [`shipping/.dockerignore`](../../shipping/.dockerignore).

## Particularité : une image, deux conteneurs

Shipping se compose de **deux processus** depuis le LAB 4 :

| Processus | Rôle | Lancement |
|---|---|---|
| API REST | sert `/api/shipments` sur 8086 | `uvicorn app.main:app` (CMD par défaut) |
| Consommateur | lit la file `shipment.requests` | `python consumer_main.py` |

Ils partagent le même code et la **même base de données**. Une seule image est
donc construite, et la composition en démarre deux conteneurs : le second
surcharge `command`. Les séparer en deux images dupliquerait le code pour rien.

---

## Q4. Environnement d'exécution

### a. Langage, version et dépendances

| | |
|---|---|
| Langage | Python |
| Version testée en local | 3.13.5 |
| Version de l'image | 3.12 (voir ci-dessous) |
| Framework web | FastAPI 0.115.5 servi par Uvicorn 0.32.1 |
| ORM | SQLAlchemy 2.0.36 sur SQLite |
| Client AMQP | pika 1.3.2 |
| Autres | pydantic 2.10.1, python-dotenv 1.0.1, httpx 0.28.0 |

Aucune dépendance système : rien à compiler, SQLite est dans la bibliothèque
standard.

### b. Choix de l'image de base

`python:3.12-slim`, pour les mêmes raisons que Payments :

- **Compatibilité.** Le code emploie `str | None` (Python ≥ 3.10). La 3.12
  dispose de roues précompilées pour toutes les dépendances épinglées, dont
  `uvloop` et `httptools` ; aucun compilateur n'est donc requis dans l'image.
- **Taille.** `slim` pèse environ 120 Mo contre environ 1 Go pour l'image
  complète. `alpine` serait plus petite encore mais repose sur `musl`, ce qui
  invaliderait les roues binaires et rallongerait la construction.

### c. Instruction FROM

```dockerfile
FROM python:3.12-slim
```

---

## Q5. Fichiers de l'application

### a. Fichiers nécessaires à l'exécution

| Fichier ou dossier | Rôle |
|---|---|
| `app/` | Routes, modèles, schémas, services, `events/` (consommateur, gestionnaire, idempotence) |
| `consumer_main.py` | **Point d'entrée du consommateur**, indispensable au second conteneur |
| `main.py` | Point d'entrée secondaire de l'API, pratique en local |
| `requirements.txt` | Dépendances |
| `schema.sql`, `seed.sql` | Appliqués au démarrage par `init_db()` |

### b. Fichiers exclus du contexte de construction

Voir [`.dockerignore`](../../shipping/.dockerignore).

| Exclusion | Justification |
|---|---|
| `.env` | **Secret** : contient `INTERNAL_API_KEY`. Une image publique exposerait la clé via `docker history`. Elle est fournie à l'exécution. |
| `*.db` | L'état va dans un volume. Copier un `shipping.db` local diffuserait des expéditions de test et masquerait les bogues d'initialisation. |
| `__pycache__/`, `*.pyc` | Octets compilés pour une autre version de Python. |
| `tests/`, `.pytest_cache/` | Inutiles à l'exécution ; les retirer réduit la taille et la surface d'attaque. |
| `.git/` | Volumineux et modifié à chaque commit : invaliderait inutilement le cache de `COPY . .`. |
| `*.log`, `.vscode/`, `.idea/` | Bruit local. |

### c. Répertoire de travail

```dockerfile
WORKDIR /app
```

La base vit dans `/data`, séparé du code, pour que le volume ne recouvre pas
`/app`.

---

## Q6. Dépendances et cache de couches

### a. Commande d'installation

```dockerfile
RUN pip install --no-cache-dir -r requirements.txt
```

### b. Avant ou après la copie du code ?

**Avant.** Docker réutilise une couche tant que son entrée ne change pas, et
l'invalidation d'une couche invalide **toutes les suivantes**.

Avec `COPY . .` placé en premier, modifier une ligne du consommateur
invaliderait la copie, donc aussi `pip install` : réinstallation complète des
dépendances à chaque construction. En copiant d'abord `requirements.txt` seul,
la couche d'installation ne dépend que de ce fichier ; les modifications de
code ne réinvalident qu'une copie quasi instantanée.

### c. Instructions correspondantes

```dockerfile
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
```

---

## Q7. Exécution

### a. Port et instruction EXPOSE

L'API REST écoute sur **8086**.

```dockerfile
EXPOSE 8086
```

Le conteneur consommateur n'expose aucun port : il ne sert pas de HTTP, il
ouvre une connexion **sortante** vers RabbitMQ.

### b. Commande de lancement

```dockerfile
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8086"]
```

Le conteneur consommateur la remplace par `["python", "consumer_main.py"]`.

- `--host 0.0.0.0` est **obligatoire** : sur `127.0.0.1`, le service
  n'écouterait que la boucle locale du conteneur et paraîtrait injoignable.
- La **forme exec** fait du processus le PID 1. C'est déterminant pour le
  consommateur : son gestionnaire `SIGTERM` peut alors arrêter la consommation
  et fermer le canal proprement. Avec la forme *shell*, `/bin/sh` ne
  retransmet pas le signal et le conteneur serait tué au milieu d'un message,
  qui serait redistribué — géré par l'idempotence, mais inutilement.

### c. EXPOSE suffit-il à rendre le service accessible depuis l'hôte ?

**Non.** `EXPOSE` ne fait que déclarer le port ; il n'ouvre rien. Il faut
publier explicitement : `docker run -p 8086:8086` ou `ports: ["8086:8086"]`
dans Compose. Les autres conteneurs, eux, joignent `http://shipping:8086`
sans aucune publication.

---

## Q8. Optimisation de l'image

### a. Phase de compilation ?

**Non.** Python est interprété ; aucun artefact à produire.

### b. Un *multi-stage build* aiderait-il ?

**Non, pas utilement.** Le *multi-stage* écarte de l'image finale les outils
qui n'ont servi qu'à construire. Ici l'image ne contient que l'interpréteur,
les dépendances d'exécution et le code : tout est nécessaire au démarrage. Une
seconde étape recopierait la même chose.

Les gains réels, déjà appliqués : base `slim`, `--no-cache-dir`, et un
`.dockerignore` strict. Le *multi-stage* redeviendrait pertinent si une
dépendance devait être compilée, ce qui n'est pas le cas aujourd'hui.

---

## Q9. Construction et validation

### a. Construire l'image

```bash
cd shipping
docker build -t msoa-shipping:1.0 .
```

### b. Instancier les conteneurs

L'API REST :

```bash
docker run -d --name shipping \
  -p 8086:8086 \
  -v shipping-data:/data \
  msoa-shipping:1.0
```

Le consommateur, **sur le même volume** :

```bash
docker run -d --name shipping-consumer \
  --network msoa-net \
  -e RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672/%2F \
  -e ORDERS_URL=http://orders:8084 \
  -e INTERNAL_API_KEY=msoa-internal-dev-key \
  -v shipping-data:/data \
  msoa-shipping:1.0 \
  python consumer_main.py
```

### c. Vérifier les points d'entrée REST

```bash
curl http://localhost:8086/health
curl http://localhost:8086/api/shipments
curl -X POST http://localhost:8086/api/shipments \
  -H "Content-Type: application/json" \
  -d '{"orderId":"order-docker-1","address":{"name":"Hasnae","address":"12 Rue Al Andalous","city":"Rabat"}}'
curl -X PATCH http://localhost:8086/api/shipments/<id>/status \
  -H "Content-Type: application/json" -d '{"status":"SHIPPED"}'
```

Attendu : `200` sur `/health` et la liste, `201` à la création avec un numéro
de suivi `MSOA-…`, `200` sur une transition valide et `422` sur une transition
interdite (`PREPARING` vers `DELIVERED`).

**État d'exécution : exécuté le 2026-12-09.** Image construite (**275 Mo**),
les deux conteneurs démarrés depuis la même image :

```
shipping           Up (healthy)   0.0.0.0:8086->8086/tcp
shipping-consumer  Up (healthy)   aucun port publie

GET   /health                         200  {"service":"shipping","status":"UP"}
POST  /api/shipments                  201  suivi MSOA-SNKBPWQU
PATCH .../status  PREPARING->SHIPPED  200
PATCH .../status  SHIPPED->PREPARING  422  <- transition interdite preservee
GET   /api/shipments                  200  [shipment-demo-001]  <- seed applique
```

---

## Ce qui a été vérifié

### 1. Le consommateur ne survivait pas au démarrage de RabbitMQ

C'est le défaut le plus important trouvé pendant ce LAB.

La boucle de reconnexion n'interceptait que `AMQPError`. Or, pendant les
premières secondes d'un `docker compose up`, le nom d'hôte `rabbitmq` n'est pas
encore résolvable et pika lève alors `socket.gaierror`, **qui n'est pas une
`AMQPError`** :

```
rabbitmq-nonexistent-host:5672  -> gaierror             AMQPError ? False
127.0.0.1:1                     -> AMQPConnectionError  AMQPError ? True
```

Autrement dit : un port fermé était bien réessayé, mais un nom non résolu
faisait **planter le conteneur consommateur** au lieu d'attendre le courtier.
La clause intercepte désormais `(AMQPError, OSError)` — `socket.gaierror`
hérite d'`OSError`.

Un test de non-régression a été ajouté (`test_consumer_retries_when_broker_hostname_does_not_resolve`)
et **vérifié dans les deux sens** : il échoue sur l'ancien code
(`gaierror` remonte) et passe avec la correction.

**Confirmé en conteneur réel.** Le consommateur a été démarré *avant* RabbitMQ,
donc avec un nom d'hôte `rabbitmq` impossible à résoudre. Journal du conteneur :

```
socket.gaierror: [Errno -5] No address associated with hostname
WARNING [shipping-consumer] Broker unavailable (...). Reconnecting in 4s
```

Le conteneur est resté vivant **17 minutes**, en doublant le délai jusqu'au
plafond de 30 s, puis s'est connecté seul dès que le courtier a été prêt :

```
Connection workflow succeeded: <SelectConnection OPEN ... host=rabbitmq port=5672>
Consumer connected, queue shipment.requests (DLQ shipment.requests.dlq)
Waiting for messages. Press CTRL+C to stop.
```

Sans la correction, ce conteneur serait mort à la première seconde. C'est le
scénario exact d'un `docker compose up` : le consommateur démarre avant que
RabbitMQ accepte les connexions, et `depends_on` ne protège pas de cela.

### 1 bis. Chaîne complète en conteneurs

```
POST /api/payments (order-docker-2)  -> 201
outbox                               -> PUBLISHED, attempts=1
consommateur                         -> Created shipment 19bf5a7a... 
                                        Event 4c69496f... -> CREATED, acked
file shipment.requests               -> 0 message
file shipment.requests.dlq           -> 0 message
GET /api/shipments/order/order-docker-2 -> 200, suivi MSOA-A4SZJ35D
```

L'expédition a été créée par le **consommateur**, puis servie par le conteneur
**API REST** : les deux partagent bien le même volume, ce qui valide le point
le plus fragile de l'intégration.

### 1 ter. Persistance (Q12)

Conteneurs détruits par `docker rm -f`, puis recréés sur les mêmes volumes :
mêmes identifiants, même numéro de suivi, `attempts` toujours à 1 — aucune
réémission, aucun doublon.

### 2. `init_db()` ignorait `DATABASE_URL`

`app/database.py` fixait le chemin à `BASE_DIR / "shipping.db"`. Avec
`DATABASE_URL=sqlite:////data/shipping.db`, le schéma aurait été créé dans
l'image alors que le moteur lisait le volume : échec sur `no such table`. Le
chemin est maintenant déduit de la même URL que le moteur, et le répertoire
parent créé s'il manque.

### 3. Conséquence vérifiée sur l'hôte

Avec `DATABASE_URL` pointant vers un répertoire **inexistant**, pour imiter un
volume vide :

```
répertoire créé automatiquement
tables présentes   : ['shipments', 'processed_events']
POST /api/shipments: 201, suivi MSOA-MS5LX0UF
lignes écrites     : [('order-demo-001', 'Casablanca', 'DELIVERED', 'MSOA-DEMO001'),
                      ('lab6-ship-test',  'Rabat',      'PREPARING', 'MSOA-MS5LX0UF')]
base du dépôt      : intacte (non modifiée)
```

### 4. Tests

`pytest` : **38 tests passés, 0 ignoré**. Les 4 tests d'intégration qui
exigeaient un vrai courtier, ignorés depuis le LAB 4, ont enfin été exécutés
contre le RabbitMQ conteneurisé et passent tous :

```
test_message_waits_in_queue_while_consumer_is_down  PASSED
test_consumer_creates_shipment_from_real_broker     PASSED
test_redelivered_message_creates_no_duplicate       PASSED
test_unacked_message_is_redelivered                 PASSED
```

Le total passe de 33 à 38 : +1 test de non-régression du démarrage, +4 tests
d'intégration qui ne sont plus ignorés.

---

## Publication (Q10a)

```bash
docker tag msoa-shipping:1.0 hasnaeelmir/msoa-shipping:1.0
docker login
docker push hasnaeelmir/msoa-shipping:1.0
docker pull hasnaeelmir/msoa-shipping:1.0   # côté coéquipier
```

**État : publiée le 2026-12-09.**

```
hasnaeelmir/msoa-shipping:1.0
digest   sha256:1ab80fdfe9b9749eb81efab25ef9c357c9f7b6d3d9c1e02e95da370974e464da
is_private : False      <- dépôt public, accessible aux coéquipiers
docker pull hasnaeelmir/msoa-shipping:1.0  -> Image is up to date
```

Le *digest* distant est exactement celui produit par la construction locale :
l'image publiée est celle qui a été testée, à l'octet près.

---

## Intégration à la composition de l'équipe

Noms de services imposés : **`shipping`** pour l'API. Le consommateur est un
conteneur supplémentaire issu de la même image.

```yaml
  shipping:
    image: hasnaeelmir/msoa-shipping:1.0
    environment:
      ORDERS_URL: http://orders:8084
      INTERNAL_API_KEY: ${INTERNAL_API_KEY:-msoa-internal-dev-key}
    volumes:
      - shipping-data:/data
    ports:
      - "8086:8086"

  shipping-consumer:
    image: hasnaeelmir/msoa-shipping:1.0
    command: ["python", "consumer_main.py"]
    environment:
      RABBITMQ_URL: amqp://guest:guest@rabbitmq:5672/%2F
      ORDERS_URL: http://orders:8084
      INTERNAL_API_KEY: ${INTERNAL_API_KEY:-msoa-internal-dev-key}
    volumes:
      - shipping-data:/data          # LE MÊME volume que l'API
    depends_on:
      rabbitmq:
        condition: service_started
    healthcheck:
      disable: true                  # ce conteneur ne sert pas de HTTP
```

Trois points à ne pas manquer :

1. **Le même volume** pour les deux conteneurs. Le consommateur écrit
   l'expédition, l'API la sert : sur deux volumes distincts, une expédition
   créée par message serait invisible depuis `/api/shipments`.
2. **`healthcheck: disable: true`** sur le consommateur. Le test de santé est
   inscrit dans l'image pour l'API ; appliqué au consommateur, qui n'écoute sur
   aucun port, il marquerait le conteneur comme *unhealthy* en permanence.
3. **`INTERNAL_API_KEY` identique à celle d'Orders**, sinon la résolution
   d'adresse de repli reçoit `401` et les messages partent en file de rebut.

`depends_on` ne garantit que l'ordre de démarrage, pas que RabbitMQ soit prêt
à accepter des connexions. C'est précisément pourquoi la correction n° 1
ci-dessus est nécessaire : le consommateur attend le courtier au lieu de
mourir.
