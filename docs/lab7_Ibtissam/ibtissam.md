# LAB 7 : Orchestration de Microservices avec Kubernetes

- **Nom :** ESSADIKI Ibtissam
- **Microservice principal :** Auth Service (`ibtissamessadiki/msoa-auth:1.0`, port 8081)
- **Cluster :** Docker Desktop Kubernetes (`v1.34.1`, 1 node)

---

## PART I – Analysis

### 1. Analyse des pannes du serveur unique
- **Cause des pannes :** Déployer l'ensemble des 6 microservices, les bases de données, Kafka et RabbitMQ sur une seule machine (Serveur A : 4 cœurs, 8 Go RAM) crée un goulot d'étranglement sévère lors des pics de charge. La saturation du CPU et de la mémoire (OOM - Out Of Memory) provoque le blocage de l'OS et des processus conteneurisés.
- **Impact sur la disponibilité :** Le serveur unique constitue un **SPOF (Single Point of Failure)**. Comme tous les services partagent le même hôte physique et réseau, la chute de la machine hôte entraîne l'indisponibilité totale et immédiate de toute la plateforme e-commerce.

---

## PART II – Deployment with Kubernetes

### 2. Configuration du Deployment
- **a. Ressource :** `Deployment` (`apiVersion: apps/v1`, `kind: Deployment`).
- **b. Nom :** `auth-deployment`
- **c. Réplicas :** `spec.replicas: 3`
- **d. Sélecteur :** `matchLabels: { app: auth-service }`
- **e. Conteneur :** `name: auth`, `image: ibtissamessadiki/msoa-auth:1.0`, `containerPort: 8081`.
- **f. Variables d'environnement :**
  - `AUTH_DB_PATH: "/app/auth.db"`
  - `JWT_SECRET: "msoa-ecommerce-auth-secret-key-2026"`
- **g. Justification des ressources (requests & limits) :**
  - `requests`: `cpu: 100m` (0.1 cœur), `memory: 128Mi`. Garantit que chaque Pod dispose du minimum vital pour exécuter l'interpréteur Python et charger SQLite en mémoire vive sans être évincé lors du scheduling.
  - `limits`: `cpu: 250m` (0.25 cœur), `memory: 256Mi`. Empêche un conteneur défaillant (ex. fuite mémoire ou calcul intensif de hashage bcrypt) de monopoliser les ressources du nœud et de menacer les autres Pods.

### 3. Configuration du Service
- **a. Ressource :** `Service` (`apiVersion: v1`, `kind: Service`).
- **b. Nom :** `auth-service`
- **c. Sélecteur :** `app: auth-service`
- **d. Ports :** `port: 8081` (exposé aux autres services), `targetPort: 8081` (port du conteneur).
- **e. Type de Service et justification :**
  - Type choisi : **`ClusterIP`**.
  - Justification : Le microservice Auth ne doit pas être directement accessible depuis l'Internet public ; il doit être consommé uniquement en interne par l'API Gateway et les autres microservices du cluster Kubernetes (principe de sécurité et de moindre exposition).

### 4. Validation
- `kubectl get deployments,pods,services` : 3/3 Pods `Running`, Deployment `auth-deployment` et Service `auth-service` actifs.
- `kubectl port-forward service/auth-service 8081:8081` : endpoints `/health` et `/api/auth/login` testés avec succès depuis la machine hôte.

> **Limite importante d'architecture :** Chaque réplica de Pod possède son propre système de fichiers éphémère et donc **sa propre base SQLite locale (`3 Pods = 3 bases SQLite indépendantes`)**. Dans un environnement de production hautement disponible, cette base locale devrait être déportée vers une base de données managée externe (PostgreSQL/MySQL en cluster) ou un volume partagé avec verrous appropriés.

---

## PART III – Fault Tolerance and Load Balancing

### 5. Stratégie de répartition de charge
- **a. Stratégie choisie et justification :**
  - Stratégie : **Weighted Round Robin (Round Robin pondéré)**.
  - Justification : Les serveurs physiques de l'entreprise ont des capacités matérielles très hétérogènes (de 4 cœurs / 8 Go pour A jusqu'à 24 cœurs / 48 Go pour E). Un Round Robin classique surchargerait les serveurs modestes. L'attribution d'un poids (`weight`) proportionnel à la puissance de la machine hôte permet d'orienter davantage de requêtes vers les nœuds les plus performants.
- **b. Fichier `nginx.conf` et justification des poids :**
  - Poids configurés : `10.1.0.6:8081 weight=3`, `10.1.0.7:8081 weight=2`, `10.1.0.8:8081 weight=1` (ratio 3:2:1).
  - Justification : Le premier réplica (placé sur le nœud le plus puissant) traite 3 requêtes sur 6 (50%), le second 2 requêtes (33.3%), et le troisième 1 requête (16.7%).

### 7. Tolérance aux pannes et auto-réparation
- **c. Explication de la boucle de réconciliation :**
  - Le `kube-controller-manager` surveille en continu l'état réel du cluster par rapport à l'état désiré (`spec.replicas: 3`). Dès que le Pod `auth-deployment-df9b58cff-rws8s` est supprimé, le contrôleur détecte l'écart (`2 Pods réels < 3 désirés`) et déclenche immédiatement la création d'un Pod de remplacement pour converger vers l'état désiré.
