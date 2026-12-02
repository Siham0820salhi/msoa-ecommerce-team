# Hasnae EL MIR : frontend via la gateway, enregistrement et comparaison

Transcription des tests exécutés le 2026-12-02. Les commandes sont reproductibles
telles quelles ; les captures Postman et navigateur correspondantes sont dans ce
même dossier.

## Montage utilisé

| Composant | Port | Lancement |
|---|---|---|
| API Gateway | 8080 | `cd gateway ; python -m uvicorn main:app --port 8080` |
| Catalog | 8082 | `cd catalog ; python -m uvicorn main:app --port 8082` |
| Inventory | 8083 | `cd inventory ; python -m uvicorn main:app --port 8083` |
| Frontend (Vite) | 5173 | `npm run dev` |

---

## 1. Enregistrement des 6 services (`gateway/register_all.ps1`)

Le script envoie un `POST /registry/register` par service, puis relit le registre
pour vérifier. Aucune adresse n'est codée dans la gateway : c'est le script qui
les lui transmet.

```
PS> .\gateway\register_all.ps1

Gateway joignable sur http://localhost:8080 (status : UP)

--- Enregistrement ---
  OK    auth-service       -> http://localhost:8081
  OK    catalog-service    -> http://localhost:8082
  OK    inventory-service  -> http://localhost:8083
  OK    orders-service     -> http://localhost:8084
  OK    payments-service   -> http://localhost:8085
  OK    shipping-service   -> http://localhost:8086

--- GET /registry/services ---
{
    "services":  {
                     "auth-service":  "http://localhost:8081",
                     "catalog-service":  "http://localhost:8082",
                     "inventory-service":  "http://localhost:8083",
                     "orders-service":  "http://localhost:8084",
                     "payments-service":  "http://localhost:8085",
                     "shipping-service":  "http://localhost:8086"
                 }
}

Tous les services demandes sont enregistres.
```

Mise à jour d'une seule adresse (sert à la relocation, Problème 2 Q5d) :

```
PS> .\gateway\register_all.ps1 -Only catalog-service -Address http://localhost:9192

--- Enregistrement ---
  OK    catalog-service    -> http://localhost:9192

--- GET /registry/services ---
{
    "services":  {
                     ...
                     "catalog-service":  "http://localhost:9192",
                     ...
                 }
}
```

Équivalent multiplateforme, sans dépendance : `python gateway/register_all.py`
(mêmes options, en `--only` / `--address`).

---

## 2. Comparaison direct contre gateway (Problème 1, Q5e)

Même requête envoyée deux fois : d'abord au microservice, puis à la gateway. Le
verdict compare le **code de statut** et le **body octet par octet**.

| Test | Direct | Gateway | Statut | Body |
|---|---|---|---|---|
| Catalog, liste des produits | `8082/products` | `8080/products` | 200 = 200 | identique |
| Catalog, un produit | `8082/products/1` | `8080/products/1` | 200 = 200 | identique |
| Catalog, produit inexistant | `8082/products/9999` | `8080/products/9999` | 404 = 404 | identique |
| Catalog v2, autre contrat | `8082/v2/products/1` | `8080/v2/products/1` | 200 = 200 | identique |
| Inventory, stock | `8083/api/inventory/1` | `8080/api/inventory/1` | 200 = 200 | identique |
| Inventory, POST avec body | `8083/api/inventory/check` | `8080/api/inventory/check` | 200 = 200 | identique |

Transcription brute :

