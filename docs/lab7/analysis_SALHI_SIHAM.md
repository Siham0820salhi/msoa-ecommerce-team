# LAB 7 : analyse

Ce document regroupe l'analyse de la mise en œuvre de Kubernetes pour le déploiement et l'orchestration des microservices Catalog et Inventory. Il présente les choix d'architecture, la configuration des ressources Kubernetes, la gestion du stockage persistant, les tests réalisés et les résultats obtenus.

Équipe : SALHI Siham, ESSADIKI Ibtissam, ABRABRI Zineb, EL MIR Hassnae

---

# Partie I : analyse et concepts Kubernetes

## Q1. Pourquoi utiliser Kubernetes après Docker Compose ?

Docker Compose permet de lancer plusieurs conteneurs et de définir leurs relations, leurs réseaux et leurs volumes. Cependant, il offre des capacités limitées pour gérer automatiquement les applications en production ou dans un environnement distribué.

Kubernetes est une plateforme d'orchestration de conteneurs qui permet notamment :

- **Déploiement déclaratif :** décrire l'état souhaité de l'application dans des fichiers YAML.
- **Auto-réparation :** recréer automatiquement un Pod supprimé ou défaillant.
- **Scalabilité :** augmenter ou diminuer le nombre de réplicas.
- **Découverte de services :** permettre aux microservices de communiquer grâce aux noms DNS des Services.
- **Équilibrage de charge :** distribuer les requêtes entre les Pods disponibles derrière un Service.
- **Stockage persistant :** conserver les données indépendamment du cycle de vie des Pods.

Kubernetes complète donc Docker : Docker permet de construire et d'exécuter les conteneurs, tandis que Kubernetes orchestre leur déploiement et leur fonctionnement.

## Q2. Quelles sont les principales ressources Kubernetes utilisées ?

| Ressource | Rôle |
|---|---|
| Pod | Plus petite unité déployable de Kubernetes. Il contient un ou plusieurs conteneurs. |
| Deployment | Maintient le nombre souhaité de Pods et gère leur remplacement et leurs mises à jour. |
| Service | Fournit une adresse stable pour accéder aux Pods et distribue les requêtes vers les endpoints disponibles. |
| PersistentVolume (PV) | Représente un espace de stockage disponible dans le cluster. |
| PersistentVolumeClaim (PVC) | Demande une capacité de stockage persistante. |
| ConfigMap | Permet de séparer la configuration du code et des images. |
| Namespace | Permet d'isoler et d'organiser les ressources Kubernetes. |

Dans ce laboratoire, les ressources principalement utilisées sont les Pods, Deployments, Services et PersistentVolumeClaims.

## Q3. Quelle est la différence entre un Pod, un Deployment et un Service ?

Un **Pod** exécute un ou plusieurs conteneurs. Il possède une adresse IP interne qui peut changer lorsqu'il est supprimé et recréé.

Un **Deployment** décrit le nombre de réplicas souhaité. Par exemple, avec `replicas: 3`, Kubernetes maintient trois Pods disponibles pour le service Catalog.

Un **Service** fournit un point d'accès stable vers les Pods correspondant à son sélecteur. Il évite aux autres composants de devoir connaître les adresses IP individuelles des Pods.

Ces trois ressources sont complémentaires :

- Le Pod exécute l'application.
- Le Deployment maintient les instances de l'application.
- Le Service fournit un accès stable aux instances.

## Q4. Pourquoi utiliser un Service ClusterIP ?

Le type `ClusterIP` expose un service uniquement à l'intérieur du cluster Kubernetes.

Il convient aux communications internes entre microservices. Par exemple :

- `catalog-service` permet d'accéder au service Catalog sur le port 8082.
- `inventory-service` permet d'accéder au service Inventory sur les ports 8083 (REST) et 50051 (gRPC).
- `nginx-service` permet d'accéder au reverse proxy NGINX sur le port 80.

Pour tester les applications depuis la machine hôte, nous avons utilisé `kubectl port-forward`. Cette commande crée temporairement un tunnel entre un port local et une ressource Kubernetes, sans publier directement le Service sur Internet.

---

# Partie II : déploiement du service Catalog et de NGINX

## Q5. Comment le service Catalog a-t-il été déployé ?

Le service Catalog a été déployé à partir de l'image Docker publiée sur Docker Hub :

` s ihamsalhi/msoa-catalog:1.0 `

L'image utilisée est :

` s ihamsalhi/msoa-catalog:1.0 `

Le Deployment `catalog-deployment` utilise trois réplicas.

| Paramètre | Configuration |
|---|---|
| Image | `sihamsalhi/msoa-catalog:1.0` |
| Nombre de réplicas | 3 |
| Port applicatif | 8082 |
| Service | `catalog-service` |
| Type du Service | ClusterIP |
| Stockage | `catalog-pvc` |
| Accès | Interne au cluster |

