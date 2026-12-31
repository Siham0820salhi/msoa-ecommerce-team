# LAB 7 : Kubernetes et NGINX

Zineb ABRABRI. Service principal : **API Gateway** (port 8080). Second service : **Orders** (port 8084).

Cluster : Kubernetes de Docker Desktop, un nœud `docker-desktop` à l'état `Ready`.

## Fichiers

| Fichier | Contenu |
|---|---|
| `k8s/gateway/deployment.yaml` | ConfigMap `gateway-registry` (registre adapté à Kubernetes) + Deployment `gateway-deployment`, 3 réplicas |
| `k8s/gateway/service.yaml` | Service `gateway-service`, type ClusterIP, port 8080 |
| `k8s/gateway/nginx.conf` | Configuration NGINX : round robin pondéré 5 / 3 / 2 entre les 3 Pods |
| `k8s/gateway/nginx.yaml` | ConfigMap `nginx-config`, Deployment `nginx-deployment` (image officielle `nginx:1.27`), Service `nginx-service` |
| `k8s/orders/deployment.yaml` | Deployment `orders-deployment`, 3 réplicas, variables d'environnement |
| `k8s/orders/service.yaml` | Service `orders-service`, type ClusterIP, port 8084 |

## Choix pour le registre de la gateway

L'image `zinebabrabri/msoa-gateway:1.0` contient `/app/registry.docker.json`, avec les noms des services Compose (`http://catalog:8082`…). En Kubernetes, l'hôte d'un service est le nom de son Service : `http://catalog-service:8082`.

Plutôt que de reconstruire l'image, le nouveau registre est placé dans une **ConfigMap** (`gateway-registry`), montée dans le conteneur sur `/config/registry.json`. La variable `REGISTRY_FILE` désigne ce fichier : au démarrage, `registry.py` le lit au lieu de celui de l'image. La même image sert donc pour Docker Compose et pour Kubernetes, et les 3 réplicas démarrent avec le même registre.

| Nom logique | Adresse dans Kubernetes |
|---|---|
| `auth-service` | `http://auth-service:8081` |
| `catalog-service` | `http://catalog-service:8082` |
| `inventory-service` | `http://inventory-service:8083` |
| `orders-service` | `http://orders-service:8084` |
| `payments-service` | `http://payments-service:8085` |
| `shipping-service` | `http://shipping-service:8086` |

## Variables d'environnement (Q2f)

**Gateway :** une seule variable, `REGISTRY_FILE=/config/registry.json`. Toutes les adresses sont dans le registre.

**Orders :**

| Variable | Valeur |
|---|---|
| `DATABASE_URL` | `sqlite:////data/orders.db` |
| `AUTH_URL` | `http://auth-service:8081` |
| `CATALOG_URL` | `http://catalog-service:8082` |
| `INVENTORY_URL` | `http://inventory-service:8083` |
| `SHIPPING_URL` | `http://shipping-service:8086` |
| `INVENTORY_GRPC_TARGET` | `inventory-service:50051` |
| `KAFKA_BOOTSTRAP_SERVERS` | `kafka-service:29092` |
| `AUTH_MODE` | `remote` |
| `INTERNAL_API_KEY` | `msoa-internal-dev-key` |

> **Mise à jour au LAB 9.** Ce tableau décrit la configuration du LAB 7. Depuis le LAB 9, `k8s/orders/deployment.yaml` utilise l'image `zinebabrabri/msoa-orders:lab9`, `AUTH_MODE=local` avec `JWT_SECRET` lu dans le Secret `msoa-jwt-secrets`, `INTERNAL_API_KEY` lu dans le Secret `msoa-internal-secrets`, et les certificats mTLS du Secret `orders-mtls` (voir `docs/lab9/zineb.md`).

---

## PARTIE I : Analyse

### Q1. Pannes du serveur unique

