"""
Enregistre les 6 microservices dans le Service Registry de l'API Gateway.

LAB 5 - Probleme 2. Equivalent multiplateforme de register_all.ps1 : envoie un
POST /registry/register pour chaque service avec son adresse de depart, puis
affiche le contenu du registre (GET /registry/services).

La gateway doit etre demarree avant :
    cd gateway && python -m uvicorn main:app --port 8080

Usage :
    python register_all.py
    python register_all.py --only catalog-service --address http://localhost:9192
    python register_all.py --gateway http://localhost:8080

N'utilise que la bibliotheque standard : aucune dependance a installer.
"""

import argparse
import json
import sys
import urllib.error
import urllib.request

# Adresses de depart des 6 microservices. Elles ne sont pas lues par la
# gateway au demarrage : c'est ce script qui les lui transmet.
SERVICES = {
    "auth-service": "http://localhost:8081",
    "catalog-service": "http://localhost:8082",
    "inventory-service": "http://localhost:8083",
    "orders-service": "http://localhost:8084",
    "payments-service": "http://localhost:8085",
    "shipping-service": "http://localhost:8086",
}

TIMEOUT = 5


def call(url, method="GET", payload=None):
    """Appel HTTP minimal. Retourne (status, corps decode en JSON ou texte)."""
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read().decode("utf-8")
            status = response.status
    except urllib.error.HTTPError as exc:  # 4xx / 5xx : le corps nous interesse
        body = exc.read().decode("utf-8", errors="replace")
        status = exc.code
    except (urllib.error.URLError, OSError) as exc:
        raise ConnectionError(str(exc)) from exc

    try:
        return status, json.loads(body)
    except json.JSONDecodeError:
        return status, body


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gateway", default="http://localhost:8080", help="adresse de la gateway"
    )
    parser.add_argument("--only", help="n'enregistrer qu'un service (nom logique)")
    parser.add_argument(
        "--address", help="remplace l'adresse du service choisi avec --only"
    )
    args = parser.parse_args()

    gateway = args.gateway.rstrip("/")

    # Selection : tout, ou un seul service.
    if args.only:
        if args.only not in SERVICES and not args.address:
            print(f"Service inconnu : {args.only}", file=sys.stderr)
            print(f"Noms acceptes : {', '.join(SERVICES)}", file=sys.stderr)
            print("Pour un nouveau service, fournissez aussi --address.", file=sys.stderr)
            return 1
        targets = {args.only: args.address or SERVICES[args.only]}
    elif args.address:
        print("--address ne s'utilise qu'avec --only.", file=sys.stderr)
        return 1
    else:
        targets = dict(SERVICES)

    # La gateway repond-elle ?
    try:
        _, health = call(f"{gateway}/health")
        status = health.get("status") if isinstance(health, dict) else health
        print(f"Gateway joignable sur {gateway} (status : {status})")
    except ConnectionError as exc:
        print(f"Gateway injoignable sur {gateway} : {exc}", file=sys.stderr)
        print(
            "Demarrez-la d'abord : cd gateway && python -m uvicorn main:app --port 8080",
            file=sys.stderr,
        )
        return 1

    print("\n--- Enregistrement ---")
    failed = 0
    for name, address in targets.items():
        try:
            code, body = call(
                f"{gateway}/registry/register",
                method="POST",
                payload={"name": name, "address": address},
            )
            if code == 200:
                shown = body.get("address", address) if isinstance(body, dict) else address
                print(f"  OK    {name:<18} -> {shown}")
            else:
                failed += 1
                print(f"  ECHEC {name:<18} -> HTTP {code} : {body}")
        except ConnectionError as exc:
            failed += 1
            print(f"  ECHEC {name:<18} -> {exc}")

    # Verification : contenu du registre.
    print("\n--- GET /registry/services ---")
    try:
        _, registry = call(f"{gateway}/registry/services")
        print(json.dumps(registry, indent=2, ensure_ascii=False))
    except ConnectionError as exc:
        print(f"Lecture du registre impossible : {exc}", file=sys.stderr)
        return 1

    if failed:
        print(f"\n{failed} enregistrement(s) en echec.", file=sys.stderr)
        return 1
    print("\nTous les services demandes sont enregistres.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
