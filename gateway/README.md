# API Gateway

Point d'entrée unique de la plateforme MSOA (port **8080**). Reverse proxy : aucune logique métier.

## Lancement
```bash
cd gateway
pip install -r requirements.txt
python -m uvicorn main:app --port 8080 --reload
```

## Routage

| Préfixe | Service | Port |
|---|---|---|
| `/api/auth` | auth-service | 8081 |
| `/products`, `/v2/products` | catalog-service | 8082 |
| `/api/inventory` | inventory-service | 8083 |
| `/api/orders` | orders-service | 8084 |
| `/api/payments` | payments-service | 8085 |
| `/api/shipments` | shipping-service | 8086 |

Les ports ci-dessus sont les adresses de départ. Ils ne sont plus écrits dans la gateway : elle résout chaque nom logique dans le registre avant chaque requête (routage dynamique). Un service doit donc être enregistré avant de recevoir des requêtes.

La gateway conserve la méthode, le body, les paramètres d'URL et les headers, et renvoie le statut et le body du service. Service non enregistré : `503` (`Service not registered: <nom>`). Service enregistré mais injoignable : `503` (`Service unavailable: <nom>`). Route inconnue : `404`.
Format d'erreur : `{ "message": "..." }`.

## Service Registry

| Méthode | Endpoint | Description |
|---|---|---|
| POST | `/registry/register` | Enregistre un service (`{"name": "catalog-service", "address": "http://localhost:8082"}`) |
| GET | `/registry/services` | Retourne tous les services enregistrés et leurs adresses |

### Enregistrement des 6 services

Le registre est **en mémoire** : il est vide à chaque démarrage de la gateway. Ce script enregistre les 6 services puis relit le registre pour vérifier.

```powershell
.\register_all.ps1                 # les 6 services sur leurs ports de départ
```

```bash
python register_all.py             # équivalent multiplateforme, sans dépendance
```

Mettre à jour une seule adresse, par exemple après la relocation du Catalog sur le port 9192 :

```powershell
.\register_all.ps1 -Only catalog-service -Address http://localhost:9192
```

```bash
python register_all.py --only catalog-service --address http://localhost:9192
```

Options : `-GatewayUrl` / `--gateway` pour viser une autre gateway que `http://localhost:8080`. Le script échoue proprement si la gateway n'est pas démarrée.

## Frontend

Le frontend n'utilise plus qu'une seule adresse. Dans `src/config/backend.js`, tous les `API_URLS` pointent vers `http://localhost:8080`. Ce fichier n'est pas commité : il reste local à chaque membre. Aucun composant React n'a été modifié.