```
[Catalog - liste des produits]
  GET direct  : http://localhost:8082/products
    -> HTTP 200  [{"id":1,"name":"Lenovo ThinkPad E14","category":"Laptops","price":8499.0,...
  GET gateway : http://localhost:8080/products
    -> HTTP 200  [{"id":1,"name":"Lenovo ThinkPad E14","category":"Laptops","price":8499.0,...
  VERDICT : statut et body IDENTIQUES

[Catalog - un produit]
  GET direct  : http://localhost:8082/products/1
    -> HTTP 200  {"id":1,"name":"Lenovo ThinkPad E14","category":"Laptops","price":8499.0,...
  GET gateway : http://localhost:8080/products/1
    -> HTTP 200  {"id":1,"name":"Lenovo ThinkPad E14","category":"Laptops","price":8499.0,...
  VERDICT : statut et body IDENTIQUES

[Catalog - produit inexistant (404 transmis)]
  GET direct  : http://localhost:8082/products/9999
    -> HTTP 404  {"message":"Product not found"}
  GET gateway : http://localhost:8080/products/9999
    -> HTTP 404  {"message":"Product not found"}
  VERDICT : statut et body IDENTIQUES

[Catalog v2 - contrat de version differente]
  GET direct  : http://localhost:8082/v2/products/1
    -> HTTP 200  {"id":1,...,"price":{"amount":8499.0,"currency":...
  GET gateway : http://localhost:8080/v2/products/1
    -> HTTP 200  {"id":1,...,"price":{"amount":8499.0,"currency":...
  VERDICT : statut et body IDENTIQUES

[Inventory - stock d'un produit]
  GET direct  : http://localhost:8083/api/inventory/1
    -> HTTP 200  {"productId":1,"stock":12}
  GET gateway : http://localhost:8080/api/inventory/1
    -> HTTP 200  {"productId":1,"stock":12}
  VERDICT : statut et body IDENTIQUES

[Inventory - POST avec body]
  POST direct  : http://localhost:8083/api/inventory/check
    -> HTTP 200  {"available":true}
  POST gateway : http://localhost:8080/api/inventory/check
    -> HTTP 200  {"available":true}
  VERDICT : statut et body IDENTIQUES
```

Conclusion : la gateway est transparente. Le préfixe d'URL, la méthode, le body
et le code de statut du service sont conservés, y compris pour les erreurs. Le
contrat REST des microservices n'est pas modifié.

---

## 3. Frontend à travers la gateway

`src/config/backend.js` ne contient plus qu'une seule adresse :

```js
const GATEWAY_URL = "http://localhost:8080";

const API_URLS = {
  AUTH: GATEWAY_URL,
  CATALOG: GATEWAY_URL,
  INVENTORY: GATEWAY_URL,
  ORDERS: GATEWAY_URL,
  PAYMENTS: GATEWAY_URL,
  SHIPPING: GATEWAY_URL,
};
```

`BACKEND_MODE.CATALOG` passe de `mock` à `rest` pour que la page Products
interroge réellement la plateforme. **Aucun composant React n'a été modifié** :
les services (`catalogService.js`, etc.) lisaient déjà leur adresse depuis
`API_URLS`.

Ce fichier reste **local et non commité** : chaque membre garde sa propre
configuration (mock ou rest selon les services qu'il fait tourner).

CORS : c'est la gateway qui l'autorise désormais, pour l'origine du frontend.

```
OPTIONS http://localhost:8080/products
  Origin: http://localhost:5173
-> HTTP 200
   access-control-allow-origin: http://localhost:5173
   access-control-allow-methods: DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT

GET http://localhost:8080/products
  Origin: http://localhost:5173
-> HTTP 200
   content-type: application/json
   access-control-allow-origin: http://localhost:5173
```

Le module servi par Vite au navigateur contient bien l'adresse de la gateway :

```
GET http://localhost:5173/src/config/backend.js
-> const GATEWAY_URL = "http://localhost:8080";
   CATALOG: GATEWAY_URL,
```

Résultat attendu dans le navigateur : la page Products affiche les produits du
Catalog, et l'onglet Réseau des outils de développement ne montre qu'une seule
adresse appelée, `localhost:8080`. Capture : voir le tableau du README.

---

## 4. Remarque sur la relocation (Problème 2, Partie III)

Testé le 2026-12-02 : après `register_all.ps1 -Only catalog-service -Address
http://localhost:9192`, le registre contient bien la nouvelle adresse
(`GET /registry/services` le confirme), mais `GET http://localhost:8080/products`
répond `503 Service unavailable: catalog-service`.

Raison : `resolve()` dans `gateway/main.py` lit encore le dictionnaire
`STATIC_ADDRESSES` au lieu du registre. La résolution dynamique est la partie de
Zineb (Problème 2, Q5a), encore à faire. Le script d'enregistrement est prêt et
l'option `-Only` / `-Address` couvre déjà le scénario de relocation : la
démonstration passera dès que `resolve()` consultera le registre.
