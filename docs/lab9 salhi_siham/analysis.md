# LAB 9 — RESILIENCE AND SECURITY OF MICROSERVICES

## 1. Introduction

Ce laboratoire a pour objectif d'améliorer la résilience et la sécurité de l'application e-commerce basée sur une architecture microservices.

Les travaux portent sur quatre axes :

1. L'adaptation automatique des ressources en fonction de la charge avec Kubernetes HPA.
2. La sécurisation des requêtes avec JSON Web Token (JWT).
3. La sécurisation des communications internes avec Mutual TLS (mTLS).
4. La gestion des accès des partenaires externes avec OAuth 2.0.

Une vérification complémentaire porte également sur l'intégration de Payments et Shipping à travers un scénario de commande, de paiement et de création automatique d'expédition.

L'implémentation et les tests présentés dans ce document concernent principalement les microservices Catalog et Inventory, ainsi que leurs interactions avec Auth, Orders, API Gateway, Payments et Shipping.

---

# 2. Problem 1 — Adapting to Variations in Workload

## 2.1. Choix de la stratégie d'autoscaling

Le scénario décrit deux périodes :

- Les heures normales, durant lesquelles la consommation CPU est faible.
- Les périodes de promotion, durant lesquelles le trafic augmente fortement.

La stratégie retenue est le **Horizontal Pod Autoscaler (HPA)**.

Le HPA adapte automatiquement le nombre de Pods en fonction de l'utilisation des ressources. Il est donc adapté à une variation du trafic qui nécessite davantage ou moins d'instances d'un microservice.

Le Vertical Pod Autoscaler (VPA) ajuste principalement les ressources CPU et mémoire attribuées aux Pods. Il ne répond pas aussi directement au besoin de multiplier les instances pendant les périodes de forte activité.

## 2.2. Calcul de l'utilisation CPU

Les paramètres fournis dans le sujet sont :

| Paramètre | Valeur |
|---|---:|
| Nombre initial de replicas | 3 |
| CPU request par Pod | 200m |
| Utilisation moyenne en période normale | 40m |
| Utilisation moyenne en période promotionnelle | 180m |
| Cible CPU du HPA | 70 % |
| Nombre minimum de replicas | 1 |
| Nombre maximum de replicas | 6 |

La formule est :

\[
CPU\ Utilization = \frac{CPU\ Usage}{CPU\ Request}\times100
\]

**Période normale :**

\[
\frac{40m}{200m}\times100=20\%
\]

**Période promotionnelle :**

\[
\frac{180m}{200m}\times100=90\%
\]

## 2.3. Calcul du nombre souhaité de replicas

La formule théorique utilisée par Kubernetes est :

\[
DesiredReplicas =
\left\lceil
CurrentReplicas \times
\frac{CurrentCPUUtilization}{TargetCPUUtilization}
\right\rceil
\]

En considérant trois replicas au départ :

**Période normale :**

\[
\left\lceil3\times\frac{20}{70}\right\rceil=1
\]

Le nombre souhaité est donc de 1 replica, en tenant compte du minimum configuré.

**Période promotionnelle :**

\[
\left\lceil3\times\frac{90}{70}\right\rceil=4
\]

Le nombre souhaité est de 4 replicas.

## 2.4. Configuration Kubernetes

Le fichier `k8s/catalog-hpa.yaml` configure le HPA du déploiement Catalog.

Principaux paramètres :

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-deployment
  minReplicas: 1
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

Le Deployment Catalog utilise une requête CPU de `200m` par Pod.

Un Metrics Server a également été installé afin de permettre à Kubernetes de collecter les métriques nécessaires au fonctionnement du HPA.

### Configuration complémentaire du HPA pour Inventory

Un deuxième HPA a également été configuré pour le service Inventory afin de compléter la configuration de l'autoscaling horizontal.

Le fichier `k8s/inventory/inventory-hpa.yaml` configure les paramètres suivants :

| Paramètre | Valeur |
|---|---:|
| Deployment ciblé | `inventory-deployment` |
| Minimum de replicas | 1 |
| Maximum de replicas | 6 |
| Cible CPU | 70 % |

Les deux conteneurs du Deployment Inventory, `inventory-rest` et `inventory-grpc`, disposent de ressources CPU et mémoire définies :

