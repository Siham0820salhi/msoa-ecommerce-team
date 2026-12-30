
import logging

from psycopg.types.json import Jsonb
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from inventory.database import get_conn
from inventory.events import publish
from fastapi import Depends
from inventory.security import require_roles, require_scopes

log = logging.getLogger("inventory")

app = FastAPI(title="Inventory Service", version="2.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Models ----------
class Item(BaseModel):
    productId: int
    quantity: int = Field(gt=0)


class StockUpdateRequest(BaseModel):
    quantity: int = Field(ge=0)

class ItemsRequest(BaseModel):
    items: list[Item] = Field(min_length=1)
    reservation_id: str | None = Field(default=None, min_length=1)


# ---------- Errors ----------
class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError):
    return JSONResponse(
        status_code=exc.status,
        content={"message": exc.message},
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={
            "message": "Invalid request: productId and quantity > 0 required"
        },
    )


# ---------- Utilities ----------
def merge_items(items: list[Item]) -> dict[int, int]:
    """Merge duplicate product IDs."""
    merged: dict[int, int] = {}

    for item in items:
        merged[item.productId] = (
            merged.get(item.productId, 0) + item.quantity
        )

    return merged


def event_items(wanted: dict[int, int]) -> list[dict]:
    """Convert stock operations into an event payload."""
    return [
        {"productId": pid, "quantity": qty}
        for pid, qty in wanted.items()
    ]


# ---------- Endpoints ----------
@app.get("/health")
def health():
    return {"service": "inventory", "status": "UP"}


@app.get("/api/inventory/{product_id}")
def get_stock(product_id: int):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT quantity FROM stock WHERE product_id = %s",
            (product_id,),
        ).fetchone()

    if row is None:
        raise ApiError(404, f"Unknown product: {product_id}")

    return {"productId": product_id, "stock": row["quantity"]}


@app.post("/api/inventory/check")
def check(req: ItemsRequest):
    wanted = merge_items(req.items)

    with get_conn() as conn:
        for pid, qty in wanted.items():
            row = conn.execute(
                "SELECT quantity FROM stock WHERE product_id = %s",
                (pid,),
            ).fetchone()

            if row is None or row["quantity"] < qty:
                return {"available": False}

    return {"available": True}



@app.get("/api/inventory/partner/{product_id}")
def partner_get_stock(
    product_id: int,
    caller: dict = Depends(require_scopes("inventory:read")),
):
    """Read stock for the external inventory partner."""

    with get_conn() as conn:
        row = conn.execute(
            "SELECT quantity FROM stock WHERE product_id = %s",
            (product_id,),
        ).fetchone()

    if row is None:
        raise ApiError(404, f"Unknown product: {product_id}")

    return {
        "productId": product_id,
        "stock": row["quantity"],
        "client_id": caller["client_id"],
    }

@app.put("/api/inventory/partner/{product_id}")
def partner_update_stock(
    product_id: int,
    req: StockUpdateRequest,
    caller: dict = Depends(require_scopes("inventory:write")),
):
    """Update stock quantity for the external inventory partner."""

    with get_conn() as conn:
        row = conn.execute(
            """
            UPDATE stock
            SET quantity = %s, updated_at = now()
            WHERE product_id = %s
            RETURNING quantity
            """,
            (req.quantity, product_id),
        ).fetchone()

    if row is None:
        raise ApiError(404, f"Unknown product: {product_id}")

    return {
        "success": True,
        "productId": product_id,
        "stock": row["quantity"],
        "client_id": caller["client_id"],
    }