- **d. Comparaison Pod supprimé vs Pod de remplacement :**
  - Pod supprimé : `auth-deployment-df9b58cff-rws8s` (IP: `10.1.0.8`)
  - Pod de remplacement : `auth-deployment-df9b58cff-78mq4` (IP: `10.1.0.11`)
  - Observation : Le nouveau Pod reçoit un nom généré unique et une nouvelle adresse IP dynamique allouée par le plugin réseau (CNI).
- **e. Comportement d'NGINX et solution proposée :**
  - **Comportement observé :** NGINX continue d'envoyer des requêtes vers l'ancienne IP `10.1.0.8`. Constatant l'échec de connexion, NGINX bascule sur `10.1.0.7` (`10.1.0.8:8081, 10.1.0.7:8081`). Le nouveau Pod (`10.1.0.11`) ne reçoit **aucun trafic**.
  - **Explication :** La configuration d'NGINX contenait les adresses IP statiques des Pods en dur. Or, les Pods Kubernetes sont éphémères et leurs adresses IP changent à chaque recréation.
  - **Solution :** Ne jamais cibler les adresses IP directes des Pods. Il faut configurer NGINX pour cibler le nom DNS stable du Service Kubernetes :
    ```nginx
    upstream auth_backend {
        server auth-service.default.svc.cluster.local:8081;
    }
    ```
    Ou utiliser un contrôleur d'Ingress Kubernetes (ex. NGINX Ingress Controller) qui met à jour dynamiquement les Endpoints via l'API Kubernetes.

---

## PART IV – New Version Deployment

### 8. Comparaison de la consommation de ressources
- **Rolling Deployment :** Consommation minimale. Les Pods v2.0 remplacent progressivement les Pods v1.0 un par un (`maxSurge: 1`, `maxUnavailable: 0`). Surcoût maximal d'un seul Pod temporaire.
- **Blue/Green Deployment :** Consommation double (+100%). Deux environnements complets (l'ancienne version Blue et la nouvelle version Green) doivent tourner simultanément pendant toute la phase de qualification avant la bascule du trafic.
- **Canary Deployment :** Consommation très faible. Une seule instance v2.0 (ou un faible pourcentage, ex. 10%) est déployée à côté de la v1.0. Le surcoût matériel est réduit.

### 9. Répartition du trafic pendant la transition
- **Rolling Deployment :** Le trafic est réparti entre v1 et v2 au prorata des Pods actifs (ex. 66% v1 / 33% v2 -> 33% v1 / 66% v2 -> 100% v2).
- **Blue/Green Deployment :** Bascule instantanée (tout ou rien) : 100% sur Blue, puis 100% sur Green dès que le routeur/Service est mis à jour.
- **Canary Deployment :** Routage fin et contrôlé : 90-95% du trafic reste sur la v1.0, 5-10% est dirigé vers la v2.0 (souvent pour un groupe d'utilisateurs test). Si les métriques sont bonnes, la proportion de v2.0 est augmentée progressivement jusqu'à 100%.

### 10. Impact d'un défaut imprévu et mécanisme de rollback
- **Rolling Deployment :** Les utilisateurs routés vers les Pods v2.0 rencontrent l'anomalie. Rollback via `kubectl rollout undo deployment/auth-deployment`, qui relance un cycle inverse pour recréer les Pods v1.0.
- **Blue/Green Deployment :** Impact potentiel sur tous les utilisateurs dès la bascule. En revanche, le **rollback est quasi instantané** : il suffit de rebasculer le sélecteur du Service vers l'environnement Blue (v1.0) qui est resté intact et actif.
- **Canary Deployment :** Impact minimal : seul le faible pourcentage d'utilisateurs routés vers le Canary subit le défaut. Le rollback consiste simplement à détruire le Pod Canary ou à remettre le poids de routage à 0%, sans impacter la majorité des clients.

### 11. Recommandation et justification

**Stratégie recommandée : Rolling Deployment (Déploiement progressif)**

- **Justification :** L'entreprise dispose de ressources matérielles limitées et ne peut pas se permettre de maintenir deux parcs applicatifs complets en simultané comme l'exigerait un Blue/Green (+100% de RAM/CPU). Le Rolling Deployment est nativement géré par l'objet `Deployment` de Kubernetes, garantit le zéro interruption de service (`zero-downtime`), n'ajoute qu'un surcoût marginal d'une instance temporaire, et s'annule facilement en une commande (`kubectl rollout undo`).

```
Transition Rolling Deployment (Exemple avec maxSurge=1, maxUnavailable=0) :

État Initial (v1.0) :   [Pod v1] [Pod v1] [Pod v1]         (100% v1)
Étape 1 (Surge)     :   [Pod v1] [Pod v1] [Pod v1] [Pod v2] (75% v1, 25% v2)
Étape 2             :   [Pod v1] [Pod v1] [Pod v2] [Pod v2] (50% v1, 50% v2)
Étape 3             :   [Pod v1] [Pod v2] [Pod v2] [Pod v2] (25% v1, 75% v2)
État Final (v2.0)   :   [Pod v2] [Pod v2] [Pod v2]         (100% v2)
```