**Causes possibles des pannes.**
- **Ressources trop faibles.** Le serveur A est le moins puissant (4 cœurs, 8 Go de RAM). Il fait tourner seul les six microservices, la gateway, Analytics, Kafka et RabbitMQ. Kafka est une application Java qui consomme beaucoup de mémoire. En période de forte demande, le processeur est saturé et la mémoire est épuisée : la machine ralentit (swap), puis le système arrête des processus pour libérer de la mémoire.
- **Aucune limite par conteneur.** Docker Compose ne fixe pas de limite de CPU ou de mémoire. Un seul service surchargé, par exemple Orders, qui appelle quatre autres services à chaque commande, peut prendre toutes les ressources aux autres.
- **Une seule instance par service.** La charge ne peut pas être répartie, et il est impossible d'ajouter des instances quand le trafic augmente.
- **Pas de reprise automatique.** Si un conteneur ou la machine se bloque, rien ne le redémarre ailleurs. L'équipe doit intervenir à la main.

**Pourquoi la panne d'une machine rend toute l'application indisponible.**
Le serveur A est un **point de défaillance unique** (*Single Point of Failure*). Les microservices sont indépendants dans leur code, mais ils partagent la même machine, le même système et le même réseau Docker. Quand la machine tombe, tous les services tombent ensemble, y compris la gateway, qui est le seul point d'entrée de l'application. En plus, les services dépendent les uns des autres pendant l'exécution (Orders a besoin d'Auth, Catalog, Inventory et Shipping) : une simple saturation se propage donc en cascade.

---

## PARTIE II : Déploiement avec Kubernetes

### Q2g. Ressources (requests et limits) : justification

| Service | requests | limits |
|---|---|---|
| Gateway | CPU `100m`, mémoire `64Mi` | CPU `500m`, mémoire `256Mi` |
| Orders | CPU `100m`, mémoire `128Mi` | CPU `500m`, mémoire `256Mi` |

**Point de départ.** Les valeurs sont fixées à partir de la consommation des conteneurs du LAB 6, relevée avec `docker stats`. La gateway (Python 3.13, FastAPI, uvicorn, httpx) n'a ni base ni messagerie : au repos, elle utilise peu de mémoire et presque pas de CPU. Orders utilise un peu plus, car il charge aussi SQLAlchemy, gRPC et le client Kafka, et il garde une base SQLite.

**Requests.** C'est la quantité **garantie** au Pod. Le scheduler la réserve pour choisir le nœud où placer le Pod. On la fixe proche de la consommation normale :
- `64Mi` pour la gateway et `128Mi` pour Orders couvrent la mémoire au repos avec une petite marge ;
- `100m` de CPU (un dixième de cœur) suffit, car la gateway ne fait que transmettre les requêtes : elle attend surtout les réponses des autres services (travail réseau, pas calcul) ;
- des requests basses permettent de placer les 3 réplicas sur le seul nœud de Docker Desktop.

**Limits.** C'est le **maximum** autorisé. Elles protègent les autres Pods, ce qui manquait sur le serveur A :
- au-delà de `256Mi`, le conteneur est arrêté et recréé (OOMKilled) au lieu de bloquer tout le nœud ;
- au-delà de `500m` de CPU, le conteneur est seulement ralenti (*throttling*), pas arrêté ;
- la marge entre requests et limits (×4 pour la gateway, ×2 pour Orders) absorbe les pics de trafic.

### Q3e. Type de Service

Le type est **`ClusterIP`**, le type par défaut : le Service reçoit une adresse IP virtuelle joignable seulement depuis l'intérieur du cluster.

| Type | Accessible depuis | Adapté ici ? |
|---|---|---|
| **ClusterIP** | L'intérieur du cluster seulement | **Oui** |
| NodePort | L'extérieur, par un port de chaque nœud (30000 à 32767) | Non : expose le service sans contrôle |
| LoadBalancer | L'extérieur, par un équilibreur du fournisseur cloud | Non : inutile en interne, et payant dans le cloud |

**Justification :**
- les Pods de la gateway et d'Orders ne doivent être joints que par d'autres composants du cluster : NGINX pour la gateway ; la gateway, Payments et Shipping pour Orders ;
- on expose le moins possible (principe du moindre privilège) : un seul point d'entrée contrôlé, NGINX, au lieu de chaque microservice ;
- pour tester depuis la machine, `kubectl port-forward` suffit, sans changer le type du Service.