Les trois Pods permettent de maintenir plusieurs instances du service Catalog.

Le Service `catalog-service` sélectionne les Pods portant le label `app: catalog` et distribue les requêtes vers leurs endpoints.

## Q6. Pourquoi utiliser NGINX devant Catalog ?

NGINX a été déployé comme reverse proxy devant le service Catalog.

Son rôle est de recevoir les requêtes HTTP et de les transmettre au Service Kubernetes `catalog-service`.

La configuration utilise le nom DNS du Service plutôt que les adresses IP des Pods.

L'architecture est donc :

`Client → nginx-service → NGINX → catalog-service → Catalog Pods`

Cette approche présente plusieurs avantages :

- Le client dispose d'un point d'accès unique.
- NGINX ne dépend pas des adresses IP individuelles des Pods.
- Kubernetes gère les endpoints du Service.
- Les requêtes peuvent être distribuées entre les différentes instances Catalog.

Le Deployment `nginx-lb` utilise un seul Pod NGINX, tandis que le service Catalog dispose de trois réplicas.

## Q7. Comment vérifier le fonctionnement et la répartition des requêtes ?

Plusieurs tests ont été réalisés :

- Vérification de l'endpoint `/health`.
- Récupération des produits avec `/products`.
- Vérification de la route `/v2/products`.
- Envoi de 20 requêtes HTTP successives via NGINX.
- Consultation des logs des Pods Catalog.

Les résultats ont montré que les requêtes recevaient des réponses HTTP 200 et que les trois Pods Catalog recevaient des requêtes.

Cela confirme le fonctionnement du Service Kubernetes et la distribution des requêtes entre les instances disponibles.

## Q8. Comment Kubernetes gère-t-il la suppression d'un Pod ?

Un test de récupération a été effectué en supprimant volontairement un Pod Catalog.

Le Deployment a détecté que le nombre de Pods disponibles était inférieur au nombre de réplicas souhaité et a créé automatiquement un nouveau Pod.

Le même principe a été vérifié avec le Pod NGINX.

Après la recréation, les tests de santé et les requêtes API ont de nouveau fonctionné.

Cette expérience démontre le mécanisme d'auto-réparation de Kubernetes.

---

# Partie III : déploiement du service Inventory avec REST et gRPC

## Q9. Pourquoi Inventory utilise-t-il deux conteneurs dans le même Pod ?

Le service Inventory expose deux interfaces :

- Une API REST sur le port 8083.
- Un serveur gRPC sur le port 50051.

Les deux processus utilisent la même logique métier et la même base de données SQLite.

Nous avons donc choisi de déployer deux conteneurs dans un même Pod :

| Conteneur | Commande | Port |
|---|---|---|
| `inventory-rest` | `uvicorn main:app --host 0.0.0.0 --port 8083` | 8083 |
| `inventory-grpc` | `python grpc_server.py` | 50051 |

Les deux conteneurs montent le même volume persistant dans `/data` et utilisent la variable d'environnement :

`DB_PATH=/data/inventory.db`

Ce choix permet aux deux interfaces d'accéder au même stock.

Un seul réplicat Inventory a été configuré, car les deux processus partagent une base SQLite sur un volume local. Augmenter le nombre de Pods avec cette architecture nécessiterait une solution de stockage et de coordination adaptée à plusieurs instances.

## Q10. Comment la base de données Inventory a-t-elle été rendue persistante ?

La base de données initiale `inventory.db` contient les données réelles du service Inventory.

Pour éviter de repartir d'une base vide, nous avons :

1. Créé le PVC `inventory-pvc`.
2. Créé temporairement un Pod utilitaire pour monter le PVC.
3. Copié le fichier local `inventory.db` vers `/data/inventory.db`.
4. Vérifié les données présentes dans la base avec un conteneur Python.
5. Monté le PVC dans les deux conteneurs REST et gRPC.

Configuration du stockage :

| Paramètre | Valeur |
|---|---|
| PVC | `inventory-pvc` |
| Capacité demandée | 1 Gi |
| Access Mode | ReadWriteOnce |
| StorageClass | hostpath |
| Chemin de montage | `/data` |
| Fichier SQLite | `/data/inventory.db` |

Le PVC est resté à l'état `Bound`, ce qui confirme qu'il a été associé à un volume disponible.

Les Pods temporaires utilisés pour la copie et la vérification ont ensuite été supprimés. Le PVC et les données ont été conservés.

## Q11. Comment le service Inventory est-il exposé dans Kubernetes ?

Le Service `inventory-service` est de type `ClusterIP`.

Il expose deux ports :

| Port du Service | TargetPort | Protocole | Interface |
|---|---|---|---|
| 8083 | 8083 | TCP | REST |
| 50051 | 50051 | TCP | gRPC |

