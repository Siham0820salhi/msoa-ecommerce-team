import os
import sqlite3
from pathlib import Path
from typing import Optional

import jwt
from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

DB_PATH = Path(os.getenv("DB_PATH", Path(__file__).parent / "catalog.db"))
DEFAULT_CURRENCY = "MAD"
JWT_SECRET = os.getenv("JWT_SECRET", "")
SUPPLIER_CLIENT_ID = os.getenv("SUPPLIER_OAUTH_CLIENT_ID", "")
COLUMNS = "id, name, category, price, image, description"

app = FastAPI(title="Catalog Service", version="2.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=100)
    price: float = Field(ge=0)
    image: str = ""
    description: str = ""


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


@app.on_event("startup")
def migrate_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_conn()
    try:
        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(products)")
        }
        if "supplier_id" not in columns:
            conn.execute("ALTER TABLE products ADD COLUMN supplier_id TEXT")
        conn.commit()
    finally:
        conn.close()


@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc):
    return JSONResponse(status_code=400, content={"message": "Invalid request"})


@app.exception_handler(StarletteHTTPException)
async def http_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": str(exc.detail)},
    )


def require_supplier(required_scope: str, authorization: Optional[str]):
    if not JWT_SECRET or not SUPPLIER_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Supplier authentication is not configured")

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")

    token = authorization.split(" ", 1)[1].strip()

    try:
        claims = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "client_id", "scope"]},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

    client_id = claims.get("client_id")
    if client_id != SUPPLIER_CLIENT_ID or claims.get("sub") != client_id:
        raise HTTPException(status_code=403, detail="Supplier client required")

    scopes = set(str(claims.get("scope", "")).split())
    if required_scope not in scopes:
        raise HTTPException(status_code=403, detail="Insufficient scope")

    return client_id


def to_v1(row):
    data = dict(row)
    data["currency"] = DEFAULT_CURRENCY
    return data


def to_v2(row):
    data = dict(row)
    data["price"] = {"amount": data["price"], "currency": DEFAULT_CURRENCY}
    return data


def fetch_all():
    conn = get_conn()
    try:
        return conn.execute(
            f"SELECT {COLUMNS} FROM products ORDER BY id"
        ).fetchall()
    finally:
        conn.close()


def fetch_one(product_id: int):
    conn = get_conn()
    try:
        return conn.execute(
            f"SELECT {COLUMNS} FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()
    finally:
        conn.close()


def mark_deprecated(response: Response):
    response.headers["Deprecation"] = "true"
    response.headers["Link"] = '</v2/products>; rel="successor-version"'


@app.get("/health")
def health():
    return {"service": "catalog", "status": "UP"}


# ---------- Routes publiques : v1 ----------
@app.get("/products")
def list_products(response: Response):
    mark_deprecated(response)
    return [to_v1(row) for row in fetch_all()]


@app.get("/products/{product_id}")
def get_product(product_id: int, response: Response):
    row = fetch_one(product_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    mark_deprecated(response)
    return to_v1(row)


# ---------- Routes publiques : v2 ----------
@app.get("/v2/products")
def list_products_v2():
    return [to_v2(row) for row in fetch_all()]


@app.get("/v2/products/{product_id}")
def get_product_v2(product_id: int):
    row = fetch_one(product_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return to_v2(row)


# ---------- Routes protégées : fournisseurs OAuth ----------
@app.post("/products", status_code=201)
def create_product(
    product: ProductCreate,
    authorization: Optional[str] = Header(default=None),
):
    supplier_id = require_supplier("catalog:product:create", authorization)

    conn = get_conn()
    try:
        cursor = conn.execute(
            """
            INSERT INTO products
                (name, category, price, image, description, supplier_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                product.name,
                product.category,
                product.price,
                product.image,
                product.description,
                supplier_id,
            ),
        )
        conn.commit()
        row = conn.execute(
            f"SELECT {COLUMNS} FROM products WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return to_v1(row)
    finally:
        conn.close()


@app.put("/products/{product_id}")
def update_product(
    product_id: int,
    product: ProductCreate,
    authorization: Optional[str] = Header(default=None),
):
    supplier_id = require_supplier("catalog:product:update", authorization)

    conn = get_conn()
    try:
        existing = conn.execute(
            "SELECT id FROM products WHERE id = ? AND supplier_id = ?",
            (product_id, supplier_id),
        ).fetchone()

        if existing is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found or not owned by this supplier",
            )

        conn.execute(
            """
            UPDATE products
            SET name = ?, category = ?, price = ?, image = ?, description = ?
            WHERE id = ? AND supplier_id = ?
            """,
            (
                product.name,
                product.category,
                product.price,
                product.image,
                product.description,
                product_id,
                supplier_id,
            ),
        )
        conn.commit()

        row = conn.execute(
            f"SELECT {COLUMNS} FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()
        return to_v1(row)
    finally:
        conn.close()