### Q4. Commandes de déploiement et de validation

```powershell
kubectl get nodes                                    # docker-desktop   Ready
kubectl apply -f k8s/gateway/deployment.yaml         # a)
kubectl apply -f k8s/gateway/service.yaml
kubectl get deployments,pods,services                # b)
kubectl get deployment gateway-deployment            # c) READY 3/3
kubectl port-forward service/gateway-service 8080:8080   # d)
curl.exe http://localhost:8080/health
curl.exe http://localhost:8080/registry/services
```

Les mêmes commandes s'appliquent à Orders avec `k8s/orders/`, `orders-deployment`, `orders-service` et le port 8084. `kubectl port-forward service/...` se connecte à **un seul** Pod, choisi au lancement : il sert à tester, pas à répartir la charge.

---

## PARTIE III : Tolérance aux pannes et équilibrage de charge

### Q5a. Stratégie d'équilibrage de charge

Stratégie choisie : **Weighted Round Robin (round robin pondéré)**.

| Stratégie | Fonctionnement | Adaptée aux 5 serveurs ? |
|---|---|---|
| Round Robin | Chaque serveur reçoit une requête à tour de rôle | Non : le serveur A (4 cœurs) recevrait autant que le serveur E (24 cœurs) et saturerait le premier |
| Least Connections | La requête va au serveur qui a le moins de connexions en cours | En partie : suit la charge du moment, mais ignore la capacité de chaque serveur |
| IP Hash | Un même client va toujours sur le même serveur | Non : sert à garder une session, pas à tenir compte de la puissance |
| **Weighted Round Robin** | Chaque serveur reçoit une part du trafic égale à son poids | **Oui** |

**Justification.** Les cinq serveurs ont des capacités très différentes, de 4 à 24 cœurs et de 8 à 48 Go de RAM. Avec des poids, on envoie plus de requêtes aux machines puissantes et moins aux machines faibles. La répartition est simple, prévisible et facile à vérifier.

### Q5b. Fichier `nginx.conf` et choix des poids

```nginx
upstream gateway_backend {
    server <IP_POD_1>:8080 weight=5 max_fails=2 fail_timeout=10s;
    server <IP_POD_2>:8080 weight=3 max_fails=2 fail_timeout=10s;
    server <IP_POD_3>:8080 weight=2 max_fails=2 fail_timeout=10s;
}
```

Les IP réelles des 3 Pods sont dans `k8s/gateway/nginx.conf` et dans la ConfigMap de `nginx.yaml`.

**Choix des poids.** On suppose que les 3 réplicas sont placées sur les trois serveurs les plus puissants :

| Réplique | Serveur | CPU | RAM | Poids | Part du trafic |
|---|---|---|---|---|---|
| 1 | E | 24 cœurs | 48 Go | 5 | 50 % |
| 2 | D | 16 cœurs | 32 Go | 3 | 30 % |
| 3 | C | 12 cœurs | 24 Go | 2 | 20 % |

Le rapport des cœurs est 24 : 16 : 12, soit 2 : 1,33 : 1. Ramené à un total de 10, cela donne environ **5 : 3 : 2**. Le serveur A, le plus faible et celui qui tombait en panne, ne reçoit pas de réplique.

Autres réglages :
- **`max_fails=2 fail_timeout=10s`** : après 2 échecs, NGINX écarte une réplique pendant 10 secondes ;
- **`proxy_next_upstream`** : si une réplique ne répond pas, la requête est renvoyée vers une autre ;
- **`X-Upstream`** : cet en-tête affiche l'IP du Pod qui a répondu, pour vérifier les poids.

### Q6. Intégration de NGINX

```powershell
kubectl get pods -l app=gateway -o wide              # IP des 3 Pods -> nginx.conf et nginx.yaml
kubectl apply -f k8s/gateway/nginx.yaml              # ConfigMap, Deployment et Service NGINX
kubectl port-forward service/nginx-service 8088:80
1..100 | % { (Invoke-WebRequest http://localhost:8088/health).Headers['X-Upstream'] } | Group-Object
```