Le Service sélectionne le Pod Inventory grâce au label `app: inventory`.

Les deux endpoints observés pointent vers le même Pod, mais sur des ports différents :

- `10.1.0.19:8083`
- `10.1.0.19:50051`

Cette configuration permet aux autres services du cluster d'accéder aux deux interfaces par le même nom DNS : `inventory-service`.

## Q12. Comment les interfaces REST et gRPC ont-elles été testées ?

### a. Tests REST

Les tests ont été réalisés en utilisant un port-forward :

`kubectl port-forward service/inventory-service 18083:8083`

Les opérations suivantes ont été vérifiées :

| Test | Résultat |
|---|---|
| `GET /health` | `inventory UP` |
| `GET /api/inventory/1` | Stock initial : 12 |
| `POST /api/inventory/check` avec 2 unités | `available: true` |
| `POST /api/inventory/reserve` avec 2 unités | `success: true` |
| Consultation après réservation | Stock : 10 |
| `POST /api/inventory/release` avec 2 unités | `success: true` |
| Consultation après libération | Stock : 12 |

Les résultats démontrent que les opérations de vérification, réservation et libération du stock fonctionnent correctement.

### b. Tests gRPC

Le serveur gRPC a été exposé temporairement avec :

`kubectl port-forward service/inventory-service 50051:50051`

Le client `inventory/grpc_client_test.py` a exécuté six tests :

| Test | Résultat obtenu |
|---|---|
| Vérification de 2 unités pour le produit 1 | `True` |
| Vérification de 999 unités pour le produit 1 | `False` |
| Réservation de 2 unités | `True` |
| Réservation multiple avec stock insuffisant | `FAILED_PRECONDITION` |
| Réservation d'un produit inexistant | `NOT_FOUND` |
| Libération de 2 unités | `True` |

Le test de réservation multiple a également vérifié le comportement transactionnel : lorsqu'une réservation échoue à cause d'un stock insuffisant, les modifications précédentes sont annulées.

Enfin, une consultation REST après les tests gRPC a confirmé que le stock était toujours de 12 unités.

Cela démontre que les deux interfaces partagent correctement la même base de données.

---

# Partie IV : validation de la persistance et de l'auto-réparation

## Q13. Les données sont-elles conservées après la suppression d'un Pod ?

Un test de persistance a été réalisé sur Inventory.

La procédure était la suivante :

1. Vérifier que le Pod Inventory était `2/2 Running`.
2. Supprimer volontairement le Pod avec `kubectl delete pod`.
3. Attendre que le Deployment recrée automatiquement un nouveau Pod.
4. Vérifier que le nouveau Pod est `2/2 Running`.
5. Reconnecter le port-forward REST.
6. Vérifier l'état du service et la quantité du produit 1.

Résultats obtenus :

| Vérification | Résultat |
|---|---|
| Suppression de l'ancien Pod | Réussie |
| Création automatique d'un nouveau Pod | Réussie |
| État du nouveau Pod | `2/2 Running` |
| Endpoint `/health` | `inventory UP` |
| Stock du produit 1 après recréation | 12 |

Le premier test REST après suppression a échoué, car le port-forward existant avait été interrompu avec l'ancien Pod. Après reconnexion au Service, les requêtes ont de nouveau fonctionné.

Le stock est resté à 12 unités. Cela confirme que les données sont stockées dans le PVC et non uniquement dans le système de fichiers éphémère du conteneur.

Il faut distinguer les deux mécanismes :

- Le Deployment recrée les Pods.
- Le PVC conserve les données.

## Q14. Quel est l'état final des ressources Kubernetes ?

La vérification globale a donné les résultats suivants :

### Deployments

| Deployment | Réplicas disponibles |
|---|---|
| `catalog-deployment` | 3/3 |
| `inventory-deployment` | 1/1 |
| `nginx-lb` | 1/1 |

### Services

| Service | Type | Ports |
|---|---|---|
| `catalog-service` | ClusterIP | 8082 |
| `inventory-service` | ClusterIP | 8083, 50051 |
| `nginx-service` | ClusterIP | 80 |

### PersistentVolumeClaims

| PVC | État | Capacité |
|---|---|---|
| `catalog-pvc` | Bound | 1 Gi |
| `inventory-pvc` | Bound | 1 Gi |

### Pods

Les Pods Catalog, Inventory et NGINX étaient tous en état `Running` et prêts.

Le Pod `catalog-client` était en état `Completed`, ce qui est normal pour un Pod de test dont la tâche est terminée.

Les endpoints des Services ont également été vérifiés. Ils pointent vers les Pods correspondant aux sélecteurs configurés.

---

# Partie V : bilan et limites

## Q15. Quels sont les avantages de cette architecture Kubernetes ?