```yaml
resources:
  requests:
    cpu: 200m
    memory: 128Mi
  limits:
    cpu: 250m
    memory: 256Mi
```

Cette configuration permet au HPA de disposer de requêtes CPU pour calculer l'utilisation des ressources du Pod.

## 2.5. Simulation et résultats expérimentaux — Catalog

La charge CPU a été simulée dans le conteneur Catalog avec :

```powershell
kubectl exec deployment/catalog-deployment -- sh -c "timeout 60s yes > /dev/null"
```

La commande `yes` génère une charge CPU jusqu'à l'arrêt imposé par `timeout`.

Les observations réalisées :

| Situation | Résultat observé |
|---|---|
| État initial | 1 Pod Catalog |
| Début de la charge | Augmentation de la consommation CPU |
| Charge détectée | 106 % / cible 70 % |
| Après ajustement | Passage de 1 à 2 Pods |
| Après environ 6 minutes sans charge | Retour de 2 à 1 Pod |

Les deux Pods ont été observés en état `Running` pendant la montée en charge.

Après la diminution de la charge, le HPA a réduit le nombre de replicas à 1.

## 2.6. Vérification expérimentale — Inventory

Le HPA Inventory a été vérifié avec les commandes Kubernetes :

```powershell
kubectl get hpa

kubectl get pods -l app=inventory

kubectl get deployment inventory-deployment
```

Les résultats observés étaient :

| Élément | Résultat |
|---|---|
| HPA | `inventory-hpa` |
| Deployment ciblé | `inventory-deployment` |
| Cible CPU | 70 % |
| Minimum de replicas | 1 |
| Maximum de replicas | 6 |
| CPU observé lors de la vérification | 2 % |
| Nombre de replicas | 1 |

Le Pod Inventory a été observé dans l'état `2/2 Running`, avec zéro redémarrage lors de la dernière vérification.

Une simulation de charge a également été tentée. La métrique CPU a temporairement atteint environ `71 % / 70 %`, puis est redescendue lorsque la charge a cessé.

Cependant, le nombre de replicas est resté à 1 pendant les observations. La montée en charge de 1 à 2 replicas n'a donc pas été démontrée expérimentalement pour Inventory.

Le HPA était néanmoins actif et capable de récupérer les métriques CPU lors de la vérification.

## 2.7. Comparaison entre théorie et expérimentation

| Élément | Résultat théorique | Résultat observé |
|---|---:|---|
| CPU en période normale | 20 % | Faible consommation au repos |
| CPU en période promotionnelle | 90 % | 106 % lors de la simulation Catalog |
| Replicas en période normale, avec 3 au départ | 1 | Retour à 1 pour Catalog |
| Replicas en période promotionnelle, avec 3 au départ | 4 | Passage de 1 à 2 pour Catalog pendant le test |
| HPA Inventory | Cible CPU 70 % | Métriques disponibles, replicas restés à 1 |

Les résultats confirment le fonctionnement de l'autoscaling horizontal sur Catalog.

Cependant, la simulation avec `yes` est un test de charge CPU et ne reproduit pas exactement les valeurs moyennes de 40m et 180m du scénario théorique. De plus, l'expérience Catalog a été effectuée à partir d'un seul replica initial, et non de trois.

Pour Inventory, la configuration HPA et la collecte des métriques ont été vérifiées, mais une augmentation du nombre de replicas n'a pas été observée.

La comparaison est donc fonctionnelle et qualitative, et non une reproduction exacte du calcul théorique pour les deux services.

---

# 3. Problem 2 — Securing Client Requests Using JWT

## 3.1. Objectif

L'objectif est de permettre aux microservices de vérifier l'identité et les permissions des utilisateurs sans devoir contacter Auth à chaque requête.

La solution retenue est l'utilisation de JSON Web Tokens (JWT) signés.

Après une authentification réussie, le service Auth génère un token contenant les informations nécessaires à l'identification et à l'autorisation.

Les autres services peuvent vérifier sa signature et ses claims de manière indépendante lorsque cette validation est implémentée dans le service concerné.

## 3.2. Claims et validation du token

Les tokens utilisateurs utilisés dans l'application contiennent notamment :

- `sub` : identifiant de l'utilisateur.
- `email` : adresse électronique.
- `role` : rôle de l'utilisateur.
- `iat` : date de création du token.
- `exp` : date d'expiration.

Le service Inventory vérifie notamment :