Résultat obtenu sur 100 requêtes (`docs/tests/lab7/zineb-nginx-repartition.png`) :

| Pod | IP | Poids | Réponses |
|---|---|---|---|
| `gateway-...-92rqc` | `10.1.0.6` | 5 | **50** |
| `gateway-...-nbxgm` | `10.1.0.8` | 3 | **30** |
| `gateway-...-xh5lz` | `10.1.0.7` | 2 | **20** |

La répartition correspond exactement aux poids 5 / 3 / 2.

### Q7. Tolérance aux pannes et reprise automatique

```powershell
kubectl describe deployment gateway-deployment      # a) Replicas: 3 desired | 3 available
kubectl get pods -l app=gateway -o wide             # nom et IP des 3 Pods
kubectl delete pod <nom-d-un-pod-gateway>           # b) panne simulée
kubectl get pods -l app=gateway -o wide             # c) et d)
```

**a) État désiré et état actuel.** L'état désiré est celui écrit dans `deployment.yaml` : `replicas: 3`, image `zinebabrabri/msoa-gateway:1.0`. L'état actuel est ce qui tourne réellement, affiché par `kubectl describe` sur la ligne `Replicas: 3 desired | 3 updated | 3 total | 3 available`.

**c) Comportement observé et réconciliation.** Juste après la suppression, il ne reste que 2 Pods prêts alors que l'état désiré en demande 3. Le Deployment a créé un **ReplicaSet**, un contrôleur qui tourne en **boucle de réconciliation** :
1. il observe l'état actuel (2 Pods) ;
2. il le compare à l'état désiré (3 Pods) ;
3. il crée un nouveau Pod à partir du modèle (`template`) du Deployment pour supprimer l'écart.

Le scheduler place ce Pod sur le nœud, le kubelet lance le conteneur, et le Pod passe par `Pending`, `ContainerCreating` puis `Running`. Quand la `readinessProbe` sur `/health` réussit, le Service `gateway-service` l'ajoute à ses destinations et le Deployment affiche de nouveau `READY 3/3`, sans intervention humaine.

**d) Comparaison avec le Pod supprimé.**

| | Pod supprimé | Pod de remplacement |
|---|---|---|
| Nom | `gateway-deployment-66b5b4b85f-92rqc` | `gateway-deployment-66b5b4b85f-5j6zr` |
| IP | `10.1.0.6` | `10.1.0.13` |

Le nouveau Pod est apparu en moins de 5 secondes et était prêt (`1/1`) en 10 secondes. Le préfixe du nom (nom du Deployment et hash du ReplicaSet) reste le même, mais le suffixe aléatoire change, et l'adresse IP est différente (voir `docs/tests/lab7/zineb-pod-delete.png`). Ce n'est pas le même Pod qui redémarre : c'est un **nouveau Pod**, identique au modèle. Les Pods sont **éphémères et remplaçables** : il ne faut jamais dépendre du nom ou de l'IP d'un Pod.

**e) Nouveau test de NGINX.** Résultat sur 100 requêtes après la panne (`docs/tests/lab7/zineb-nginx-apres-panne.png`) :

| Destination | Réponses |
|---|---|
| `10.1.0.8` (poids 3) | 58 |
| `10.1.0.7` (poids 2) | 40 |
| `10.1.0.6` (Pod supprimé), puis renvoi vers `10.1.0.8` | 2 |
| `10.1.0.13` (nouveau Pod) | **0** |

NGINX ne répartit plus correctement entre les trois réplicas :
- `nginx.conf` contient toujours l'IP du Pod supprimé et ne connaît pas l'IP du nouveau Pod ;
- les requêtes vers l'ancienne IP échouent ; grâce à `max_fails` et `proxy_next_upstream`, NGINX écarte cette adresse et renvoie le trafic vers les deux autres ;
- le nouveau Pod tourne mais ne reçoit **aucune** requête de NGINX, et la répartition 5 / 3 / 2 n'est plus respectée.

