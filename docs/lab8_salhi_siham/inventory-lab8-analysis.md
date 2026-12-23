New-Item -ItemType Directory -Force .\docs\analysis | Out-Null

@'
# LAB 8 — Data Management in Microservices
## Analyse et réalisation du microservice Inventory

**Étudiante :** Siham Salhi  
**Service étudié :** Inventory  
**Projet :** MSOA E-commerce Demo  
**Date :** Décembre 2026

---

## 1. Objectif et périmètre

Ce travail porte sur la gestion des données du microservice Inventory dans une architecture de microservices e-commerce.

Le service Inventory est responsable de :
- consulter le stock des produits ;
- vérifier la disponibilité des quantités ;
- réserver le stock ;
- libérer le stock lorsqu'une opération doit être compensée ;
- publier des événements de stock vers Kafka.

Le périmètre individuel concerne Inventory. Les autres services, notamment Orders, Payments, Shipping et Analytics, peuvent être développés par les autres membres du groupe.

## 2. Architecture technique

Les composants utilisés pour Inventory sont :

| Composant | Technologie | Rôle |
|---|---|---|
| API REST | FastAPI | Exposer les opérations de stock |
| API gRPC | Python gRPC | Communication interservices |
| Base de données | PostgreSQL 16 | Stocker les quantités et réservations |
| Persistance | Docker volume | Conserver les données après redémarrage |
| Messaging | Apache Kafka 3.8 | Publier les événements de stock |
| Conteneurisation | Docker Compose | Déployer les composants |

Les deux interfaces REST et gRPC utilisent la même base PostgreSQL et les mêmes opérations métier.

### Ports utilisés

- REST : `8083`
- gRPC : `50051`
- PostgreSQL : `5433` sur la machine hôte, `5432` dans le réseau Docker.
- Kafka : `9092` sur la machine hôte.

## 3. Partie I — Choix des technologies et gestion des données

### Q1. Quelle stratégie de réplication choisir ?

Le déploiement actuel utilise une architecture Single-Leader : une seule instance PostgreSQL reçoit les lectures et les écritures.

Aucune réplication PostgreSQL vers des nœuds secondaires n'est configurée dans ce laboratoire.

Cette stratégie simplifie la gestion de la cohérence du stock, car toutes les modifications passent par la même base primaire.

### Q2. Réplication synchrone ou asynchrone ?

Il n'y a pas de réplication PostgreSQL configurée dans notre déploiement.

Les opérations SQL sont exécutées de manière synchrone par rapport à la base primaire : le service attend le résultat de la transaction avant de retourner sa réponse.

La diffusion des événements vers Kafka permet ensuite aux autres composants de consommer les changements de manière découplée.

### Q3. Quel niveau de cohérence est nécessaire ?

La gestion du stock nécessite une cohérence forte au niveau de la base de données.

Une réservation doit éviter que deux opérations concurrentes attribuent la même unité de stock.

Pour cela, le service utilise :
- des transactions PostgreSQL ;
- des verrous de lignes avec `SELECT ... FOR UPDATE` ;
- une validation de toutes les quantités avant leur modification ;
- une mise à jour atomique du stock.

### Q4. Comment appliquer le théorème CAP ?

Dans le contexte du stock, la cohérence est prioritaire.

Si la base PostgreSQL devient indisponible, Inventory ne doit pas accepter une réservation sans pouvoir vérifier et enregistrer correctement le stock.

Le comportement recherché est donc orienté CP pour les opérations critiques : préserver la cohérence plutôt que garantir la disponibilité pendant une partition réseau.

Il faut toutefois préciser que le déploiement actuel est une instance PostgreSQL unique et ne constitue pas un cluster CAP distribué.

### Q5. Pourquoi choisir PostgreSQL ?

PostgreSQL est adapté à Inventory parce qu'il fournit :
- les transactions ACID ;
- les contraintes d'intégrité ;
- les verrous de lignes ;
- le type JSONB pour enregistrer les articles d'une réservation ;
- une bonne intégration avec Python.

Sa principale limite dans notre déploiement est l'absence de haute disponibilité : une seule instance de base de données est utilisée.

## 4. Partie II — Migration et persistance

### Q6. Déployer la base de données avec un volume persistant

PostgreSQL 16 est déployé dans un conteneur Docker Compose.

Un volume Docker nommé `inventory-pg-data` conserve les données de la base indépendamment du cycle de vie du conteneur.

Cette solution évite de perdre les données lorsque le conteneur Inventory ou PostgreSQL est recréé.

### Q7. Migration SQLite vers PostgreSQL

