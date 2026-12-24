"""NILEA store server: keeps products and photos so every customer sees them."""
import mimetypes

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import demo_payment
from app.config import DEMO_PAYMENT, IMAGES, WEB
from app.database import create_tables
from app.routers import address, auth, coupons, deliveries, my_orders, orders, payments, photos, products, reviews, store, team, tracking

# Windows can have wrong types for these, which stops the website from loading.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("image/webp", ".webp")

create_tables()

app = FastAPI(title="NILEA store")
# Any website may read the shop. Changes still need the admin token.
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

app.include_router(auth.router)
app.include_router(store.router)
app.include_router(photos.router)
app.include_router(products.router)
app.include_router(reviews.router)
app.include_router(orders.router)
app.include_router(coupons.router)
app.include_router(payments.router)
app.include_router(my_orders.router)
app.include_router(address.router)
app.include_router(tracking.router)
app.include_router(team.router)
app.include_router(deliveries.router)
if DEMO_PAYMENT:
    app.include_router(demo_payment.router)

app.mount("/images", StaticFiles(directory=IMAGES), name="images")

if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")