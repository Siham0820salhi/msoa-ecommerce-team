# LAB 9 : Sécurité d'Orders et de la Gateway

Zineb ABRABRI. Services : **Orders** (8084) et **API Gateway** (8080).
Ce document complète le travail commun décrit dans `docs/lab9 salhi_siham/analysis.md` (mTLS Orders → Inventory, OAuth Inventory, HPA Catalog).

## Q4a. Endpoints d'Orders et droits d'accès

| Endpoint | Type | Qui peut y accéder |
|---|---|---|
| `GET /health` | Public | Tout le monde (sondes Kubernetes, Docker) |
| `POST /api/orders` | Protégé | Client (`CUSTOMER` ou `ADMIN`) pour son propre compte uniquement |
| `GET /api/orders?userId=` | Protégé | Le client propriétaire, `ADMIN`, services internes |
| `GET /api/orders/{id}` | Protégé | Le client propriétaire, `ADMIN`, services internes |
| `POST /api/orders/{id}/cancel` | Protégé | Le client propriétaire ou `ADMIN` |
| `PATCH /api/orders/{id}/status` | Protégé | Passage à `PAID` : **uniquement** le service Payments (`X-Service-Key`) |

Un utilisateur non authentifié ne peut donc plus lire de commandes, et un client ne peut ni lire les commandes d'un autre client ni marquer une commande comme payée.

## Q4b. Claims du JWT, durée de validité et contrôles

Claims utilisés par Orders (token émis par Auth, signé en HS256) :

| Claim | Rôle |
|---|---|
| `sub` | Identifiant de l'utilisateur, comparé au propriétaire de la commande |
| `role` | `CUSTOMER` ou `ADMIN` : décide des droits |
| `exp` | Date d'expiration |
| `iat` | Date d'émission (information) |

Durée de validité : **24 h** (`JWT_EXPIRE_HOURS` dans Auth).

Contrôles faits par Orders, dans cet ordre :
1. présence de l'en-tête `Authorization: Bearer <token>`, sinon **401** ;
2. signature HS256 avec le secret partagé `JWT_SECRET`, sinon **401** ;
3. token non expiré (`exp`), sinon **401** ;
4. claims obligatoires `sub`, `role`, `exp` présents, et rôle utilisateur valide (`CUSTOMER` ou `ADMIN`), sinon **401**. Un token OAuth de partenaire (sans `role`) est donc refusé ;
5. règle métier : le `sub` doit être le propriétaire de la commande, sauf pour `ADMIN`, sinon **403**.

Si `JWT_SECRET` n'est pas configuré, Orders répond **503** au lieu d'accepter les tokens.

## Q4c. Où valider le JWT et où décider des droits

- **La Gateway transmet** le JWT sans le modifier : `gateway/main.py` recopie tous les en-têtes de la requête vers le service, sauf `host`, `content-length` et `connection`. L'en-tête `Authorization` arrive donc tel quel à Orders.
- **Orders valide le JWT lui-même** (`orders/app/security.py`, `AUTH_MODE=local`), sans appeler Auth à chaque requête. Avant le LAB 9, Orders appelait `GET /api/auth/me` sur Auth pour chaque requête (`AUTH_MODE=remote`, conservé pour comparaison).
- **Les décisions d'autorisation sont prises dans Orders** (`assert_access` et la route de liste), parce que c'est Orders qui connaît le propriétaire de chaque commande.
- **Requêtes qui contournent la Gateway** : un appel direct sur `http://localhost:8084` est soumis aux mêmes contrôles, puisque la validation est dans Orders et pas dans la Gateway.

Appels de service à service : Payments et Shipping s'authentifient auprès d'Orders avec `X-Service-Key`. Vers Inventory, Orders envoie la clé de service, le JWT de l'utilisateur quand il y en a un, et passe par mTLS.

## Q8. Communications internes d'Orders

