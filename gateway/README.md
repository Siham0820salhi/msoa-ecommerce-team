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

La gateway conserve la méthode, le body, les paramètres d'URL et les headers, et renvoie le statut et le body du service. Service injoignable : `503`. Route inconnue : `404`.
Format d'erreur : `{ "message": "..." }`.

## Service Registry

| Méthode | Endpoint | Description |
|---|---|---|
| POST | `/registry/register` | Enregistre un service (`{"name": "catalog-service", "address": "http://localhost:8082"}`) |
| GET | `/registry/services` | Retourne tous les services enregistrés et leurs adresses |