Les tests réalisés démontrent plusieurs avantages :

- **Haute disponibilité applicative :** Catalog possède trois réplicas.
- **Auto-réparation :** les Pods supprimés sont automatiquement recréés par leurs Deployments.
- **Découverte de services :** les communications internes utilisent des noms de Services stables.
- **Équilibrage de charge :** les requêtes Catalog sont distribuées entre ses trois Pods.
- **Persistance :** les bases de données sont stockées sur des volumes persistants.
- **Séparation des interfaces :** REST et gRPC sont exécutés dans deux conteneurs distincts.
- **Validation fonctionnelle :** les opérations REST et gRPC ont été testées avec succès.

## Q16. Quelles sont les limites et améliorations possibles ?

L'architecture fonctionne correctement dans le cadre du laboratoire, mais certaines limites doivent être reconnues.

**1. SQLite et la scalabilité**

Inventory utilise SQLite, qui convient à cette démonstration. Cependant, multiplier les Pods partageant un même fichier SQLite sur un stockage local n'est pas une stratégie adaptée à une architecture fortement distribuée.

Pour une architecture de production, une base de données centralisée comme PostgreSQL serait plus adaptée à plusieurs instances concurrentes.

**2. Stockage hostpath**

La StorageClass `hostpath` convient à l'environnement local Docker Desktop utilisé pour le laboratoire. Elle ne fournit pas à elle seule les garanties de stockage distribué d'un cluster de production.

**3. Supervision des conteneurs**

Le Deployment Inventory utilise des probes HTTP sur le service REST. Une amélioration serait d'ajouter une vérification spécifique de la disponibilité du serveur gRPC.

**4. Exposition des services**

Les Services sont de type ClusterIP et ne sont donc pas directement accessibles depuis l'extérieur du cluster. Pour un environnement plus complet, un Ingress ou un LoadBalancer pourrait être ajouté selon les besoins.

**5. Sécurité**

Une amélioration consisterait à ajouter des Secrets pour les informations sensibles, des politiques réseau et des permissions RBAC adaptées.

## Conclusion

Ce laboratoire a permis de passer d'un déploiement de conteneurs avec Docker Compose à une orchestration avec Kubernetes.

Les services Catalog et Inventory ont été déployés à l'aide de Deployments et de Services. NGINX a été configuré comme reverse proxy devant Catalog. Inventory a été déployé avec deux conteneurs, REST et gRPC, partageant un volume persistant.

Les tests ont validé le fonctionnement des API, la distribution des requêtes entre les réplicas Catalog, la réservation et la libération du stock, ainsi que la conservation des données après la suppression et la recréation d'un Pod.

Les objectifs techniques principaux du laboratoire ont donc été atteints dans l'environnement Kubernetes local utilisé.

---

# Organisation des preuves et captures d'écran

Les captures d'écran des tests sont regroupées dans le dossier `screenshots/LAB7/`.

| Fichier | Contenu |
|---|---|
| `LAB7_Catalog_01_Deployments.png` | État des Deployments |
| `LAB7_Catalog_02_Pods.png` | Pods Catalog |
| `LAB7_Catalog_03_PVC.png` | PVC Catalog |
| `LAB7_Catalog_04_Services.png` | Services Catalog et NGINX |
| `LAB7_Catalog_05_Endpoints.png` | Endpoints Catalog et NGINX |
| `LAB7_Catalog_06_Configuration.png` | Configuration NGINX |
| `LAB7_Catalog_07_API_Products.png` | Test de récupération des produits |
| `LAB7_Catalog_08_API_Health.png` | Test de santé Catalog |
| `LAB7_Catalog_09_LoadBalancing.png` | Répartition des requêtes |
| `LAB7_Catalog_10_Recovery.png` | Récupération automatique Catalog |
| `LAB7_Catalog_11_Recovery_API.png` | API après récupération |
| `LAB7_Inventory_01_Deployment.png` | Deployment Inventory |
| `LAB7_Inventory_02_Pods_REST_gRPC.png` | Conteneurs REST et gRPC |
| `LAB7_Inventory_03_PVC_Bound.png` | PVC Inventory |
| `LAB7_Inventory_04_Service_Endpoints.png` | Service et endpoints Inventory |
| `LAB7_Inventory_05_REST_Tests.png` | Tests de l'API REST |
| `LAB7_Inventory_06_gRPC_Tests.png` | Tests du client gRPC |
| `LAB7_Inventory_07_Persistence_After_Pod_Deletion.png` | Persistance après suppression du Pod |
| `LAB7_Final_Cluster_Status.png` | État global du cluster |

**Remarque :** les captures doivent être ajoutées au dossier au fur et à mesure de leur réalisation. La liste ci-dessus constitue la liste des preuves à conserver, pas une affirmation qu'elles ont toutes déjà été enregistrées.