1. La présence de l'en-tête `Authorization: Bearer`.
2. La validité de la signature.
3. L'algorithme HS256.
4. L'expiration du token.
5. La présence et la validité des claims nécessaires.
6. Le rôle autorisé pour l'opération demandée.

Les décisions d'autorisation sont appliquées dans les microservices concernés, et pas uniquement dans l'API Gateway. Cela permet également de protéger les endpoints lorsqu'un client tente d'accéder directement à un service.

## 3.3. Endpoints Inventory et autorisations

Les endpoints principaux sont répartis selon leur niveau de protection.

| Endpoint | Protection | Accès |
|---|---|---|
| `GET /health` | Public | Vérification de santé |
| `GET /api/inventory/{product_id}` | Public | Consultation du stock |
| `POST /api/inventory/check` | Public | Vérification de disponibilité |
| `POST /api/inventory/reserve` | JWT + rôle | ADMIN, SERVICE |
| `POST /api/inventory/release` | JWT + rôle | ADMIN, SERVICE |
| `GET /api/inventory/partner/{product_id}` | OAuth scope | `inventory:read` |
| `PUT /api/inventory/partner/{product_id}` | OAuth scope | `inventory:write` |

Les deux derniers endpoints sont réservés au scénario OAuth 2.0 du problème 4.

## 3.4. Intégration dans les microservices

Le service Auth génère les tokens après connexion.

Le Gateway transmet le token dans les requêtes suivantes.

Le service Orders transmet également les informations d'authentification nécessaires lors de ses appels gRPC vers Inventory.

Le service Inventory valide le JWT et applique ses règles d'autorisation.

Les vérifications ont été intégrées notamment dans :

- `auth/main.py`
- `orders/app/security.py`
- `orders/app/clients/inventory_client.py`
- `inventory/security.py`
- `inventory/main.py`
- `inventory/grpc_server.py`

Les communications internes conservent également la vérification de la clé `x-service-key` lorsqu'elle est requise.

## 3.5. Tests de sécurité

Les tests suivants ont été réalisés :

| Scénario | Résultat |
|---|---|
| Connexion avec identifiants valides | JWT obtenu |
| Consultation de `/api/auth/me` avec JWT valide | HTTP 200 |
| Consultation avec token absent | HTTP 401 |
| Consultation avec token invalide | HTTP 401 |
| Réservation directe Inventory sans token | HTTP 401 |
| Réservation directe avec rôle CUSTOMER non autorisé | HTTP 403 |
| Création d'une commande avec JWT valide via Gateway | Réussie |

Une commande a été créée avec succès via le Gateway. L'opération a déclenché une réservation du stock dans Inventory via gRPC.

Le stock du produit concerné est passé de 12 à 11 lors d'un premier test, puis de 11 à 10 lors d'un autre test.

Ces résultats démontrent que l'authentification et les restrictions de rôles sont appliquées sur les parcours testés.

---

# 4. Problem 3 — Securing Communication Between Microservices

## 4.1. Communication choisie

La communication sélectionnée pour l'implémentation mTLS est :

**Orders → Inventory (gRPC)**

Cette communication est importante car Orders contacte Inventory pour réserver ou libérer des quantités de stock.

La mise en place de mTLS permet :

- De chiffrer les échanges.
- De vérifier l'identité du serveur Inventory.
- De vérifier l'identité du client Orders.
- De rejeter les certificats non fiables.

## 4.2. Certificats et établissement de la confiance

Une autorité de certification locale (CA) a été créée pour le laboratoire.

Les fichiers générés sont :

| Fichier | Rôle |
|---|---|
| `ca.key` | Clé privée de l'autorité de certification |
| `ca.crt` | Certificat de l'autorité de certification |
| `inventory-server.key` | Clé privée du serveur Inventory |
| `inventory-server.crt` | Certificat du serveur Inventory |
| `orders-client.key` | Clé privée du client Orders |
| `orders-client.crt` | Certificat du client Orders |

Les certificats serveur et client ont été signés par la même CA.

La vérification OpenSSL a réussi :

```powershell
openssl verify -CAfile .\certs\mtls\ca.crt .\certs\mtls\inventory-server.crt

openssl verify -CAfile .\certs\mtls\ca.crt .\certs\mtls\orders-client.crt
```

Les deux certificats ont retourné `OK`.