**Cause.** Les IP des Pods sont **écrites en dur** dans la configuration, alors qu'elles changent à chaque recréation. Le Service Kubernetes suit automatiquement les Pods prêts, mais NGINX ne passe pas par lui.

**Solutions proposées :**

| Solution | Principe | Limite |
|---|---|---|
| Viser le Service | `server gateway-service:8080;` : le Service suit toujours les Pods vivants | Une seule cible : on perd les poids par réplique |
| Service *headless* + DNS dynamique | Un Service avec `clusterIP: None` renvoie par DNS l'IP de chaque Pod prêt, que NGINX résout régulièrement (`resolver` + `resolve`) | Toutes les réplicas ont le même poids |
| Ingress Controller NGINX | Un contrôleur surveille les Pods et réécrit la configuration de NGINX à chaque changement | Un composant de plus, mais c'est la solution standard en production |
| Pondérer par nœud | Placer plus de réplicas sur les serveurs puissants (`nodeAffinity`, `topologySpreadConstraints`) puis répartir de façon égale | Demande un vrai cluster à plusieurs nœuds |

La correction la plus simple est de viser le Service. Pour garder des poids avec des Pods qui changent, il faut un Ingress Controller.

---

## PARTIE IV : Déploiement d'une nouvelle version

Notation : N = nombre de réplicas d'un microservice (ici N = 3), pour 6 microservices.

### Q8. Consommation de ressources pendant la transition

| Stratégie | Principe | Pods pendant la transition | Ressources |
|---|---|---|---|
| **Rolling Update** | Remplace les Pods v1 par des Pods v2 un par un | Au plus N + `maxSurge`, par exemple 3 + 1 = 4 | **Faible surcoût**, de courte durée |
| **Blue/Green** | Lance un environnement v2 complet à côté de v1, puis bascule tout le trafic | 2N, soit 36 Pods au lieu de 18 pour les 6 services | **Double** du CPU et de la mémoire pendant toute la transition |
| **Canary** | Lance quelques Pods v2 qui reçoivent une petite part du trafic, puis augmente | N + k, par exemple 3 + 1 = 4 | **Faible à moyen** |

En résumé : Rolling ≤ Canary < Blue/Green.

### Q9. Répartition des requêtes entre v1 et v2

**Rolling Update.** Le Service choisit tous les Pods qui portent le label `app: gateway`, en v1 comme en v2 : le trafic suit le **nombre de Pods de chaque version**.

| Étape | Pods v1 | Pods v2 | Part de v2 |
|---|---|---|---|
| Début | 3 | 0 | 0 % |
| 1 | 2 | 1 | environ 33 % |
| 2 | 1 | 2 | environ 67 % |
| Fin | 0 | 3 | 100 % |

Les deux versions répondent en même temps : elles doivent rester compatibles.

**Blue/Green.** Pendant les tests de v2 (green), **100 % des requêtes vont vers v1** (blue). On change ensuite le selector du Service (`version: blue` → `version: green`), et **100 % des requêtes passent d'un coup sur v2**.

**Canary.** La répartition est **choisie et progressive** : 95 / 5, puis 75 / 25, 50 / 50 et 0 / 100. On avance seulement si les erreurs et le temps de réponse de v2 restent bons. Avec NGINX, `weight=19` pour v1 et `weight=1` pour v2 donnent 5 %.

### Q10. Défaut dans la version 2.0 : impact et retour arrière

| Critère | Rolling Update | Blue/Green | Canary |
|---|---|---|---|
| Utilisateurs touchés | Une part qui augmente à chaque étape ; tous si le défaut est vu tard | **Tous**, dès la bascule, si le défaut a échappé aux tests | **Très peu** : seulement la petite part envoyée vers v2 |
| Moment de détection | Pendant le déploiement, souvent tard | Avant la bascule ou juste après | Tôt, sur du vrai trafic |
| Retour arrière | `kubectl rollout undo` : un remplacement progressif dans l'autre sens | **Immédiat** : selector remis sur blue | **Très rapide** : poids de v2 à 0 |
| Risque | Moyen | Moyen à fort | Faible |

