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

Réalisé : la gateway résout les adresses par nom logique via le registre, `503` si le service n'est pas enregistré, relocation de Catalog sur le port 9192.

| Test | Capture | Résultat |
|---|---|---|
| à compléter par Zineb | | |

Captures attendues : `GET /products` avec Catalog non enregistré (`503`), après enregistrement sur 8082 (`200`), après relocation sur 9192 et nouvel enregistrement (`200`, sans modifier la gateway ni le frontend).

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