Les clés privées sont exclues du suivi Git à l'aide de `.gitignore`.

## 4.3. Configuration mTLS

Dans `inventory/grpc_server.py`, le serveur gRPC utilise `grpc.ssl_server_credentials` avec :

- La clé privée du serveur.
- Le certificat serveur.
- Le certificat CA.
- `require_client_auth=True`.

Dans `orders/app/clients/inventory_client.py`, le client utilise `grpc.ssl_channel_credentials` avec :

- Le certificat CA pour vérifier le serveur.
- La clé privée du client Orders.
- Le certificat client Orders.

La connexion utilise ensuite `grpc.secure_channel` au lieu d'un canal non chiffré.

Les mécanismes JWT et `x-service-key` sont conservés en complément de mTLS.

## 4.4. Déploiement Docker Compose

Les certificats nécessaires ont été montés dans les conteneurs concernés en lecture seule.

Le conteneur Inventory reçoit uniquement les fichiers nécessaires à son identité serveur et à la vérification de la CA.

Le conteneur Orders reçoit uniquement les fichiers nécessaires à son identité client et à la vérification de la CA.

La clé privée de la CA n'est pas montée dans les conteneurs applicatifs.

Les deux services ont démarré correctement et les logs Inventory ont confirmé :

```text
Inventory secure gRPC server listening on port 50051 (mTLS)
```

## 4.5. Vérification de la sécurité

Trois scénarios ont été testés.

| Scénario | Résultat observé |
|---|---|
| Certificat client valide et signé par la CA | Connexion acceptée |
| Aucun certificat client | Connexion rejetée |
| Certificat client auto-signé et non fiable | Connexion rejetée |

**Test positif :**

Une commande a été créée via le Gateway. Orders a pu communiquer avec Inventory en gRPC sécurisé. La réservation a été effectuée et le stock est passé de 11 à 10.

**Test sans certificat :**

Le client a tenté d'appeler `CheckStock` sans présenter de certificat client.

Le serveur a rejeté la connexion avec l'erreur :

```text
PEER_DID_NOT_RETURN_A_CERTIFICATE
```

**Test avec certificat non fiable :**

Un certificat client auto-signé a été créé et utilisé pour tenter une connexion.

Le serveur a rejeté la connexion avec :

```text
CERTIFICATE_VERIFY_FAILED: self signed certificate
```

Ces résultats confirment que le serveur exige un certificat client signé par l'autorité de certification de confiance.

## 4.6. Configuration des certificats mTLS dans Kubernetes

Une configuration complémentaire a été réalisée pour le déploiement Kubernetes d'Inventory.

Lors de la première exécution, le conteneur gRPC Inventory redémarrait car les fichiers de certificats nécessaires n'étaient pas disponibles dans son environnement.

L'erreur observée concernait l'absence du fichier :

```text
/run/mtls/inventory-server.key
```

Pour corriger ce problème, un Secret Kubernetes nommé `inventory-mtls` a été créé à partir des fichiers nécessaires au serveur Inventory :

- `ca.crt`
- `inventory-server.crt`
- `inventory-server.key`

Le Secret a ensuite été monté dans le conteneur gRPC sous `/run/mtls`, avec le paramètre d'environnement :

```yaml
- name: MTLS_CERT_DIR
  value: /run/mtls
```

Le montage est réalisé en lecture seule.

Après application de la configuration corrigée, le déploiement a été vérifié avec :

```powershell
kubectl rollout status deployment/inventory-deployment

kubectl get pods -l app=inventory

kubectl get deployment inventory-deployment
```

Résultats observés :

| Élément | Résultat |
|---|---|
| Rollout Inventory | Réussi |
| Conteneur REST | Running |
| Conteneur gRPC | Running |
| État du Pod | 2/2 Running |
| Redémarrages lors de la dernière vérification | 0 |
| Deployment | 1/1 Ready |

Cette correction permet au conteneur gRPC Inventory de retrouver les fichiers de certificats nécessaires à son démarrage dans Kubernetes.

**Limite :** les tests fonctionnels mTLS positifs et négatifs présentés précédemment ont été réalisés avec Docker Compose pour la communication Orders → Inventory. Dans Kubernetes, le Secret mTLS a été créé et monté, et le Pod Inventory a été stabilisé. Cependant, une validation complète de la communication gRPC mTLS entre Orders et Inventory dans le cluster Kubernetes n'a pas été démontrée.