| Communication | Protocole | Protection |
|---|---|---|
| Orders → Inventory (réserver / libérer le stock) | gRPC | **mTLS** + JWT + clé de service (Q9-Q10, voir le travail de Siham) |
| Orders → Catalog (prix des produits) | HTTP | Réseau interne ; candidat suivant pour mTLS |
| Orders → Shipping (statut d'expédition avant annulation) | HTTP | Réseau interne ; candidat suivant pour mTLS |
| Payments → Orders (marquer une commande `PAID`) | HTTP | `X-Service-Key` ; candidat pour mTLS |
| Orders → Kafka (événements) | Kafka | Réseau interne |

Certificats pour Orders → Inventory : une autorité de certification de l'équipe (`ca.crt`), un certificat serveur pour Inventory (émis pour `inventory-grpc`) et un certificat client pour Orders (`orders-client.crt`). Chaque côté ne fait confiance qu'aux certificats signés par cette autorité.

## Modifications d'Orders au LAB 9

- **JWT local** : `orders/app/security.py`, `AUTH_MODE=local` par défaut, avec `JWT_SECRET` fourni par la configuration (Docker Compose, Secret Kubernetes `msoa-jwt-secrets`).
- **Rôle `ADMIN`** : accès à toutes les commandes.
- **mTLS** : si un certificat manque, Orders répond **503** (« mTLS certificates are missing ») au lieu d'une erreur 500. Le JWT n'est ajouté aux métadonnées gRPC que s'il existe.
- **Kubernetes** : `k8s/orders/deployment.yaml` monte les certificats depuis le Secret `orders-mtls` et utilise `MTLS_SERVER_NAME=inventory-grpc`, parce que l'adresse Kubernetes (`inventory-service:50051`) diffère du nom inscrit dans le certificat serveur.
- **Image** : `zinebabrabri/msoa-orders:lab9` (l'image `1.0` reste celle du LAB 6).

Secrets Kubernetes à créer avant `kubectl apply` :

```powershell
kubectl create secret generic msoa-jwt-secrets --from-literal=JWT_SECRET=<secret JWT>
kubectl create secret generic msoa-internal-secrets --from-literal=INTERNAL_API_KEY=<clé interne>
kubectl create secret generic orders-mtls --from-file=ca.crt=certs/mtls/ca.crt --from-file=orders-client.crt=certs/mtls/orders-client.crt --from-file=orders-client.key=certs/mtls/orders-client.key
```

## Q7. Tests de sécurité d'Orders

Tests automatisés (`orders/tests/test_lab9.py`, `pytest` : 57 tests réussis) :

| Scénario | Résultat attendu | Test |
|---|---|---|
| a. Sans JWT | 401 | `test_no_jwt_401` |
| b. JWT avec une mauvaise signature | 401 | `test_invalid_signature_401` |
| b. JWT expiré | 401 | `test_expired_jwt_401` |
| b. Token OAuth de partenaire (pas de rôle utilisateur) | 401 | `test_oauth_client_token_rejected_401` |
| c. Client qui lit les commandes d'un autre client | 403 | `test_other_customer_forbidden_403` |
| d. Propriétaire de la commande, puis `ADMIN` | 200 | `test_owner_and_admin_allowed` |
| Validation sans appel à Auth | Auth jamais appelé | `test_validation_does_not_call_auth` |
| `JWT_SECRET` absent | 503 | `test_missing_secret_503` |
| Certificats mTLS absents | 503 | `test_mtls_missing_certificates_returns_503` |

Tests de bout en bout avec Docker Compose (tous les services démarrés, image `zinebabrabri/msoa-orders:lab9`) :

| Scénario | Via la Gateway (`localhost:8080`) | Direct (`http://orders:8084`, réseau Docker) |
|---|---|---|
| a. Sans JWT | 401 `Authentication required` | 401 `Authentication required` |
| b. Texte quelconque comme JWT | 401 `Invalid token` | (non refait) |
| b. JWT avec signature falsifiée | 401 `Invalid token` | 401 `Invalid token` |
| c. Client 2 liste les commandes de `user-1` | 403 `You can only list your own orders` | 403 `You can only list your own orders` |
| d. `user-1` liste ses commandes | 200 | 200 |

Commande complète via la Gateway, avec le JWT de `user-1` et l'appel gRPC en mTLS vers Inventory :

| Étape | Résultat |
|---|---|
| Création d'une commande (produit 1, quantité 1) : réservation du stock | 201, statut `PENDING_PAYMENT` |
| Le client 2 lit cette commande | 403 |
| Le client 2 essaie de l'annuler | 403 |
| `user-1` annule : libération du stock | 200, statut `CANCELLED` |

Captures : `docs/tests/lab9/zineb-jwt-gateway.png`, `zineb-jwt-direct.png`, `zineb-order-mtls.png` et `zineb-pytest.png`.

Remarque sur le test local du mTLS : les clés privées de l'équipe ne sont pas dans le dépôt (elles sont exclues par `.gitignore`). Pour ce test sur mon poste, j'ai généré une autorité de certification et des certificats de test (serveur Inventory, client Orders) avec les mêmes noms de fichiers, montés par un fichier Compose local non versionné. Les tests d'acceptation et de rejet des certificats faits avec les certificats de l'équipe sont ceux de Siham (`docs/lab9 salhi_siham/analysis.md`).

## Limites

- Le secret JWT est partagé entre les services (HS256). Une signature asymétrique (RS256 : Auth signe avec sa clé privée, les services vérifient avec la clé publique) éviterait de distribuer un secret capable de créer des tokens.
- Un token reste valable 24 h même après une déconnexion, puisqu'Orders ne contacte plus Auth.
- Une annulation demandée par un service (sans JWT) est refusée par Inventory, qui exige un JWT utilisateur. Dans l'application actuelle, seuls les clients et les administrateurs annulent des commandes.
