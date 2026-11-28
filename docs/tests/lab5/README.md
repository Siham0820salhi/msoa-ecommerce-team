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

Réalisé : `API_URLS` du frontend pointant vers `http://localhost:8080`, script d'enregistrement des services, comparaison direct contre gateway.

| Test | Capture | Résultat |
|---|---|---|
| à compléter par Hassnaa | | |

Captures attendues : page Products affichée via la gateway, comparaison d'au moins deux services (direct contre gateway), script d'enregistrement.