---

# 5. Problem 4 — Securing External Service Calls Using OAuth 2.0

## 5.1. Identification des partenaires, ressources et scopes

Le sujet présente trois scénarios de partenaires externes.

| Scénario | Client | Resource Owner | Ressources protégées | Scopes proposés |
|---|---|---|---|---|
| Comptabilité | Système du comptable externe | Entreprise exploitant la plateforme | Paiements et transactions financières | `payments:read`, `transactions:read` |
| Gestion de stock | Système externe de gestion de stock | Entreprise exploitant la plateforme | Quantités de stock | `inventory:read`, `inventory:write` |
| Fournisseurs | Système du fournisseur | Entreprise exploitant la plateforme, avec restriction aux produits du fournisseur | Produits et informations du fournisseur | `catalog:read`, `catalog:write` |

Les scopes limitent les opérations accessibles à chaque partenaire.

Par exemple, le comptable reçoit uniquement des permissions de lecture, tandis que le partenaire Inventory peut consulter et mettre à jour les quantités de stock.

Le scénario implémenté dans ce laboratoire est celui du partenaire de gestion de stock.

## 5.2. Choix du flux OAuth 2.0

Le flux retenu est **Client Credentials Grant**.

Il est adapté aux communications entre applications ou systèmes automatisés, sans intervention directe d'un utilisateur humain.

Les acteurs sont :

- Client OAuth : système externe `inventory-partner-01`.
- Authorization Server : service Auth.
- Resource Server : service Inventory.
- Resource Owner : entreprise propriétaire de la plateforme et des données de stock.

Le client s'authentifie auprès du service Auth avec son identifiant et son secret.

Après validation, Auth délivre un access token de type Bearer.

La durée de validité configurée est de 15 minutes, soit 900 secondes.

## 5.3. Scopes et endpoints

Deux scopes sont définis :

| Scope | Permission |
|---|---|
| `inventory:read` | Consulter la quantité disponible |
| `inventory:write` | Modifier la quantité en stock |

Les endpoints partenaires sont :

```text
GET /api/inventory/partner/{product_id}
PUT /api/inventory/partner/{product_id}
```

Le endpoint de génération du token est :

```text
POST /api/auth/oauth/token
```

Il reçoit notamment :

- `grant_type=client_credentials`
- `client_id`
- `client_secret`
- `scope`

Le secret du client est stocké dans le fichier `.env`, exclu du suivi Git.

Le service Auth vérifie les identifiants du client et les scopes demandés avant de générer un JWT signé.

Le service Inventory vérifie indépendamment le token, sa signature, son expiration et les scopes nécessaires à chaque opération.

## 5.4. Tests fonctionnels et de sécurité

**Obtention du token :**

Le partenaire `inventory-partner-01` a obtenu un access token avec :

```text
TokenType : Bearer
ExpiresIn : 900
Scope     : inventory:read inventory:write
```

Le token lui-même et le secret client ne sont pas affichés dans les captures.

**Lecture autorisée :**

Avec le scope `inventory:read`, le partenaire a consulté le stock du produit 1.

Résultat observé :

```text
productId : 1
stock     : 10
client_id : inventory-partner-01
```

**Écriture refusée avec un scope insuffisant :**

Un token contenant uniquement `inventory:read` a été utilisé pour effectuer une requête PUT.

Résultat :

```text
HTTP 403
```

L'opération a été refusée car le client ne possédait pas le scope `inventory:write`.

**Écriture autorisée :**

Avec un token contenant les deux scopes, le partenaire a modifié le stock du produit 1.

Résultats observés :

| Étape | Stock |
|---|---:|
| Valeur initiale | 15 |
| Après modification OAuth | 16 |
| Après restauration | 15 |

La modification a été vérifiée directement auprès du service Inventory.

**Absence de token :**

Une requête vers l'endpoint protégé sans token a été rejetée :

```text
HTTP 401
```

**Identifiants client incorrects :**

Une demande de token avec un secret client incorrect a été rejetée :

```text
HTTP 401
```

## 5.5. Résumé des résultats OAuth

