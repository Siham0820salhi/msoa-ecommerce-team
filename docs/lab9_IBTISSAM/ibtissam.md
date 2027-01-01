# LAB 9 : Resilience and Security of Microservices

- **Nom :** ESSADIKI Ibtissam
- **Microservices :** Auth Service & API Gateway

---

## Problem 1 : Adaptation aux variations de charge (Autoscaling)

### 1. Analyse et calculs théoriques
- **a. Approche choisie : HPA (Horizontal Pod Autoscaler).**
  - *Justification :* Les ventes flash provoquent des pics de charge soudains et prévisibles (de 20h à 22h). Augmenter le nombre de Pods (HPA) permet d'absorber le trafic sans interruption de service. Le VPA (Vertical Pod Autoscaler) nécessiterait de redémarrer les conteneurs pour allouer plus de CPU/RAM, ce qui introduirait des coupures en pleine période de vente.
- **b. Utilisation moyenne du CPU :**
  - CPU request = `200m`.
  - Période normale : $40\text{m} / 200\text{m} = \mathbf{20\%}$.
  - Ventes flash : $180\text{m} / 200\text{m} = \mathbf{90\%}$.
- **c. Nombre désiré de réplicas (Formule Kubernetes : $\lceil \text{replicas} \times \frac{\text{usage}}{\text{target}} \rceil$) :**
  - Target CPU = $70\%$ (soit $140\text{m}$).
  - Période normale : $\lceil 3 \times \frac{40}{140} \rceil = \lceil 0.85 \rceil = 1 \rightarrow \mathbf{1\ Pod}$ (car minReplicas = 1).
  - Ventes flash : $\lceil 3 \times \frac{180}{140} \rceil = \lceil 3.85 \rceil = \mathbf{4\ Pods}$.

---

## Problem 2 : Sécurisation des requêtes par JWT (RBAC)

### 4. Spécification des accès et JWT
- **a. Endpoints publics vs protégés :**
  - *Publics :* `POST /api/auth/login`, `POST /api/auth/register`, `GET /products` (consultation du catalogue), `/health`.
  - *Protégés :* `GET /api/auth/me` (utilisateur connecté), `/api/orders` (client propriétaire de ses commandes), modification des prix dans Catalog (réservé exclusivement au rôle `ADMIN`).
- **b. Claims JWT requis :**
  - `sub` : Identifiant unique de l'utilisateur (`userId`).
  - `email` : Adresse email de l'utilisateur.
  - `role` : Rôle RBAC (`CUSTOMER` ou `ADMIN`).
  - `exp` : Date d'expiration (24 heures).
- **c. Où valider le JWT ? (Principe de "Defense in Depth") :**
  - *À l'API Gateway :* Première ligne de défense. Valide l'authenticité du token (signature, expiration) et bloque les requêtes non authentifiées avant qu'elles n'atteignent le réseau interne.
  - *Aux microservices :* Deuxième ligne de défense. Chaque microservice applique les règles métier et les autorisations fines (ex. vérifier que `order.userId == jwt.sub`, ou que `jwt.role == ADMIN`). Protège également contre les appels directs qui contourneraient la Gateway.

### 7. Scénarios de test de sécurité
- **a. Sans JWT :** Rejet immédiat avec `401 Unauthorized` (`"Authorization token required"`).
- **b. JWT invalide ou expiré :** Rejet avec `401 Unauthorized` (`"Token has expired"` ou `"Invalid token"`).
- **c. JWT valide mais rôle insuffisant (ex. CUSTOMER voulant modifier un prix) :** Rejet avec `403 Forbidden` (`"Admin privileges required"`).
- **d. JWT valide avec les permissions requises :** Accès autorisé (`200 OK`).

---

## Problem 3 : Sécurisation inter-services (mTLS)

### 8. & 9. Authentification mutuelle et chiffrement
- **a. Communications critiques :** La communication interne entre `Orders` et `Payments` (déclenchement des paiements et remboursements).
- **b. Certificats et mTLS :**
  - Utilisation d'une Autorité de Certification interne (CA). Chaque microservice possède son propre certificat X.509 signé par la CA et sa clé privée.
  - Lors de l'établissement de la connexion TLS, le client vérifie le certificat du serveur, et le serveur vérifie le certificat du client (**authentification mutuelle**). Cela empêche le service `Shipping` ou tout autre conteneur compromis d'usurper l'identité d'`Orders`.

---

## Problem 4 : Appels externes et OAuth 2.0

### 11. & 12. Scénarios partenaires et Scopes
- **Flux utilisé :** **OAuth 2.0 Client Credentials Grant** (communication Machine-to-Machine sans intervention humaine).
- **Scénarios et Scopes :**
  - *Comptabilité :* Client externe avec scope `read:payments` (lecture seule des transactions).
  - *Gestion de stock externe :* Scope `inventory:read` et `inventory:write` (mise à jour des quantités).
  - *Fournisseurs :* Scope `catalog:write` (ajout et mise à jour de leurs propres produits).
- Toute requête externe dépourvue du scope requis est rejetée avec un statut `403 Forbidden`.