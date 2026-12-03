"""API Gateway : point d'entrée unique de la plateforme (port 8080).

Rôle : routage uniquement (reverse proxy). Aucune logique métier ici.
Version 2 (LAB 5, Problème 2) : les adresses ne sont plus dans le code.
La gateway résout chaque nom logique dans le registre avant chaque requête.
"""
import httpx
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from registry import resolve as registry_resolve
from registry import router as registry_router

app = FastAPI(title="API Gateway", version="1.0.0")

# Le navigateur parle à la gateway : c'est elle qui gère le CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Règles de routage : préfixe d'URL -> nom logique du service ---
ROUTES = [
    ("/api/auth", "auth-service"),
    ("/products", "catalog-service"),
    ("/v2/products", "catalog-service"),
    ("/api/inventory", "inventory-service"),
    ("/api/orders", "orders-service"),
    ("/api/payments", "payments-service"),
    ("/api/shipments", "shipping-service"),
]

# --- Aucune adresse ici : elles viennent du registre (gateway/registry.py) ---
# Un service doit être enregistré via POST /registry/register
# (ou gateway/register_all.py) avant de recevoir des requêtes.

# En-têtes qu'on ne recopie pas (propres à une connexion, ou gérés ailleurs)
SKIP_REQUEST_HEADERS = {"host", "content-length", "connection"}
SKIP_RESPONSE_HEADERS = {
    "content-length", "transfer-encoding", "connection", "content-encoding",
}

client = httpx.AsyncClient(timeout=10.0)


def find_service(path: str):
    """Retourne le nom logique du service pour ce chemin, ou None."""
    for prefix, service in ROUTES:
        if path == prefix or path.startswith(prefix + "/") or path.startswith(prefix + "?"):
            return service
    return None


def resolve(service_name: str):
    """Résolution dynamique : interroge le registre à chaque requête.

    Retourne l'adresse actuelle du service, ou None s'il n'est pas enregistré.
    Aucune mise en cache : une nouvelle adresse est prise en compte dès la
    requête suivante, sans redémarrer la gateway.
    """
    return registry_resolve(service_name)


@app.get("/health")
def health():
    return {"service": "gateway", "status": "UP"}

app.include_router(registry_router)


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
)
async def proxy(path: str, request: Request):
    full_path = "/" + path
    service = find_service(full_path)
    if service is None:
        return JSONResponse(status_code=404, content={"message": f"No route for {full_path}"})

    address = resolve(service)
    if address is None:
        return JSONResponse(
            status_code=503, content={"message": f"Service not registered: {service}"}
        )

    url = address + full_path
    if request.url.query:
        url += "?" + request.url.query

    headers = {
        k: v for k, v in request.headers.items() if k.lower() not in SKIP_REQUEST_HEADERS
    }
    body = await request.body()

    try:
        upstream = await client.request(
            request.method, url, headers=headers, content=body
        )
    except httpx.ConnectError:
        return JSONResponse(
            status_code=503, content={"message": f"Service unavailable: {service}"}
        )
    except httpx.TimeoutException:
        return JSONResponse(
            status_code=504, content={"message": f"Timeout from {service}"}
        )

    response_headers = {
        k: v
        for k, v in upstream.headers.items()
        if k.lower() not in SKIP_RESPONSE_HEADERS and not k.lower().startswith("access-control-")
    }
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=response_headers,
        media_type=upstream.headers.get("content-type"),
    )