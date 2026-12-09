"""Service Registry en mémoire (LAB 5 - Problème 2, Q4).

Associe un nom logique de microservice (ex. 'catalog-service')
à son adresse réseau (ex. 'http://localhost:8082').

LAB 6 : le registre étant en mémoire, il est vide après chaque démarrage.
Si la variable d'environnement REGISTRY_FILE désigne un fichier JSON, le
registre est pré-rempli avec son contenu au lancement de la gateway.
Sans cette variable, rien ne change : le registre démarre vide (LAB 5).
"""
import json
import logging
import os

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter(prefix="/registry", tags=["Service Registry"])

logger = logging.getLogger("gateway.registry")

# Dictionnaire en mémoire : nom logique -> adresse réseau
SERVICES: dict[str, str] = {}


class RegisterRequest(BaseModel):
    name: str | None = None
    address: str | None = None


def load_registry_file(path: str | None = None) -> int:
    """Pré-remplit le registre depuis un fichier JSON. Retourne le nombre de services chargés.

    Format accepté : {"services": {"nom": "adresse", ...}} ou {"nom": "adresse", ...}.
    Un fichier absent ou invalide n'empêche pas la gateway de démarrer.
    """
    path = (path or os.getenv("REGISTRY_FILE", "")).strip()
    if not path:
        return 0
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        logger.warning("Registry file %s not loaded: %s", path, exc)
        return 0

    services = data.get("services", data) if isinstance(data, dict) else {}
    loaded = 0
    for name, address in services.items():
        if isinstance(name, str) and isinstance(address, str) and name.strip() and address.strip():
            SERVICES[name.strip()] = address.strip().rstrip("/")
            loaded += 1
    logger.info("Registry pre-filled with %d service(s) from %s", loaded, path)
    return loaded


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


# Exécuté une fois, à l'import du module, donc à chaque démarrage de la gateway.
load_registry_file()