| Test | Résultat attendu | Résultat obtenu |
|---|---:|---:|
| Obtention d'un token valide | Succès | Succès |
| Lecture avec `inventory:read` | Autorisée | Autorisée |
| Écriture avec `inventory:read inventory:write` | Autorisée | Autorisée |
| Écriture avec `inventory:read` seul | HTTP 403 | HTTP 403 |
| Lecture sans token | HTTP 401 | HTTP 401 |
| Identifiants client invalides | HTTP 401 | HTTP 401 |

Les tests confirment le contrôle d'accès basé sur les scopes.

**Limites de l'implémentation :**

Cette solution est une implémentation pédagogique simplifiée du flux Client Credentials. Elle utilise un client configuré par variables d'environnement et un JWT signé avec le secret partagé de l'application.

Pour un environnement de production, il faudrait notamment prévoir une gestion centralisée des clients, la rotation et la révocation des secrets, une gestion plus complète des tokens et une surveillance des tentatives d'accès.

L'endpoint de mise à jour du stock modifie directement la base de données. La publication d'un événement métier `StockUpdated` n'a pas été validée dans ce scénario OAuth.

---

# 6. Captures d'écran et preuves expérimentales

Les captures suivantes documentent les configurations, les tests de sécurité et les résultats expérimentaux du laboratoire. Elles sont conservées dans le dossier `docs/tests/lab9 salhi_siham/`.

## 6.1. Configuration générale et Docker Compose

| Fichier | Contenu |
|---|---|
| `01-test des image docker .png` | Vérification des images Docker |
| `02-docker-compose-services.png` | Configuration des services Docker Compose |
| `03-services-startup-health.png` | Démarrage et état des services |
| `33--all-microservices-health-check.png` | Vérification globale des microservices |

## 6.2. JWT

| Fichier | Contenu |
|---|---|
| `06-auth-register-customer.png` | Création d'un compte client |
| `07-auth-login-jwt.png` | Connexion et obtention du JWT |
| `08-auth-jwt-verified.png` | Vérification du JWT |
| `09-auth-rejected-without-jwt.png` | Requête refusée sans JWT |
| `10-inventory-reserve-no-token-401.png` | Réservation refusée sans token |
| `11-inventory-reserve-customer-403.png` | Réservation refusée avec rôle insuffisant |
| `12-CREATE ORDER WITH CUSTOMER JWT.png` | Création d'une commande avec JWT client |
| `13-customer-order-created.png` | Confirmation de création de commande |
| `14-inventory-stock-after-order.png` | Vérification du stock après réservation |
| `19-jwt-invalid-token-401.png` | Rejet d'un JWT invalide |

## 6.3. HPA

| Fichier | Contenu |
|---|---|
| `15-hpa-catalog-normal-load.png` | État du HPA Catalog en période normale |
| `16-hpa-catalog-cpu-load-detected.png` | Détection de la charge CPU Catalog |
| `17-hpa-catalog-autoscaling-1-to-2.png` | Passage de 1 à 2 replicas Catalog |
| `18-hpa-catalog-scale-down-2-to-1.png` | Retour de 2 à 1 replica Catalog |

Les vérifications complémentaires d'Inventory portent sur :

- La configuration du HPA `inventory-hpa`.
- La disponibilité des métriques CPU.
- Les ressources CPU et mémoire des conteneurs REST et gRPC.
- L'état du Pod Inventory `2/2 Running`.
- La stabilité du déploiement après correction du montage des certificats mTLS.

Le test de charge Inventory a temporairement atteint environ 71 % de CPU pour une cible de 70 %, mais n'a pas démontré de changement du nombre de replicas. Il n'est donc pas présenté comme une montée en charge réussie.

## 6.4. mTLS

| Fichier | Contenu |
|---|---|
| `20-mtls-certificates-isolation.png` | Certificats et isolation des fichiers |
| `21-mtls-services-healthy.png` | État des services |
| `22-mtls-jwt-authenticated.png` | Authentification JWT dans le scénario testé |
| `22-mtls-order-success.png` | Résultat positif du scénario de commande |
| `23-mtls-rejects-client-without-cert.png` | Rejet d'un client sans certificat |
| `24-mtls-rejects-client-without-cert_test2.png` | Deuxième test de rejet sans certificat |
| `25-mtls-rejects-untrusted-cert_test3.png` | Rejet d'un certificat non fiable |

La correction du déploiement Kubernetes Inventory a également été vérifiée à l'aide des commandes `kubectl rollout status`, `kubectl get pods` et `kubectl get deployment`.

