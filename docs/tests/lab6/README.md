# Preuves de tests : LAB 6 (conteneurisation)

Partie de **Hasnae EL MIR** : Payments (8085) et Shipping (8086).
Campagne exécutée le **2026-12-09**, Docker 29.10.1, Compose v5.8.1.

Convention de nommage des captures : préfixe `Hasnae_`.

---

## Résumé

| Vérification | Résultat |
|---|---|
| Construction de l'image Payments | ✅ 275 Mo |
| Construction de l'image Shipping | ✅ 275 Mo, couche `pip` réutilisée du cache |
| Conteneur Payments : santé et REST | ✅ `healthy`, 6 points d'entrée |
| Conteneur Shipping : santé et REST | ✅ `healthy`, 5 points d'entrée |
| Consommateur sans courtier | ✅ réessaie au lieu de planter |
| Reconnexion automatique au courtier | ✅ |
| Chaîne Payments → RabbitMQ → Shipping | ✅ expédition créée |
| Volume partagé API / consommateur | ✅ |
| Persistance après destruction des conteneurs | ✅ |
| Tests d'intégration sur courtier réel | ✅ 4/4, plus aucun ignoré |
| Publication Docker Hub | ✅ deux dépôts publics |

---

## 1. Construction des images

```
docker build -t msoa-payments:1.0 .     -> DONE
docker build -t msoa-shipping:1.0 .     -> DONE

msoa-payments:1.0   275MB
msoa-shipping:1.0   275MB
```

La seconde construction a réutilisé la couche `pip install` de la première :
les deux `requirements.txt` sont identiques, donc la clé de cache l'est aussi.
C'est exactement l'effet recherché en copiant `requirements.txt` avant le code.

---

## 2. Conteneur Payments, isolément

```
docker ps   -> Up (healthy)  0.0.0.0:8085->8085/tcp
docker logs -> INFO: Started server process [1]     <- uvicorn est PID 1

GET  /health                 200  {"service":"payments","status":"UP"}
GET  /api/payments           200  [payment-demo-001]   <- seed.sql appliqué
POST /api/payments           201  order-docker-1
GET  /api/payments/order/..  200
GET  /api/payments/outbox    200  PaymentSucceeded / PENDING
POST (même orderId)          409  <- conflit préservé
```

Le conteneur passe `healthy` seul : le `HEALTHCHECK` de l'image fonctionne.

## 3. Conteneur Shipping, isolément

```
docker ps -> Up (healthy)  0.0.0.0:8086->8086/tcp

GET   /health                         200
POST  /api/shipments                  201  suivi MSOA-SNKBPWQU
PATCH PREPARING -> SHIPPED            200
PATCH SHIPPED   -> PREPARING          422  <- transition interdite préservée
GET   /api/shipments                  200  [shipment-demo-001]
```

---

## 4. Le défaut principal : démarrage du consommateur

Le consommateur a été démarré **avant** RabbitMQ, donc avec un nom d'hôte
`rabbitmq` impossible à résoudre.

```
socket.gaierror: [Errno -5] No address associated with hostname
WARNING [shipping-consumer] Broker unavailable (...). Reconnecting in 4s
```

Le conteneur est resté vivant **17 minutes**, doublant le délai jusqu'au
plafond de 30 s, puis s'est connecté de lui-même dès le courtier prêt :

```
Connection workflow succeeded: <SelectConnection OPEN ... host=rabbitmq port=5672>
Consumer connected, queue shipment.requests (DLQ shipment.requests.dlq)
Waiting for messages. Press CTRL+C to stop.
```

Avant correction, `socket.gaierror` n'était pas intercepté (ce n'est pas une
`AMQPError`) et le conteneur mourait immédiatement. C'est le scénario exact
d'un `docker compose up`, et `depends_on` n'en protège pas : il ordonne le
démarrage, il n'attend pas que le courtier accepte les connexions.

---

## 5. Chaîne complète en conteneurs

Réseau `msoa-net` : `rabbitmq`, `payments-chain`, `shipping-consumer`,
`shipping`.

```
POST /api/payments (order-docker-2, 320.50)  -> 201
outbox après 2 s    PUBLISHED, attempts=1, publishedAt renseigné
consommateur        Created shipment 19bf5a7a... for order order-docker-2
                    Event 4c69496f... -> CREATED, acked
rabbitmqctl list_queues
   shipment.requests        0 ready  0 unacked
   shipment.requests.dlq    0 ready  0 unacked
GET /api/shipments/order/order-docker-2  -> 200, suivi MSOA-A4SZJ35D
```

Deux points importants :

