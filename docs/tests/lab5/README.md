# Preuves de tests : LAB 5 (API Gateway et Service Discovery)

Équipe : SALHI Siham, ESSADIKI Ibtissam, ABRABRI Zineb, EL MIR Hasnae

Toutes les images de ce dossier sont des captures Postman ou du navigateur.

| Membre | Partie testée | Section |
|---|---|---|
| SALHI Siham | API Gateway : routage statique et transparence HTTP | [Voir](#siham-salhi-api-gateway-routage-statique) |
| ESSADIKI Ibtissam | Registre de services (enregistrement et consultation) | [Voir](#ibtissam-essadiki-registre-de-services) |
| ABRABRI Zineb | Routage dynamique et relocation d'un service | [Voir](#zineb-abrabri-routage-dynamique-et-relocation) |
| EL MIR Hasnae | Frontend via la gateway et comparaison | [Voir](#hassnaa-elmir-frontend-via-la-gateway) |

Convention de nommage : chaque membre préfixe ses images avec son prénom pour les nouvelles captures (`ibtissam-...`, `zineb-...`, `hassnaa-...`).

---

## Siham SALHI : API Gateway, routage statique

Réalisé : gateway de base (`gateway/main.py`, port 8080), reverse proxy avec règles de routage par préfixe, transparence HTTP (méthode, body, query, headers, statut et body de la réponse).

| Test | Capture | Résultat |
|---|---|---|
| Gateway en ligne | `gateway-health.png` | 200 |
| Catalog via la gateway | `gateway-catalog-via-gateway.png` | 200, identique à l'appel direct |
| Catalog en direct (comparaison) | `gateway-catalog-direct.png` | 200 |
| Catalog v2 via la gateway | `gateway-catalog-v2.png` | 200, `price` en objet |
| Erreur du service transmise | `gateway-catalog-404.png` | 404, `{"message":"Product not found"}` |
| Inventory via la gateway | `gateway-inventory-via-gateway.png` | 200 |
| Inventory en direct (comparaison) | `gateway-inventory-direct.png` | 200 |
| POST avec body via la gateway | `gateway-inventory-check-post.png` | 200, `available: true` |
| Login via la gateway | `gateway-login-200.png` | 200, `user` et `token` |
| Header `Authorization` transmis | `gateway-orders-with-token.png` | 200 |
| Service arrêté | `gateway-orders-503.png` | 503, `Service unavailable: orders-service` |
| Route inconnue | `gateway-no-route-404.png` | 404, `No route for /inconnu` |

---

## Ibtissam ESSADIKI : registre de services

Réalisé : `gateway/registry.py`, endpoints `POST /registry/register` et `GET /registry/services`, registre en mémoire.

| Test | Capture | Résultat |
|---|---|---|
| Enregistrement de `catalog-service` (POST) | `ibtissam-registry-register-200.png` | 200, `Service 'catalog-service' registered successfully` |
| Consultation des services enregistrés (GET) | `ibtissam-registry-services-200.png` | 200, `catalog-service` listé avec `http://localhost:8082` |
| Enregistrement invalide (champ manquant) | `ibtissam-registry-register-400.png` | 400, `{"message": "Both 'name' and 'address' are required"}` |

---

## Zineb ABRABRI : routage dynamique et relocation

Réalisé : `resolve()` dans `gateway/main.py` interroge le registre (`gateway/registry.py`) avant chaque requête, à la place du dictionnaire d'adresses statiques, qui a été supprimé. Service non enregistré : `503`. Relocation de Catalog du port 8082 vers le port 9192 sans modifier ni redémarrer la gateway, et sans toucher au frontend.

Les tests se font dans cet ordre, sur une gateway qui vient de démarrer (registre vide). Toutes les requêtes passent par `http://localhost:8080`.

| # | Test | Capture | Résultat |
|---|---|---|---|
| 1 | Registre vide au démarrage : `GET /registry/services` | `zineb-registry-empty.png` | 200, `{"services":{}}` |
| 2 | Catalog non enregistré : `GET /products` | `zineb-products-503-not-registered.png` | 503, `{"message":"Service not registered: catalog-service"}` |
| 3 | Enregistrement de Catalog sur 8082 : `POST /registry/register` | `zineb-register-catalog-8082.png` | 200, `address: http://localhost:8082` |
| 4 | Catalog enregistré : `GET /products` | `zineb-products-200-8082.png` | 200, liste des produits |
| 5 | Catalog relancé sur 9192, registre pas encore mis à jour : `GET /products` | `zineb-products-503-stale-address.png` | 503, `{"message":"Service unavailable: catalog-service"}` |
| 6 | Nouvel enregistrement sur 9192 : `POST /registry/register` | `zineb-register-catalog-9192.png` | 200, `address: http://localhost:9192` |
| 7 | Registre à jour : `GET /registry/services` | `zineb-registry-services-9192.png` | 200, `catalog-service` sur `http://localhost:9192` |
| 8 | Après relocation : `GET /products` | `zineb-products-200-9192.png` | 200, même liste qu'au test 4, gateway non redémarrée |

Deux `503` différents : `Service not registered` quand le nom logique est absent du registre (test 2), `Service unavailable` quand l'adresse enregistrée ne répond plus (test 5). Le test 5 montre la limite notée dans l'analyse : sans contrôle de santé, une adresse périmée reste en place jusqu'au nouvel enregistrement.

Conséquence pour l'équipe : la gateway ne connaît plus aucune adresse au démarrage. Il faut lancer `python register_all.py` (ou `register_all.ps1`) après chaque démarrage de la gateway.

---

## Hasnae EL MIR : frontend via la gateway

Réalisé : `API_URLS` du frontend pointant vers `http://localhost:8080`, script d'enregistrement des services (`gateway/register_all.ps1` et `register_all.py`), comparaison direct contre gateway.

Transcription complète et reproductible des tests : [`hassnaa-comparaison.md`](hassnaa-comparaison.md).

| Test | Capture | Résultat |
|---|---|---|
| Enregistrement des 6 services (script) | `hassnaa-register-all.png` | 6 × 200, puis les 6 adresses dans `GET /registry/services` |
| Mise à jour d'une seule adresse (`-Only`) | `hassnaa-register-only-9192.png` | 200, `catalog-service -> http://localhost:9192` |
| Catalog : direct contre gateway | `hassnaa-compare-catalog.png` | 200 = 200, body identique |
| Inventory : direct contre gateway | `hassnaa-compare-inventory.png` | 200 = 200, body identique |
| Page Products via la gateway | `hassnaa-frontend-products.png` | produits affichés, `BACKEND_MODE.CATALOG = "rest"` |
| Onglet Réseau du navigateur | `hassnaa-frontend-network.png` | une seule adresse appelée : `localhost:8080` |

Comparaisons vérifiées statut + body octet par octet (6 cas, tous identiques) : liste des produits, un produit, produit inexistant (404 transmis), Catalog v2, stock Inventory, POST avec body.

`src/config/backend.js` **n'est pas commité** : il reste local à chaque membre, qui choisit ses modes `mock` / `rest` selon les services qu'il fait tourner.