## 6.5. OAuth 2.0

| Fichier | Contenu |
|---|---|
| `27-oauth-client-credentials-token.png` | Obtention du token Client Credentials |
| `27-oauth-read-only-write-forbidden.png` | Écriture refusée avec un scope de lecture seul |
| `28-oauth-write-authorized.png` | Écriture autorisée |
| `29-oauth-write-authorized_test2.png` | Deuxième test d'écriture autorisée |
| `30-oauth-missing-token-401.png` | Rejet sans token |
| `32-oauth-invalid-client-401.png` | Rejet des identifiants client incorrects |

Les captures sont conservées dans le dossier de preuves du laboratoire. Les secrets et les tokens complets ne doivent pas être exposés dans les captures.

---

# 7. Problem 5 — End-to-End Integration of Payments and Shipping

## 7.1. Objectif

Cette vérification complémentaire porte sur l'intégration des services Payments et Shipping dans le parcours de commande e-commerce.

L'objectif est de vérifier qu'un paiement accepté déclenche automatiquement la création d'une expédition grâce au mécanisme Transactional Outbox et à RabbitMQ.

Le scénario testé est :

**Auth → API Gateway → Orders → Inventory → Payments → Outbox → RabbitMQ → Shipping Consumer → Shipment**

## 7.2. Création de la commande

Une commande a été créée via l'API Gateway avec un JWT utilisateur valide.

| Élément | Valeur |
|---|---|
| Order ID | `fe68b3b7-e302-434c-bb53-03a8451dc670` |
| Client | Lab9 Integration Test |
| Produit | Logitech MX Master 3S |
| Product ID | 4 |
| Quantité | 1 |
| Prix unitaire | 1 199 MAD |
| Total | 1 199 MAD |
| Statut initial | PENDING_PAYMENT |

## 7.3. Réservation du stock

Le stock du produit 4 a été vérifié avant et après la création de la commande.

| Situation | Stock |
|---|---:|
| Avant réservation | 25 |
| Après réservation | 24 |

Cette diminution confirme que la réservation a été effectuée pour la quantité demandée.

## 7.4. Traitement du paiement

Le service Payments a accepté le paiement associé à la commande.

| Élément | Résultat |
|---|---|
| Payment ID | `f45bc286-f0bf-4810-ac75-34f8f3cb63e6` |
| Montant | 1 199 MAD |
| Méthode | CARD |
| Statut | SUCCESS |

## 7.5. Transactional Outbox et RabbitMQ

Après l'enregistrement du paiement, un événement `PaymentSucceeded` a été créé dans l'Outbox.

| Élément | Résultat |
|---|---|
| Event ID | `ae521029-1536-42f8-a020-c37c181693c4` |
| Type | PaymentSucceeded |
| Statut Outbox | PUBLISHED |
| Nombre de tentatives | 1 |
| Dernière erreur | Aucune |

Le statut `PUBLISHED` confirme que l'événement a été publié avec succès.

## 7.6. Consommation par Shipping

Le consommateur Shipping, connecté à RabbitMQ, a reçu l'événement et créé automatiquement une expédition.

Les logs ont confirmé :

```text
Created shipment 4d2e725c-a534-4a2d-9d43-50952a3ef0b8 for order fe68b3b7-e302-434c-bb53-03a8451dc670

Event ae521029-1536-42f8-a020-c37c181693c4 -> CREATED (shipment 4d2e725c-a534-4a2d-9d43-50952a3ef0b8), acked
```

L'expédition a ensuite été consultée via l'API.

| Élément | Résultat |
|---|---|
| Shipment ID | `4d2e725c-a534-4a2d-9d43-50952a3ef0b8` |
| Tracking number | `MSOA-C0Q5H7PJ` |
| Adresse | 123 Avenue Mohammed V, Casablanca |
| Statut | PREPARING |

Le statut `PREPARING` signifie que l'expédition a été créée et est en préparation. Il ne signifie pas que la commande a été livrée.

## 7.7. Vérification globale Docker Compose

La commande `docker compose ps` a affiché 13 conteneurs démarrés :

- Auth
- Catalog
- Inventory
- Inventory PostgreSQL
- Inventory gRPC
- Orders
- Payments
- Shipping
- Shipping Consumer
- API Gateway
- Analytics
- Kafka
- RabbitMQ

