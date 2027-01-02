"""API Gateway : point d'entrée unique de la plateforme (port 8080).

Rôle : routage uniquement (reverse proxy) + Sécurisation JWT (LAB 9, Problème 2).
Version 3 (LAB 9) : validation des tokens JWT à la frontière et contrôle RBAC.
Résolution dynamique des adresses via le registre (gateway/registry.py).
"""
import os
import httpx
import jwt
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from registry import resolve as registry_resolve
from registry import router as registry_router

app = FastAPI(title="API Gateway (Secured)", version="3.0.0")

# Le navigateur parle à la gateway : c'est elle qui gère le CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration de la clé secrète pour vérifier les tokens émis par Auth Service
JWT_SECRET = os.getenv("JWT_SECRET", "msoa-ecommerce-auth-secret-key-2026")
JWT_ALGORITHM = "HS256"

# --- Règles de routage : préfixe d'URL -> nom logique du service ---
ROUTES = [
    ("/api/auth", "auth-service"),
    ("/products", "catalog-service"),
    ("/v2/products", "catalog-service"),
    ("/api/inventory", "inventory-service"),
    ("/api/orders", "orders-service"),
    ("/api/payments", "payments-service"),
    ("/api/shipments", "shipping-service"),
    ("/api/analytics", "analytics-service"),
]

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
    """Résolution dynamique : interroge le registre à chaque requête."""
    return registry_resolve(service_name)


def is_public_route(path: str, method: str) -> bool:
    """Détermine si une route est publique ou exige une authentification JWT."""
    # Endpoints d'infrastructure
    if path.startswith("/health") or path.startswith("/registry") or path.startswith("/docs") or path.startswith("/openapi.json"):
        return True
    # Inscription et connexion sont ouvertes à tous
    if path in ("/api/auth/login", "/api/auth/register"):
        return True
    # La consultation du catalogue en lecture seule est publique
    if (path.startswith("/products") or path.startswith("/v2/products")) and method == "GET":
        return True
    return False


@app.get("/health")
def health():
    return {"service": "gateway", "status": "UP", "security": "JWT-enabled"}


app.include_router(registry_router)


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
)
async def proxy(path: str, request: Request):
    full_path = "/" + path

    # =========================================================================
    # 1. SÉCURITÉ JWT & RBAC (LAB 9 - Problème 2)
    # =========================================================================
    user_info = None
    if not is_public_route(full_path, request.method):
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"message": "Authorization token required"}
            )
        
        token = auth_header.replace("Bearer ", "").strip()
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            user_info = payload
        except jwt.ExpiredSignatureError:
            return JSONResponse(status_code=401, content={"message": "Token has expired"})
        except jwt.PyJWTError:
            return JSONResponse(status_code=401, content={"message": "Invalid token"})

        # Contrôle d'accès RBAC (Question 4.a) :
        # Seul un administrateur peut modifier le catalogue (prix, produits)
        if (full_path.startswith("/products") or full_path.startswith("/v2/products")) and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if user_info.get("role") != "ADMIN":
                return JSONResponse(
                    status_code=403,
                    content={"message": "Admin privileges required"}
                )

    # =========================================================================
    # 2. ROUTAGE ET RÉSOLUTON DYNAMIQUE
    # =========================================================================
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

    # Propagation de l'identité vérifiée aux microservices aval
    if user_info:
        headers["X-User-Id"] = str(user_info.get("sub", ""))
        headers["X-User-Role"] = str(user_info.get("role", ""))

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