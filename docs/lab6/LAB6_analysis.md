# LAB 6 : analyse

Ce document regroupe les réponses de l'équipe. Les réponses détaillées de la partie II sont dans le fichier de chaque membre. Vue d'ensemble du rendu : [README_LAB6.md](README_LAB6.md).

Équipe : SALHI Siham, ESSADIKI Ibtissam, ABRABRI Zineb, EL MIR Hassnae

# Partie I : analyse

## Q1. Une machine virtuelle par microservice résout-elle les difficultés de déploiement ?

En partie. Une VM contient le système d'exploitation, le runtime et les dépendances : on obtient un environnement reproductible, isolé, qui ne dépend plus de l'installation manuelle sur le serveur. Mais cette solution reste lourde, et les difficultés de ressources apparaissent dès que le nombre de services croît.

## Q2. Limites de l'approche

| Critère | Machine virtuelle |
|---|---|
| Ressources | Chaque VM embarque un système d'exploitation complet : plusieurs Go de disque et de mémoire par service, même pour un petit service Python. Avec 9 services et leurs instances, le matériel limité est vite saturé |
| Démarrage | Démarrer un système d'exploitation prend des dizaines de secondes à plusieurs minutes |
| Scalabilité | Ajouter une instance revient à lancer une VM entière, lentement et en consommant beaucoup. Le matériel limité plafonne le nombre d'instances |
| Maintenance | Chaque VM a un système à mettre à jour et à sécuriser |

## Q3. Approche alternative : les conteneurs

Un conteneur isole un processus (espace de noms, groupes de contrôle) mais **partage le noyau de la machine hôte**. Il embarque seulement l'application et ses dépendances, pas un système d'exploitation complet.

| Critère | VM | Conteneur |
|---|---|---|
| Isolation | Forte (matérielle) | Suffisante pour des services applicatifs, par processus |
| Portabilité | Image volumineuse | Image légère et identique partout où Docker tourne |
| Taille | Go | Dizaines à centaines de Mo (ici, images `python:3.11-slim` et `python:3.13-slim`) |
| Démarrage | Minutes | Secondes |
| Densité | Faible | Élevée : beaucoup d'instances sur le même matériel |

Choix : **Docker**, avec **Docker Compose** pour déployer l'ensemble. Il préserve l'isolation et la portabilité demandées, tout en réduisant fortement les ressources consommées. Limite à reconnaître : l'isolation est moins forte que celle d'une VM, car le noyau est partagé.

# Partie II : conteneurisation des microservices (Q4 à Q9)

Chaque membre a conteneurisé ses propres services et répond aux questions Q4 à Q9 dans son fichier.

| Service | Membre | Image de base | Port | Commande de lancement | Réponses détaillées |
|---|---|---|---|---|---|
| Catalog | Siham SALHI | `python:3.11-slim` | 8082 | `uvicorn main:app --host 0.0.0.0 --port 8082` | [catalog-inventory.md](catalog-inventory.md) |
| Inventory (REST) | Siham SALHI | `python:3.11-slim` | 8083 | `uvicorn main:app --host 0.0.0.0 --port 8083` | [catalog-inventory.md](catalog-inventory.md) |
| Inventory (gRPC) | Siham SALHI | `python:3.11-slim` | 50051 | `python grpc_server.py` (même image) | [catalog-inventory.md](catalog-inventory.md) |
| Orders | Zineb ABRABRI | `python:3.13-slim` | 8084 | `uvicorn app.main:app --host 0.0.0.0 --port 8084` | [orders.md](orders.md) |
| API Gateway | Zineb ABRABRI | `python:3.13-slim` | 8080 | `uvicorn main:app --host 0.0.0.0 --port 8080` | [gateway.md](gateway.md) |
| Auth | Ibtissam ESSADIKI | à compléter | 8081 | à compléter | à compléter |
| Analytics | Ibtissam ESSADIKI | à compléter | 8087 | à compléter | à compléter |
| Payments | Hassnae EL MIR | à compléter | 8085 | à compléter | à compléter |
| Shipping | Hassnae EL MIR | à compléter | 8086 | à compléter | à compléter |

Choix communs à tous les services :

- **Q4.** Une image `python:<version>-slim`, dans la version de Python utilisée en développement. Elle pèse environ 120 Mo, contre environ 1 Go pour l'image complète. La variante `alpine` est écartée : elle complique l'installation de `grpcio`.
- **Q5.** Seuls les fichiers nécessaires à l'exécution sont copiés. Le `.dockerignore` exclut `.env`, `__pycache__`, `venv/` et `.git`.
- **Q6.** `requirements.txt` est copié et installé avant le code. La couche d'installation reste ainsi en cache tant que les dépendances ne changent pas.
- **Q7.** Chaque service écoute sur `0.0.0.0`. `EXPOSE` documente le port, il ne le publie pas : il faut `-p` ou `ports:`.
- **Q8.** Python n'a pas de phase de compilation. Un build multi-étapes n'apporterait presque rien, donc chaque Dockerfile garde une seule étape.
- **Q9.** Chaque image est construite et testée seule dans un conteneur. Les preuves sont dans `docs/tests/lab6/`.

Règle fondamentale : aucun endpoint n'a changé. La gateway garde son registre de services et son routage dynamique. Dans son image, le registre est en plus pré-rempli au démarrage à partir de `gateway/registry.docker.json`.

# Partie III : déploiement avec Docker Compose (Q10 à Q13)

## Q10. Publication des images et architecture de déploiement