Les healthchecks Docker de Payments et Shipping ont retourné `healthy`, avec un `FailingStreak` égal à 0.

Les endpoints accessibles depuis Windows ont également été vérifiés :

| Endpoint | Résultat |
|---|---|
| Gateway `/health` | Service UP |
| Analytics `/health` | Service UP |
| Payments healthcheck Docker | healthy |
| Shipping healthcheck Docker | healthy |

Les ports 8085 et 8086 ne sont pas publiés sur l'hôte Windows dans la configuration Compose observée. Leur absence d'accès via `localhost` ne signifie donc pas que les services sont arrêtés.

## 7.8. Bilan du scénario de bout en bout

| Étape | Résultat |
|---|---|
| Authentification JWT | Réussie |
| Création de commande | Réussie |
| Réservation Inventory | Réussie |
| Paiement | SUCCESS |
| Création de l'événement Outbox | Réussie |
| Publication RabbitMQ | PUBLISHED |
| Consommation de l'événement | Réussie |
| Création de l'expédition | Réussie |
| Consultation de l'expédition | Réussie |

Ce scénario confirme le fonctionnement intégré des services Orders, Inventory, Payments et Shipping pour le parcours testé.

**Limite :** le test confirme la création de l'expédition avec le statut `PREPARING`. Il ne valide pas la livraison physique ni l'ensemble des scénarios possibles de panne et de reprise.

---

# 8. Conclusion générale

Ce laboratoire a permis de mettre en œuvre et de tester plusieurs mécanismes essentiels pour améliorer la résilience et la sécurité d'une architecture microservices.

Le HPA a démontré sa capacité à augmenter et diminuer automatiquement le nombre de Pods Catalog selon la charge CPU. Pour Inventory, le HPA a été configuré et les métriques CPU ont été récupérées, mais une augmentation du nombre de replicas n'a pas été observée pendant le test réalisé.

JWT a permis de vérifier l'identité des utilisateurs et d'appliquer des restrictions basées sur les rôles. Les tests ont montré que les requêtes sans token, avec token invalide ou avec permissions insuffisantes sont rejetées sur les parcours testés.

mTLS a permis de sécuriser la communication gRPC entre Orders et Inventory. Les tests réalisés avec Docker Compose ont confirmé l'acceptation d'un certificat client fiable et le rejet des certificats absents ou non fiables. Une configuration complémentaire a également été mise en place dans Kubernetes pour fournir les certificats nécessaires au démarrage du serveur gRPC Inventory.

OAuth 2.0 a permis de fournir un accès contrôlé à un partenaire externe de gestion de stock, en distinguant les permissions de lecture et d'écriture grâce aux scopes.

Enfin, le scénario d'intégration complémentaire a confirmé le fonctionnement du parcours de commande, de paiement et de création automatique d'une expédition à travers Transactional Outbox et RabbitMQ.

## 8.1. Limites et améliorations possibles

Plusieurs améliorations restent possibles :

- Poursuivre les tests de montée en charge d'Inventory afin de démontrer expérimentalement l'augmentation et la diminution de ses replicas.
- Étendre et valider la configuration HPA sur les autres microservices concernés.
- Étendre les tests JWT à l'ensemble des microservices de l'application.
- Compléter la validation mTLS dans Kubernetes en testant effectivement la communication gRPC entre Orders et Inventory dans le cluster.
- Déployer et valider mTLS sur les communications internes supplémentaires.
- Remplacer l'implémentation OAuth pédagogique par un serveur d'autorisation plus complet pour un environnement de production.
- Ajouter la publication d'événements métier lors des mises à jour de stock réalisées par le partenaire externe.
- Renforcer la gestion des secrets, leur rotation et leur révocation.
- Tester davantage les scénarios de panne et de reprise du traitement asynchrone Payments–Shipping.

## 8.2. Bilan

Les quatre axes principaux du Lab 9 ont été abordés et les scénarios associés à Catalog et Inventory ont été testés dans le périmètre décrit.

La vérification complémentaire Payments–Shipping a également permis de valider un parcours de bout en bout intégrant plusieurs microservices et une communication asynchrone.

Les résultats expérimentaux confirment le fonctionnement des mécanismes implémentés dans les périmètres effectivement validés. Les limites identifiées permettent de distinguer les fonctionnalités vérifiées des améliorations qui nécessiteraient des travaux supplémentaires.