Le service Inventory utilisait initialement SQLite.

La migration vers PostgreSQL a permis de séparer le stockage des données du processus applicatif et de préparer le service à un environnement composé de plusieurs conteneurs.

La migration a été effectuée avant les tests présentés dans ce document. Le script de migration ne doit pas être relancé sans précaution, car il peut remplacer les données existantes.

### Q8. Adapter la couche d'accès aux données sans modifier les endpoints

La couche d'accès aux données utilise le pilote `psycopg`.

Le module `inventory/database.py` fournit un gestionnaire de connexion qui :
- ouvre une connexion PostgreSQL ;
- exécute les opérations dans une transaction ;
- valide la transaction en cas de succès ;
- effectue un rollback en cas d'exception ;
- ferme la connexion.

Les endpoints REST existants sont conservés :

| Méthode | Endpoint | Fonction |
|---|---|---|
| GET | `/health` | Vérifier l'état du service |
| GET | `/api/inventory/{product_id}` | Consulter le stock |
| POST | `/api/inventory/check` | Vérifier la disponibilité |
| POST | `/api/inventory/reserve` | Réserver le stock |
| POST | `/api/inventory/release` | Libérer le stock |

L'interface gRPC expose également les opérations `CheckStock`, `ReserveStock` et `ReleaseStock`.

## 5. Problème 2 — Transactions distribuées et Saga

### Q9. Pourquoi utiliser des transactions locales et des compensations ?

Dans une architecture microservices, chaque service possède sa propre base de données.

Une transaction SQL classique ne peut donc pas garantir à elle seule la réussite de plusieurs opérations réparties entre Orders, Inventory, Payments et Shipping.

Une approche consiste à utiliser des transactions locales dans chaque service et des opérations de compensation lorsqu'une étape échoue.

Dans Inventory :
- la réservation diminue le stock ;
- la compensation restitue la quantité réservée.

### Q10. Saga : orchestration ou chorégraphie ?

Deux approches sont possibles :

**Orchestration :** un orchestrateur central pilote les étapes de la transaction et demande aux services d'exécuter leurs opérations.

**Chorégraphie :** les services communiquent à travers des événements. Chaque service réagit aux événements qu'il reçoit.

Dans les deux cas, chaque microservice conserve la responsabilité de ses propres transactions locales.

### Q11. Implémentation de la Saga dans Inventory

Le service Inventory prend en charge les opérations locales de réservation et de compensation.

Une table PostgreSQL `reservations` conserve :
- `reservation_id` : identifiant unique de la réservation ;
- `items` : produits et quantités réservés ;
- `status` : état `RESERVED` ou `RELEASED` ;
- `created_at` et `updated_at` : dates de création et de mise à jour.

Le champ `reservation_id` est également ajouté au message gRPC `ItemsRequest`.

#### Idempotence de la réservation

Lorsqu'une réservation est envoyée avec un identifiant déjà enregistré :
- si les articles correspondent et que le statut est `RESERVED`, le service retourne `Already reserved` ;
- il ne diminue pas le stock une deuxième fois ;
- si le même identifiant est utilisé avec des articles différents, la requête est rejetée ;
- une réservation déjà libérée ne peut pas être réactivée avec le même identifiant.

#### Idempotence de la compensation

Lorsqu'une compensation est demandée :
- Inventory vérifie l'identifiant et les articles ;
- il restitue le stock une seule fois ;
- il passe le statut à `RELEASED` ;
- une deuxième demande retourne `Already released` sans modifier le stock.

Les opérations de réservation et de compensation utilisent des transactions PostgreSQL. Les produits sont verrouillés et validés avant les mises à jour afin d'éviter une modification partielle du stock.

Cette implémentation permet de mieux gérer les nouvelles tentatives provoquées par des erreurs réseau ou des réponses perdues.

## 6. Problème 3 — CQRS et agrégation événementielle

### Q12. Pourquoi éviter l'accès direct aux bases des autres microservices ?

Chaque microservice doit rester propriétaire de ses données.

Si un service consulte directement la base d'un autre service :
- le couplage entre les services augmente ;
- une modification du schéma peut casser les autres services ;
- la sécurité et la maintenance deviennent plus complexes.

CQRS sépare les opérations d'écriture (Command) des opérations de lecture (Query).

Une base de lecture dédiée peut agréger les informations utiles au dashboard sans interroger directement les bases opérationnelles de chaque microservice.

### Q13. Publication des événements Kafka

Inventory publie les événements suivants dans le topic :

`ecommerce.events`

- `StockReserved` : une réservation de stock a été effectuée ;
- `StockReleased` : une compensation a restitué le stock.

