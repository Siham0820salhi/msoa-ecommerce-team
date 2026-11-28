# LAB 5 : analyse et décisions d'architecture

Équipe : SALHI Siham, ESSADIKI Ibtissam, ABRABRI Zineb, EL MIR Hasnae

# Problème 1 : trop de points d'entrée

## Partie I : analyse

### Q1. Frontend direct ou via un intermédiaire

| Critère | Frontend direct vers les services | Via un intermédiaire (gateway) |
|---|---|---|
| Couplage | Fort : le frontend connaît 6 adresses et la structure interne. Déplacer un service impose de modifier le frontend | Faible : une seule adresse, l'architecture interne est cachée |
| Sécurité | 6 services exposés au client. CORS et contrôles d'accès à répéter dans chacun | Un seul point exposé, contrôles transverses centralisables (CORS, authentification, journalisation) |
| Maintenabilité | Chaque changement d'adresse ou de découpage se propage au frontend | Le frontend est stable, seule la gateway évolue |
| Limites | Aucun composant supplémentaire | Point de défaillance unique, un saut réseau de plus, un composant à maintenir |

### Q2. Métier ou simple coordination d'accès ?

La gateway ne fait que **coordonner l'accès** : routage, transmission des requêtes et des réponses, éventuellement CORS et contrôles transverses. Elle ne porte aucune logique métier (calcul du total, réservation du stock, règles de transition des commandes).

Justification : la logique métier appartient aux services, propriétaires de leurs données. Si la gateway la portait, elle serait couplée à tous les services et chaque évolution métier la modifierait. Ce serait un monolithe déguisé, qui contredit l'indépendance des microservices exigée par le sujet.

### Q3. Pattern retenu

Le pattern **API Gateway** : un point d'entrée unique qui reçoit les requêtes des clients et les transmet au bon service (reverse proxy).

Il est préférable à la communication directe parce qu'il réduit le couplage entre le client et l'architecture interne, limite l'exposition des services, et centralise les préoccupations transverses.

## Partie II : implémentation

| Question | Réalisation |
|---|---|
| Q4 | Pattern API Gateway implémenté dans `gateway/` |
| Q5a | Application FastAPI indépendante, port 8080 |
| Q5b | Reverse proxy avec règles de routage par préfixe, adresses statiques au départ |
| Q5c | Méthode, body, paramètres d'URL et headers conservés, statut et body du service renvoyés tels quels |
| Q5d | `API_URLS` du frontend pointés vers `http://localhost:8080` |
| Q5e | Comparaison appel direct contre appel via la gateway pour Catalog et Inventory |

Preuves : `docs/tests/lab5/`.

| Préfixe | Service | Port |
|---|---|---|
| `/api/auth` | auth-service | 8081 |
| `/products`, `/v2/products` | catalog-service | 8082 |
| `/api/inventory` | inventory-service | 8083 |
| `/api/orders` | orders-service | 8084 |
| `/api/payments` | payments-service | 8085 |
| `/api/shipments` | shipping-service | 8086 |

---

# Problème 2 : quand les services changent d'adresse

## Partie I : analyse

### Q1. Liste statique ou registre

| Critère | Liste statique dans la gateway | Registre de services |
|---|---|---|
| Flexibilité | Aucune : un changement d'adresse impose de modifier la configuration et de redémarrer | Totale : les adresses se mettent à jour à chaud |
| Maintenance | Simple au départ, coûteuse dès que les services bougent | Un composant de plus à maintenir et à fiabiliser |
| Complexité d'infrastructure | Aucune | Plus élevée : enregistrement, cohérence, disponibilité du registre |

### Q2. Découverte côté client ou côté intermédiaire

**Choix : découverte côté intermédiaire**, ici la gateway.

Justification : la gateway est déjà le point par lequel passent toutes les requêtes externes. Lui confier la résolution des noms évite que le frontend, ou chaque service, embarque une logique de découverte. Le frontend ne connaît qu'une adresse, et les services restent simples. La découverte côté client multiplierait cette logique dans chaque consommateur.

Limite : la gateway devient plus importante et son indisponibilité reste critique.

### Q3. Mécanisme d'enregistrement et de découverte

| Rôle | Responsable |
|---|---|
| Enregistrer une instance | Le service au démarrage, ou un script d'enregistrement, via `POST /registry/register` |
| Conserver les adresses | Le registre, structure clé-valeur en mémoire dans la gateway (nom logique vers adresse) |
| Résoudre un nom | La gateway, avant chaque requête : elle déduit le nom logique du service d'après le préfixe, puis consulte le registre |

Si le nom n'est pas enregistré, la gateway renvoie `503` sans tenter de transmettre la requête.

Noms logiques : `auth-service`, `catalog-service`, `inventory-service`, `orders-service`, `payments-service`, `shipping-service`.

Limites de la version du TP : le registre est en mémoire, donc perdu au redémarrage de la gateway. Il n'y a ni contrôle de santé ni expiration des enregistrements, donc une adresse périmée reste en place jusqu'à un nouvel enregistrement. En production, on utiliserait Consul, Eureka ou etcd.

## Partie II : implémentation

| Question | Réalisation |
|---|---|
| Q4a | Dictionnaire en mémoire dans la gateway (`gateway/registry.py`) |
| Q4b | `POST /registry/register` avec `{ "name", "address" }` |
| Q4c | `GET /registry/services` |
| Q4d | Enregistrement de Catalog, puis consultation |
| Q5a | La gateway résout l'adresse par le nom logique avant chaque requête |
| Q5b | Service non enregistré : `503` |
| Q5c à e | Catalog enregistré sur 8082, puis relancé sur 9192 et réenregistré : les requêtes passent sans modifier la gateway ni le frontend |

Preuves : `docs/tests/lab5/`.

## Q6. Pattern qui aurait évité les adresses codées en dur

Le pattern **Configuration externalisée** (*Externalized Configuration*), un des principes des applications « 12 facteurs ».

Comment l'appliquer dès le départ :
- aucune adresse, aucun port, aucun secret dans le code ;
- des variables d'environnement ou des fichiers de configuration par environnement (développement, test, production) ;
- pour une plateforme plus grande, un serveur de configuration centralisé (Spring Cloud Config, Consul, etcd) ;
- le **Service Discovery** pour les adresses des services, pour ne plus avoir à les déclarer à la main.

Dans notre projet, Orders utilise déjà un fichier `.env` et un module `config.py`. Les autres services, comme les ports de Catalog et d'Inventory ou les origines CORS, étaient codés en dur : c'est ce qu'il aurait fallu externaliser dès le LAB 2.