# LAB 8 : Data Management in Microservices

- **Nom :** ESSADIKI Ibtissam
- **Microservice principal :** Auth Service
- **Base de données migrée :** PostgreSQL (Docker container `auth-postgres`, port `5432`)

---

## PART I – Technology Choice (Auth Service)

### 1. Stratégie de réplication
- **Choix :** **Single-Leader Replication (Leader-Follower)**.
- **Justification :** Le service Auth gère un trafic fortement orienté vers la lecture (vérifications fréquentes de tokens JWT par les clients et les autres microservices via `/api/auth/me`). Les écritures (inscriptions) sont rares. Le modèle Single-Leader permet de centraliser l'écriture sur un seul nœud (le Leader) pour garantir l'intégrité et l'unicité stricte, tout en répliquant les données vers des Followers pour encaisser la charge en lecture.

### 2. Réplication synchrone vs asynchrone
- **Choix :** **Semi-synchrone**.
- **Justification :** Pour l'authentification et l'inscription, la durabilité des données est critique. Une réplication purement asynchrone risquerait de perdre un compte utilisateur nouvellement créé en cas de panne du Leader. Le mode semi-synchrone garantit qu'au moins un réplica a validé l'écriture avant de confirmer le succès au client, assurant un excellent compromis entre performance et cohérence.

### 3. Garanties de cohérence (Consistency)
- **a. Opérations nécessitant une cohérence forte (Strong Consistency) :**
  - Inscription (`POST /api/auth/register`) : indispensable pour interdire formellement deux inscriptions simultanées avec le même email (`UNIQUE constraint`).
  - Déconnexion / Révocation (`POST /api/auth/logout`) : un token révoqué doit être invalidé immédiatement et de manière synchrone pour empêcher toute réutilisation malveillante.
- **b. Opérations tolérant une cohérence éventuelle (Eventual Consistency) :**
  - La mise à jour des métadonnées non critiques du profil utilisateur ou la consultation des statistiques globales.

### 4. Théorème CAP (En cas de coupure réseau - Network Partition)
- **Choix :** **CP (Consistency + Partition Tolerance)**.
- **Exemple concret pour Auth :** En cas de partition réseau isolant une partie des réplicas, le système Auth doit refuser les nouvelles inscriptions ou modifications pour éviter les conflits d'écriture (ex. deux utilisateurs créés avec le même email sur des partitions différentes). L'intégrité des identifiants et la sécurité priment sur la disponibilité absolue.

### 5. Choix du SGBD et compromis
- **a. Technologie choisie :** **PostgreSQL**.
- **Justification :** Auth possède un schéma relationnel tabulaire strict (`users`, `revoked_tokens`) nécessitant des contraintes d'intégrité rigoureuses (`PRIMARY KEY`, `UNIQUE`, `NOT NULL`) et des transactions ACID complètes. De plus, PostgreSQL a de faibles besoins en ressources pour un service d'authentification et permet une transition naturelle depuis SQLite.
- **b. Limites et trade-offs :** Contrairement à NoSQL (MongoDB/Cassandra), PostgreSQL ne gère pas le sharding horizontal natif de manière transparente, ce qui limite la scalabilité en écriture sur un seul cluster sans architecture distribuée avancée (ex. Citus).

---

## PART II – Migration & Distributed Transactions (SAGA)

### 6. & 7. Migration SQLite ➔ PostgreSQL
- **Mise en place :** Lancement d'un conteneur PostgreSQL `auth-postgres` sur le port `5432` avec un volume persistant (`auth_postgres_data:/var/lib/postgresql`).
- **Script de migration (`migrate_to_postgres.py`) :** Transfert de l'ensemble des enregistrements de la base SQLite (`auth.db`) vers PostgreSQL avec gestion des conflits (`ON CONFLICT (id) DO NOTHING`).
- **Validation :** Endpoint `/health` mis à jour pour retourner dynamiquement `"database": "PostgreSQL"` après connexion réussie.

### 8. Adaptation de la couche d'accès aux données
- Le code source (`auth/main.py`) a été mis à jour pour utiliser le pilote `psycopg2` avec un gestionnaire de connexion unifié (`DBWrapper`) tout en préservant 100% des endpoints REST et contrats d'API existants.

### 9. & 10. Gestion des transactions distribuées (Pattern SAGA)
- **a. Microservices impliqués lors d'une commande :** `Orders`, `Inventory`, `Payments`, `Shipping`.
- **b. Transactions locales :** Création de commande (`Orders`), réservation de stock (`Inventory`), paiement (`Payments`), préparation logistique (`Shipping`).
- **c. Risque d'incohérence :** Si le paiement échoue après la réservation du stock, le stock reste bloqué.
- **d. Transactions de compensation :** En cas d'échec du paiement, appel automatique à `Inventory.release()` pour recréditer le stock et marquer la commande comme `REJECTED`.
- **Choix du pattern SAGA (Orchestration vs Chorégraphie) :** Le pattern **Orchestration** a été retenu. Le service `Orders` agit comme un coordinateur central (Saga Coordinator) qui pilote séquentiellement les étapes et déclenche les compensations en cas d'erreur, garantissant une meilleure traçabilité et évitant le couplage fort de la chorégraphie.

---

## PART III – CQRS & Event-Driven Data Aggregation

### 12. & 13. Le pattern CQRS
- **a. Pourquoi interroger directement les bases des autres services est proscrit :** Cela viole le principe fondamental de l'isolation des microservices (*Database-per-Service*), crée un couplage fort et surcharge les bases transactionnelles (OLTP).
- **b. Apport du CQRS :** Séparer le modèle d'écriture (commandes) du modèle de lecture (requêtes analytiques dénormalisées).
- **c. Implémentation via Kafka (Service Analytics - Port 8087) :**
  - Les microservices publient des événements métier asynchrones sur le topic Kafka `ecommerce.events` (`OrderCreated`, `PaymentSucceeded`, `ShipmentStatusUpdated`, `OrderCancelled`).
  - Le service **Analytics** consomme ces événements, alimente son Read Model (`stats`), et expose les données agrégées via `GET /api/analytics/summary` et `GET /api/analytics/events`, avec support complet du **Replay** (`POST /api/analytics/replay`).