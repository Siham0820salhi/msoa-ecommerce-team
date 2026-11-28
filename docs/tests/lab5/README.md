# Preuves de tests : LAB 5 (API Gateway)

Toutes les requêtes passent par la gateway (`http://localhost:8080`), comparées aux appels directs aux services.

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
| Header Authorization transmis | `gateway-orders-with-token.png` | 200 |
| Service arrêté | `gateway-orders-503.png` | 503, `Service unavailable: orders-service` |
| Route inconnue | `gateway-no-route-404.png` | 404, `No route for /inconnu` |