Dans les trois cas, si la v2 modifie la structure de la base, le retour à v1 n'est possible que si les données restent lisibles par les deux versions.

### Q11. Stratégie recommandée

**Recommandation : le déploiement Canary, avec les poids de NGINX.**
1. **Pas d'interruption** : la v1 répond pendant toute la transition.
2. **Infrastructure limitée et inégale** : le Blue/Green doublerait les ressources (36 Pods au lieu de 18), ce qui est difficile avec le petit serveur A. Le Canary n'ajoute que quelques Pods.
3. **Risque contrôlé** : seule une petite part des utilisateurs voit la v2, et le retour arrière se fait en changeant un poids.
4. **Réutilisation de l'existant** : NGINX fait déjà du round robin pondéré (Q5).
5. **Six microservices indépendants** : chaque service passe en v2 séparément, en commençant par les moins sensibles.

```mermaid
flowchart LR
    C[Clients] --> N[NGINX<br/>round robin pondéré]
    N -- "95 % puis 50 % puis 0 %" --> V1[gateway-v1<br/>3 Pods · image 1.0]
    N -- "5 % puis 50 % puis 100 %" --> V2[gateway-v2<br/>1 puis 3 Pods · image 2.0]
    V1 --> S[Auth · Catalog · Inventory<br/>Orders · Payments · Shipping]
    V2 --> S
    M[Surveillance<br/>erreurs 5xx · temps de réponse] -.-> N
```

| Étape | Pods v1 | Pods v2 | Poids NGINX (v1 / v2) | Trafic vers v2 |
|---|---|---|---|---|
| 0. Départ | 3 | 0 | 1 / 0 | 0 % |
| 1. Canary | 3 | 1 | 19 / 1 | 5 % |
| 2. Moitié | 3 | 3 | 1 / 1 | 50 % |
| 3. Bascule | 3 | 3 | 0 / 1 | 100 % |
| 4. Nettoyage | 0 | 3 | - / 1 | 100 % |

---

## Limites

- **Noms NGINX communs avec Catalog.** `k8s/gateway/nginx.yaml` et `k8s/catalog/nginx.yaml` utilisent tous les deux une ConfigMap `nginx-config` et un Service `nginx-service`. Le LAB 7 étant individuel, chacune a déployé dans son propre cluster Docker Desktop. Pour les déployer ensemble dans un même cluster, il faut les appliquer dans deux namespaces différents (`kubectl apply -n gateway ...` et `-n catalog ...`), sinon le second remplace le premier.

- **Orders : chaque réplica a sa propre base SQLite.** Avec 3 Pods, il y a 3 bases `orders.db` séparées (un `emptyDir` par Pod). Une commande créée sur un Pod n'est pas visible depuis les deux autres, et les données d'un Pod disparaissent quand il est supprimé. En production, il faudrait une base partagée (PostgreSQL) ou un StatefulSet avec un volume persistant.
- **Gateway : registre en mémoire dans chaque réplica.** Un `POST /registry/register` envoyé à travers le Service n'arrive qu'à **un seul** Pod. Pour changer une adresse, il faut modifier la ConfigMap puis lancer `kubectl rollout restart deployment/gateway-deployment`.
- **Services des autres membres non déployés dans mon cluster.** `/health` et `/registry/services` répondent, mais une route comme `/products` renvoie `503`, puisque Catalog n'est pas dans mon cluster. Orders démarre, mais la création d'une commande échoue sans Auth, Catalog, Inventory et Kafka.

## Captures (`docs/tests/lab7/`)

| Fichier | Contenu |
|---|---|
| `zineb-get-all.png` | `kubectl get deployments,pods,services` |
| `zineb-port-forward.png` | port-forward vers `gateway-service` et réponses de `/health` et `/registry/services` |
| `zineb-nginx-repartition.png` | comptage de 100 requêtes par Pod |
| `zineb-pod-delete.png` | suppression d'un Pod et recréation (nouveau nom, nouvelle IP) |
| `zineb-nginx-apres-panne.png` | nouveau comptage NGINX après la panne |