**a. Publication.** Chaque membre nomme son image `<identifiant Docker Hub>/msoa-<service>:1.0`, s'authentifie avec `docker login` et la publie avec `docker push`. Les dépôts sont publics. Une autre membre vérifie la récupération avec `docker pull` : voir `siham-docker-pull.png` et `siham-pull-zineb-orders et -gateway.png` dans `docs/tests/lab6/`.

| Service | Image publiée |
|---|---|
| Catalog | `sihamsalhi/msoa-catalog:1.0` |
| Inventory (REST et gRPC) | `sihamsalhi/msoa-inventory:1.0` |
| Orders | `zinebabrabri/msoa-orders:1.0` |
| API Gateway | `zinebabrabri/msoa-gateway:1.0` |
| Auth | à compléter (Ibtissam) |
| Analytics | à compléter (Ibtissam) |
| Payments | à compléter (Hassnae) |
| Shipping | à compléter (Hassnae) |

**b. Services et composants.** Le fichier `docker-compose.yml`, à la racine, ne contient que des `image:`, jamais de `build:`. Aucun code source n'est échangé.
  
  
| Composant | Rôle |
|---|---|
| `gateway` | Point d'entrée unique, routage et registre de services |
| `auth`, `catalog`, `inventory`, `orders`, `payments`, `shipping` | Les six microservices |
| `inventory-grpc` | Serveur gRPC d'Inventory, lancé à partir de la même image qu'`inventory` |
| `analytics` | Tableau de bord des événements |
| `kafka` | Diffusion des événements (`apache/kafka:3.8.0`) |
| `rabbitmq` | File de messages entre Payments et Shipping (`rabbitmq:3-management`) |
| `registry-init` | Envoie les `POST /registry/register` à la gateway, puis s'arrête |

## Q11. Réseau et publication des ports

**a. Les conteneurs peuvent-ils communiquer avec `localhost` ?** Non. Dans un conteneur, `localhost` désigne le conteneur lui-même. Docker Compose place tous les services sur un même réseau et fournit un DNS interne : chaque conteneur est joignable par le nom de son service.

Les configurations ont été adaptées par variables d'environnement, sans modifier le code :

| Appel | En local | Dans Compose |
|---|---|---|
| Orders vers Auth | `http://localhost:8081` | `http://auth:8081` |
| Orders vers Catalog | `http://localhost:8082` | `http://catalog:8082` |
| Orders vers Inventory (REST) | `http://localhost:8083` | `http://inventory:8083` |
| Orders vers Inventory (gRPC) | `localhost:50051` | `inventory-grpc:50051` |
| Orders vers Shipping | `http://localhost:8086` | `http://shipping:8086` |
| Services vers Kafka | `localhost:9092` | `kafka:29092` |
| Payments et Shipping vers RabbitMQ | `localhost` | `rabbitmq` |
| Registre de la gateway | adresses `localhost` | `http://<service>:<port>` |

Kafka annonce deux adresses : `kafka:29092` pour les conteneurs et `localhost:9092` pour un client lancé sur la machine hôte.

**b. Services accessibles de l'extérieur.**

| Service | Port publié | Justification |
|---|---|---|
| `gateway` | `8080:8080` | Seul point d'entrée applicatif : le frontend ne parle qu'à elle |
| `rabbitmq` | `15672:15672` | Interface d'administration, pour la démonstration |
| `analytics` | `8087:8087` | Tableau de bord non routé par la gateway, pour la démonstration |
| Les six microservices, `inventory-grpc`, `kafka` | aucun | Appelés seulement par d'autres conteneurs, sur le réseau interne |

Ne pas publier les microservices empêche de contourner la gateway et réduit la surface exposée.

## Q12. Persistance

**a. Données à conserver.** Les bases SQLite de chaque microservice (comptes, produits, stock, commandes, paiements, livraisons), les événements de Kafka et les messages de RabbitMQ. Le registre de la gateway n'en fait pas partie : il est en mémoire et se reconstruit à chaque démarrage.

**b. Volumes.** Un volume nommé par service, monté sur `/data` : `auth-data`, `catalog-data`, `inventory-data`, `orders-data`, `payments-data`, `shipping-data`, `analytics-data`, plus `kafka-data` et `rabbitmq-data`. `inventory` et `inventory-grpc` partagent `inventory-data`, pour lire le même stock.

`docker compose down` supprime les conteneurs et garde les volumes. `docker compose down -v` efface aussi les données.

## Q13. Déploiement et validation

**a. Valider la configuration.**

```bash
docker compose config
```

**b. Récupérer les images manquantes et lancer toute l'architecture.**

```bash
docker compose up -d
```

**c. Vérification sur la machine d'une membre.**

| Vérification | Commande | Résultat attendu |
|---|---|---|
| État des conteneurs | `docker compose ps` | Tous les services démarrés, `registry-init` terminé avec le code 0 |
| Gateway | `curl http://localhost:8080/health` | 200 |
| Registre | `curl http://localhost:8080/registry/services` | Les 6 services |
| Routage | `curl http://localhost:8080/products` | 200, liste des produits |
| Parcours complet | Connexion, puis commande par `POST http://localhost:8080/api/orders` | Commande créée, stock réservé, paiement puis livraison |
| Persistance | `docker compose down`, puis `docker compose up -d` | Les données sont toujours présentes |

État : à compléter après le déploiement complet, avec les captures. Ce déploiement nécessite les images d'Auth, Analytics, Payments et Shipping, dont les noms sont encore provisoires dans `docker-compose.yml`.
