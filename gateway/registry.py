"""Service Registry en mémoire (LAB 5 - Problème 2, Q4).

Associe un nom logique de microservice (ex. 'catalog-service')
à son adresse réseau (ex. 'http://localhost:8082').
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter(prefix="/registry", tags=["Service Registry"])

# Dictionnaire en mémoire : nom logique -> adresse réseau
SERVICES: dict[str, str] = {}


class RegisterRequest(BaseModel):
    name: str | None = None
    address: str | None = None


def resolve(name: str) -> str | None:
    """Retourne l'adresse du service, ou None s'il est inconnu."""
    return SERVICES.get(name)


@router.post("/register")
def register_service(payload: RegisterRequest):
    name = (payload.name or "").strip()
    address = (payload.address or "").strip().rstrip("/")

    if not name or not address:
        return JSONResponse(
            status_code=400,
            content={"message": "Both 'name' and 'address' are required"},
        )

    SERVICES[name] = address
    return {
        "message": f"Service '{name}' registered successfully",
        "name": name,
        "address": address,
    }


@router.get("/services")
def list_services():
    return {"services": dict(SERVICES)}