- L'`eventId` écrit dans l'*outbox* et celui acquitté par le consommateur sont
  **le même** : le message a réellement traversé le courtier.
- L'expédition est créée par le conteneur **consommateur** et servie par le
  conteneur **API REST** : le volume partagé fonctionne.

*Note d'honnêteté :* le service Orders a été remplacé par un bouchon pour
cette campagne. Le vrai Orders refuse de créer une commande sur cette machine
car il appelle Inventory en gRPC et le code protobuf généré est plus récent
que l'exécution installée (gencode 7.35.1 contre runtime 5.29.6). C'est un
problème d'environnement dans le service d'un autre membre, hors du périmètre
de cette partie. Le bouchon exige le même en-tête `X-Service-Key` que le vrai
Orders, donc le chemin d'authentification reste exercé.

---

## 6. Persistance (Q12)

```
docker rm -f payments-chain shipping-test     <- conteneurs détruits
docker run ... -v payments-chain-data:/data   <- recréés, mêmes volumes
docker run ... -v shipping-data:/data

GET /api/payments/order/order-docker-2   -> 200, même id, même createdAt
GET /api/shipments/order/order-docker-2  -> 200, même suivi MSOA-A4SZJ35D
outbox                                   -> PUBLISHED, attempts=1
```

`attempts` reste à 1 : le publicateur redémarré n'a pas réémis l'événement.
Pas de message en double après un redémarrage.

---

## 7. Tests automatisés

| Service | Avant le LAB 6 | Après |
|---|---|---|
| Payments | 25 passés | **25 passés** |
| Shipping | 33 passés, 4 ignorés | **38 passés, 0 ignoré** |

Les 4 tests d'intégration ignorés depuis le LAB 4, faute de courtier, ont été
exécutés contre le RabbitMQ conteneurisé :

```
test_message_waits_in_queue_while_consumer_is_down  PASSED
test_consumer_creates_shipment_from_real_broker     PASSED
test_redelivered_message_creates_no_duplicate       PASSED
test_unacked_message_is_redelivered                 PASSED
```

Le total Shipping passe de 33 à 38 : +1 test de non-régression du démarrage,
+4 tests d'intégration qui ne sont plus ignorés.

---

## 8. Publication Docker Hub

```
hasnaeelmir/msoa-payments:1.0   sha256:b78936dfa619d689...  is_private: False
hasnaeelmir/msoa-shipping:1.0   sha256:1ab80fdfe9b9749e...  is_private: False

docker pull hasnaeelmir/msoa-payments:1.0  -> Image is up to date
docker pull hasnaeelmir/msoa-shipping:1.0  -> Image is up to date
```

Les deux *digests* distants sont ceux produits par la construction locale :
ce qui est publié est exactement ce qui a été testé. La consultation des deux
dépôts **sans authentification** confirme qu'ils sont publics, donc accessibles
aux coéquipiers pour un `docker pull`.

La publication a demandé plusieurs tentatives : la couche de dépendances
dépasse le délai d'attente du registre sur cette connexion, et une couche en
échec repart de zéro. Les couches déjà transférées sont conservées d'une
tentative à l'autre, si bien qu'une boucle de reprise finit par aboutir.

---

## 9. Captures

| Capture | Ce qu'elle montre |
|---|---|
| `Hasnae_consumer_startup.png` | Le consommateur ne trouve pas le courtier (`AMQPConnectionError`), annonce `Reconnecting in 30s`, puis se connecte seul : `Consumer connected, queue shipment.requests (DLQ shipment.requests.dlq)`. Plus bas, deux expéditions créées et acquittées. |
| `Hasnae_end_to_end.png` | `POST /api/payments` sur le conteneur Payments (8095), puis `GET /api/shipments/order/...` sur le conteneur Shipping (8086) : l'expédition existe, suivi `MSOA-NC9VZPAU`. Le message a traversé RabbitMQ. |
| `Hasnae_integration_tests.png` | Les 4 tests d'intégration sur courtier réel, tous `PASSED`. Ils étaient ignorés depuis le LAB 4. |
| `Hasnae_images.png` | Docker Desktop : l'image `hasnaeelmir/msoa-payments:1.0` étiquetée, 275,45 Mo. |

La capture la plus importante est `Hasnae_consumer_startup.png` : elle montre,
dans un vrai conteneur, le défaut corrigé pendant ce LAB. Sans la correction,
le processus se serait arrêté sur la première erreur au lieu d'attendre le
courtier.

Captures encore souhaitables : les deux dépôts publics sur Docker Hub, et la
vue des files dans l'interface RabbitMQ (`localhost:15672`, guest / guest).