Les événements comprennent notamment :
- un identifiant d'événement ;
- le type d'événement ;
- un horodatage ;
- le service source ;
- les produits et quantités concernés ;
- l'identifiant de réservation lorsqu'il est fourni.

La publication intervient après la validation de la transaction PostgreSQL.

Les autres services peuvent ainsi consommer les événements sans accéder directement à la base Inventory.

**Limite connue :** la transaction PostgreSQL et la publication Kafka ne sont pas atomiques dans cette version. Une panne Kafka après le commit SQL peut entraîner une perte d'événement. Une amélioration possible serait le pattern Transactional Outbox.

### Q14. Read Model et service Analytics

Le principe consiste à disposer d'une base de lecture dédiée, alimentée par un consommateur Kafka.

Le consommateur reçoit les événements des différents microservices et met à jour les données agrégées utilisées par le dashboard.

Le service Analytics et son Read Model relèvent de la partie agrégation de l'architecture globale. Le périmètre individuel de ce travail est la publication correcte des événements par Inventory.

## 7. Tests et résultats obtenus

### 7.1 Démarrage des conteneurs

Les services suivants ont été démarrés avec succès :
- `inventory`
- `inventory-grpc`
- `inventory-db`
- `kafka`

Les conteneurs Inventory REST et gRPC ont été reconstruits après les modifications du code.

PostgreSQL est resté actif et son volume persistant a été conservé.

### 7.2 Tests REST et Kafka

Les opérations de vérification, de réservation et de libération ont été testées précédemment.

Les événements `StockReserved` et `StockReleased` ont été observés dans Kafka.

### 7.3 Test d'idempotence de réservation

Pour le produit 1, le stock initial était de 12 unités.

Une réservation d'une unité a été envoyée avec l'identifiant :

`LAB8-RES-20261223-001`

Résultats :

| Opération | Résultat |
|---|---|
| Première réservation | Réussie |
| Deuxième réservation avec le même ID | `Already reserved` |
| Stock après les deux appels | 11 |

La base PostgreSQL contenait une seule réservation avec le statut `RESERVED`.

Le test confirme que le même identifiant ne provoque pas deux retraits de stock.

### 7.4 Test d'idempotence de compensation

La compensation a ensuite été exécutée.

| Opération | Résultat |
|---|---|
| Première compensation | Réussie |
| Stock après compensation | 12 |
| Deuxième compensation avec le même ID | `Already released` |

Le stock est revenu à sa valeur initiale et n'a pas été augmenté une deuxième fois.

### 7.5 Vérification gRPC

Les fichiers protobuf ont été régénérés après l'ajout du champ `reservation_id`.

La compilation Python et le test de conversion d'une requête gRPC vers le modèle applicatif ont réussi.

Le résultat obtenu contenait bien :

`reservation_id='RES-001'`

Les tests fonctionnels gRPC antérieurs avaient également vérifié les opérations de consultation, réservation et libération.

## 8. Limites et améliorations possibles

Les limites de la version actuelle sont :

1. Une seule instance PostgreSQL est configurée : pas de réplication ni de haute disponibilité.
2. La publication Kafka intervient après le commit PostgreSQL, sans Transactional Outbox.
3. Les anciennes requêtes sans `reservation_id` restent compatibles, mais ne bénéficient pas de l'idempotence par identifiant.
4. Le schéma de la table `reservations` doit être intégré à un mécanisme de migration versionné pour faciliter les déploiements sur un environnement vierge.
5. La construction du Read Model global dépend des consommateurs et des autres microservices.

Les améliorations futures pourraient inclure :
- un mécanisme Transactional Outbox ;
- une stratégie de reprise et de retry des événements ;
- une réplication PostgreSQL ;
- des tests de concurrence plus poussés ;
- une intégration complète avec l'orchestrateur Saga.

## 9. Conclusion

Ce laboratoire a permis de faire évoluer le microservice Inventory vers une architecture plus adaptée aux systèmes distribués.

Le service utilise PostgreSQL avec persistance Docker, expose des interfaces REST et gRPC, et publie des événements Kafka.

La gestion transactionnelle du stock protège les opérations de réservation et de compensation. L'ajout d'un identifiant de réservation permet également de rendre ces opérations idempotentes et de limiter les doubles modifications du stock lors des nouvelles tentatives.

Les tests réalisés confirment le bon fonctionnement des scénarios de réservation et de compensation sur le service Inventory.


---
**Fin du document — LAB 8 / Inventory**
'@ | Set-Content -Path .\docs\analysis\inventory-lab8-analysis.md -Encoding UTF8