@app.post("/api/inventory/reserve")
def reserve(
    req: ItemsRequest,
    caller: dict = Depends(require_roles("ADMIN", "SERVICE")),
):
    """Atomic and idempotent stock reservation."""
    wanted = merge_items(req.items)
    reservation_id = req.reservation_id

    with get_conn() as conn:
        if reservation_id:
            inserted = conn.execute(
                """
                INSERT INTO reservations (reservation_id, items, status)
                VALUES (%s, %s, 'RESERVED')
                ON CONFLICT (reservation_id) DO NOTHING
                RETURNING reservation_id
                """,
                (
                    reservation_id,
                    Jsonb({str(pid): qty for pid, qty in wanted.items()}),
                ),
            ).fetchone()

            if inserted is None:
                existing = conn.execute(
                    """
                    SELECT items, status
                    FROM reservations
                    WHERE reservation_id = %s
                    FOR UPDATE
                    """,
                    (reservation_id,),
                ).fetchone()

                stored = {
                    int(pid): int(qty)
                    for pid, qty in existing["items"].items()
                }

                if stored != wanted:
                    raise ApiError(
                        409, "Reservation ID already used with different items"
                    )

                if existing["status"] == "RELEASED":
                    raise ApiError(
                        409, "Reservation was already released"
                    )

                return {"success": True, "message": "Already reserved"}

        # Lock and validate all products before updating any stock.
        for pid in sorted(wanted):
            row = conn.execute(
                """
                SELECT quantity FROM stock
                WHERE product_id = %s
                FOR UPDATE
                """,
                (pid,),
            ).fetchone()

            if row is None:
                raise ApiError(404, f"Unknown product: {pid}")

            if row["quantity"] < wanted[pid]:
                raise ApiError(
                    409,
                    f"Insufficient stock for product {pid} "
                    f"(requested {wanted[pid]}, available {row['quantity']})",
                )

        for pid, qty in wanted.items():
            conn.execute(
                """
                UPDATE stock
                SET quantity = quantity - %s, updated_at = now()
                WHERE product_id = %s
                """,
                (qty, pid),
            )

    payload = {"items": event_items(wanted)}
    if reservation_id:
        payload["reservationId"] = reservation_id

    publish(
        event_type="StockReserved",
        key=reservation_id or "inventory",
        payload=payload,
    )

    return {"success": True}


@app.post("/api/inventory/release")
def release(
    req: ItemsRequest,
    caller: dict = Depends(require_roles("ADMIN", "SERVICE")),
):
    """Atomic and idempotent stock compensation."""
    wanted = merge_items(req.items)
    reservation_id = req.reservation_id

    with get_conn() as conn:
        if reservation_id:
            reservation = conn.execute(
                """
                SELECT items, status
                FROM reservations
                WHERE reservation_id = %s
                FOR UPDATE
                """,
                (reservation_id,),
            ).fetchone()

            if reservation is None:
                raise ApiError(404, "Unknown reservation")

            stored = {
                int(pid): int(qty)
                for pid, qty in reservation["items"].items()
            }

            if stored != wanted:
                raise ApiError(
                    409, "Reservation ID does not match the requested items"
                )

            if reservation["status"] == "RELEASED":
                return {"success": True, "message": "Already released"}

        # Lock and validate every product before restoring stock.
        for pid in sorted(wanted):
            row = conn.execute(
                """
                SELECT quantity FROM stock
                WHERE product_id = %s
                FOR UPDATE
                """,
                (pid,),
            ).fetchone()

            if row is None:
                raise ApiError(404, f"Unknown product: {pid}")

        for pid, qty in wanted.items():
            conn.execute(
                """
                UPDATE stock
                SET quantity = quantity + %s, updated_at = now()
                WHERE product_id = %s
                """,
                (qty, pid),
            )

        if reservation_id:
            conn.execute(
                """
                UPDATE reservations
                SET status = 'RELEASED', updated_at = now()
                WHERE reservation_id = %s
                """,
                (reservation_id,),
            )

    payload = {"items": event_items(wanted)}
    if reservation_id:
        payload["reservationId"] = reservation_id

    publish(
        event_type="StockReleased",
        key=reservation_id or "inventory",
        payload=payload,
    )

    return {"success": True}

