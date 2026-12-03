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

Captures disponibles (journaux des services pendant la campagne de tests) :

| Test | Capture | Résultat |
|---|---|---|
| Enregistrement et routage, vus par la gateway | `hassnaa-gateway-log-registry-routing.png` | 6 × `POST /registry/register` 200, `GET /registry/services` 200, puis `GET /products` et `GET /api/inventory/1` routés en 200 |
| Catalog : requête directe puis via la gateway | `hassnaa-catalog-log-direct-vs-gateway.png` | deux `GET /products` 200 : l'appel direct et celui transmis par la gateway |
| Inventory : requête directe puis via la gateway | `hassnaa-inventory-log-direct-vs-gateway.png` | deux `GET /api/inventory/1` 200 : l'appel direct et celui transmis par la gateway |
| Trafic du navigateur vu par la gateway | `hassnaa-gateway-log-frontend-traffic.png` | `OPTIONS /products` (contrôle préalable CORS) puis `GET /products` 200, émis par le navigateur : le frontend passe bien par le port 8080 |

Ces trois journaux montrent le même scénario vu côté serveur : chaque microservice reçoit exactement la même requête, qu'elle vienne du client ou de la gateway.

Preuves côté client : [`hassnaa-preuves-client.txt`](hassnaa-preuves-client.txt) contient la sortie brute et non retouchée des appels, en-têtes compris, pour chaque paire direct / gateway. On y voit que la gateway conserve non seulement le statut et le corps, mais aussi les en-têtes applicatifs du Catalog (`deprecation`, `link`) et les erreurs `404`.

Transcription commentée et commandes de reproduction : [`hassnaa-comparaison.md`](hassnaa-comparaison.md).

Captures Postman et navigateur restant à ajouter : page Products affichée via la gateway et onglet Réseau montrant `localhost:8080` comme seule adresse appelée.

Comparaisons vérifiées statut + body octet par octet (6 cas, tous identiques) : liste des produits, un produit, produit inexistant (404 transmis), Catalog v2, stock Inventory, POST avec body.

`src/config/backend.js` **n'est pas commité** : il reste local à chaque membre, qui choisit ses modes `mock` / `rest` selon les services qu'il fait tourner.