from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager
from sqlalchemy import text
import os

from backend.config import get_settings
from backend.database import engine, Base
from backend.routers import auth, menu, orders, chat, offers, admin
from backend.routers.auth import hash_password

settings = get_settings()

# ── Complete menu for Swati's Kitchen, Nagpur ─────────────────────────────────
# Format per item: (sort, name, description, price, emoji, image_url, is_veg, is_vegan, prep_mins, is_featured)

MENU_DATA = {
    "Snacks & Starters": {
        "slug": "snacks-starters", "icon": "🥗", "sort": 1,
        "items": [
            (1, "Samosa",
             "Crispy golden pastry filled with spiced potato and peas, served with mint chutney and tamarind sauce",
             30, "🥟", "/static/images/menu/Samosa.jpg", True, True, 8, True),
            (2, "Aloo Bonda Chana Tarri",
             "Deep-fried potato dumplings served with spicy chana gravy — Nagpur breakfast favourite",
             60, "🫙", "/static/images/menu/Aloo_Bonda.png", True, True, 10, True),
            (3, "Chatpati Bhel",
             "Crispy puffed rice tossed with chopped vegetables, chutneys and sev — tangy and crunchy",
             50, "🍿", "/static/images/menu/Chatpati_Bhel.png", True, True, 5, False),
            (4, "Cutlets",
             "Spiced potato and vegetable patties pan-fried to golden perfection, served with chutney",
             60, "🫓", "/static/images/menu/Aloo_Cutlet.png", True, True, 12, False),
            (5, "Gujarati Dhokla",
             "Soft and fluffy steamed gram flour cake with mustard tempering and coriander",
             50, "🟡", "/static/images/menu/Gujarati_Dhokla.png", True, True, 10, False),
            (6, "Crispy Appe Bites",
             "Small crispy rice dumplings made in appe pan, served with coconut chutney",
             60, "⚪", "/static/images/menu/Crispy_Appe_Bites.jpg", True, True, 12, False),
            (7, "Special Sprouts Salad",
             "Fresh sprouted lentils tossed with tomato, onion, cucumber, lemon and spices",
             60, "🌱", "/static/images/menu/Sprout_Salad.png", True, True, 5, False),
            (8, "Fruit Salad",
             "Fresh seasonal fruits tossed with chaat masala, lemon juice and honey",
             80, "🍉", "/static/images/menu/Fruit_Salad.png", True, True, 5, False),
        ]
    },
    "South Indian": {
        "slug": "south-indian", "icon": "🫓", "sort": 2,
        "items": [
            (1, "Idli Sambar",
             "Three steamed soft rice cakes served with piping hot sambar and coconut chutney",
             60, "⚪", "/static/images/menu/Idli.jpg", True, True, 10, True),
            (2, "Sambar Dosa",
             "Extra-large crispy rice crepe filled with spiced potato, served with sambar and chutney",
             80, "🫓", "/static/images/menu/Sambar_Dosa.png", True, True, 12, True),
            (3, "Sambar Wada",
             "Crispy fried lentil doughnuts dunked in hot sambar — comfort food at its best",
             70, "🍩", "/static/images/menu/Sambar_Wada.png", True, True, 12, False),
        ]
    },
    "Street Food": {
        "slug": "street-food", "icon": "🌮", "sort": 3,
        "items": [
            (1, "Vada Pav",
             "Mumbai-style spicy potato fritter in a soft bun with dry garlic chutney and fried chilli",
             30, "🍔", "/static/images/menu/Vada_Pav.jpg", True, True, 8, True),
            (2, "Dabeli",
             "Kutchi dabeli — spiced potato filling in pav with pomegranate, peanuts and sev",
             40, "🥪", "/static/images/menu/Dabeli.png", True, True, 8, True),
            (3, "Dahi Wada",
             "Soft lentil dumplings soaked in chilled sweetened curd topped with chutneys and sev",
             70, "⚪", "/static/images/menu/Dahi_Vada.png", True, False, 10, False),
            (4, "Sambar Wadi",
             "Maharashtrian steamed lentil and spice cake pieces in sambar — unique Nagpur fusion",
             60, "🟡", "/static/images/menu/Sambar wadi.jpg", True, True, 10, False),
        ]
    },
    "Thali": {
        "slug": "thali", "icon": "🍽️", "sort": 4,
        "items": [
            (1, "Marathi Thali",
             "Complete Maharashtrian meal — dal, sabji, rice, chapati, papad, pickle and salad",
             150, "🍽️", "/static/images/menu/Wholesome_Thali.png", True, False, 15, True),
            (2, "Wholesome Thali",
             "Wholesome balanced thali with dal, paneer, sabji, rice, roti, salad and dessert",
             180, "🥘", "/static/images/menu/Wholesome_Thali.png", True, False, 15, True),
        ]
    },
    "Sweets & Desserts": {
        "slug": "sweets-desserts", "icon": "🍮", "sort": 5,
        "items": [
            (1, "Sweet Gulab Jamun",
             "Soft khoya dumplings deep fried and soaked in rose-cardamom sugar syrup — served warm",
             50, "🟤", "/static/images/menu/Gulab_Jamun.jpg", True, False, 5, True),
        ]
    },
    "Namkeen & Snack Packs": {
        "slug": "namkeen", "icon": "🫙", "sort": 6,
        "items": [
            (1, "Chivda",
             "Crispy poha-based Maharashtrian snack mix with peanuts, curry leaves and mild spices",
             80, "🟡", "/static/images/menu/Chiwda.jpg", True, True, 2, False),
            (2, "Chakli",
             "Crunchy spiral rice flour snack with cumin and sesame — perfect tea-time treat",
             80, "🌀", "/static/images/menu/Chakli.png", True, True, 2, False),
            (3, "Shev",
             "Fine crispy gram flour noodle snack — classic Nagpur farsan",
             60, "🟠", "/static/images/menu/Shev.png", True, True, 2, False),
            (4, "Shankar Pale",
             "Sweet and crispy diamond-shaped maida biscuits — festive homestyle snack",
             70, "🟤", "/static/images/menu/Shankar_Para.png", True, True, 2, False),
            (5, "Namkin Mix",
             "Assorted savoury mix of sev, peanuts, chivda and farsan — crunchy and spicy",
             70, "🟡", "/static/images/menu/Namkeen_Mix.png", True, True, 2, False),
        ]
    },
    "Healthy Juices": {
        "slug": "juices", "icon": "🥤", "sort": 7,
        "items": [
            (1, "Pan Shot",
             "Fresh betel leaf cold shot — cooling, digestive and refreshing",
             30, "🟢", "/static/images/menu/Pan_Shot.jpg", True, True, 3, False),
            (2, "Beetroot Juice",
             "Fresh cold-pressed beetroot juice — rich in iron and natural sweetness",
             50, "🔴", "/static/images/menu/Beetroot_Juice.jpg", True, True, 3, False),
            (3, "Amla Juice",
             "Fresh Indian gooseberry juice — immunity booster packed with Vitamin C",
             50, "🟢", "/static/images/menu/Amla_Juice_.png", True, True, 3, False),
            (4, "Palak Juice",
             "Fresh spinach and green vegetable juice — healthy and energising",
             50, "🟢", "/static/images/menu/Amla_Juice_.png", True, True, 3, False),
        ]
    },
}

OFFERS_DATA = [
    ("SWATI20",   "Welcome 20% Off",       "First order special for new customers",     "percentage",  20.0, 100.0),
    ("NAGPUR10",  "Nagpur Special 10% Off", "Flat 10% off for Nagpur foodies",           "percentage",  10.0, 200.0),
    ("FREESHIP",  "Free Delivery",          "Free delivery on orders above Rs 299",      "free_delivery", None, 0.0),
    ("THALI50",   "Thali Special Rs 50 Off","Rs 50 off on any Thali order",              "fixed",       50.0, 150.0),
    ("HEALTHY15", "Healthy Bites 15% Off",  "15% off on juices and salads",              "percentage",  15.0, 100.0),
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Drop old enum types cleanly
    async with engine.begin() as conn:
        for t in ["orderstatus", "userrole", "paymentstatus", "offertype"]:
            await conn.execute(text(f"DROP TYPE IF EXISTS {t} CASCADE"))

    # Create ORM tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with engine.begin() as conn:
        # Extensions, enums, sequences
        for stmt in [
            'CREATE EXTENSION IF NOT EXISTS "uuid-ossp"',
            """DO $$ BEGIN CREATE TYPE order_status AS ENUM
               ('pending','confirmed','preparing','ready','out_for_delivery','delivered','cancelled');
               EXCEPTION WHEN duplicate_object THEN NULL; END $$""",
            """DO $$ BEGIN CREATE TYPE user_role AS ENUM ('customer','admin','kitchen_staff');
               EXCEPTION WHEN duplicate_object THEN NULL; END $$""",
            """DO $$ BEGIN CREATE TYPE payment_status AS ENUM ('pending','paid','refunded','failed');
               EXCEPTION WHEN duplicate_object THEN NULL; END $$""",
            """DO $$ BEGIN CREATE TYPE offer_type AS ENUM ('percentage','fixed','free_delivery','bogo');
               EXCEPTION WHEN duplicate_object THEN NULL; END $$""",
            "CREATE SEQUENCE IF NOT EXISTS order_seq START 1000",
            "CREATE TABLE IF NOT EXISTS seed_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
            """CREATE OR REPLACE FUNCTION next_order_number() RETURNS TEXT AS $$
               BEGIN RETURN 'SKW-' || LPAD(nextval('order_seq')::TEXT, 4, '0'); END;
               $$ LANGUAGE plpgsql""",
        ]:
            await conn.execute(text(stmt))

        # Admin users
        admin_hash = hash_password("admin123")
        sales_hash = hash_password("sales123")
        await conn.execute(text(f"""
            INSERT INTO users (email, hashed_password, full_name, role) VALUES
                ('admin@swatiskitchen.com', '{admin_hash}', 'Admin User', 'admin'),
                ('sales@swatiskitchen.com', '{sales_hash}', 'Sales Manager', 'kitchen_staff')
            ON CONFLICT (email) DO UPDATE SET hashed_password = EXCLUDED.hashed_password
        """))

        # Check seed version — always re-seed if < 7
        ver = await conn.execute(text("SELECT value FROM seed_meta WHERE key='menu_version'"))
        row = ver.fetchone()
        current_version = int(row[0]) if row else 0

        if current_version < 7:
            # Safe cascade wipe (respects FK order)
            for tbl in ["order_status_history", "order_items", "orders",
                        "chat_messages", "chat_sessions", "menu_items", "categories"]:
                await conn.execute(text(f"DELETE FROM {tbl}"))

            # Seed categories
            for cat_name, cat_data in MENU_DATA.items():
                await conn.execute(text("""
                    INSERT INTO categories (name, slug, icon, sort_order)
                    VALUES (:n, :s, :i, :o)
                    ON CONFLICT (slug) DO UPDATE
                        SET name=EXCLUDED.name, icon=EXCLUDED.icon, sort_order=EXCLUDED.sort_order
                """), {"n": cat_name, "s": cat_data["slug"],
                       "i": cat_data["icon"],  "o": cat_data["sort"]})

            # Seed menu items
            for cat_name, cat_data in MENU_DATA.items():
                cat_row = await conn.execute(
                    text("SELECT id FROM categories WHERE slug=:s"), {"s": cat_data["slug"]}
                )
                cat_id = cat_row.fetchone()[0]
                for item in cat_data["items"]:
                    srt, name, desc, price, emoji, img, is_veg, is_vegan, prep, featured = item
                    await conn.execute(text("""
                        INSERT INTO menu_items
                            (category_id, name, description, price, image_emoji,
                             image_url, is_vegetarian, is_vegan, prep_time_mins,
                             is_featured, sort_order, is_available, allergens)
                        VALUES
                            (:cat, :name, :desc, :price, :emoji,
                             :img, :veg, :vegan, :prep,
                             :feat, :srt, TRUE, ARRAY[]::TEXT[])
                    """), {"cat": cat_id, "name": name, "desc": desc, "price": price,
                           "emoji": emoji, "img": img, "veg": is_veg, "vegan": is_vegan,
                           "prep": prep, "feat": featured, "srt": srt})

            # Seed offers
            await conn.execute(text("DELETE FROM offers"))
            for code, title, desc, otype, disc, min_ord in OFFERS_DATA:
                disc_param = str(disc) if disc is not None else "NULL"
                await conn.execute(text(f"""
                    INSERT INTO offers
                        (code, title, description, offer_type, discount_value,
                         min_order_value, is_active, valid_until)
                    VALUES
                        (:code, :title, :desc, :otype, {disc_param},
                         :min_ord, TRUE, NOW() + INTERVAL '1 year')
                    ON CONFLICT (code) DO UPDATE SET
                        title=EXCLUDED.title, is_active=TRUE,
                        discount_value=EXCLUDED.discount_value,
                        valid_until=NOW() + INTERVAL '1 year'
                """), {"code": code, "title": title, "desc": desc,
                       "otype": otype, "min_ord": min_ord})

            # Mark seed complete
            await conn.execute(text("""
                INSERT INTO seed_meta (key, value) VALUES ('menu_version', '7')
                ON CONFLICT (key) DO UPDATE SET value='7'
            """))

    yield
    await engine.dispose()


app = FastAPI(
    title="SwatisKitchen API",
    description="Swati's Kitchen — Nagpur | Cloud Kitchen Platform",
    version="7.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in [auth.router, menu.router, orders.router,
               chat.router, offers.router, admin.router]:
    app.include_router(router)

BASE_DIR    = os.path.dirname(os.path.dirname(__file__))
FRONTEND    = os.path.join(BASE_DIR, "frontend")
STATIC_DIR  = os.path.join(FRONTEND, "static")
TMPL_DIR    = os.path.join(FRONTEND, "templates")

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

templates = Jinja2Templates(directory=TMPL_DIR)


@app.get("/",      response_class=HTMLResponse, include_in_schema=False)
async def customer_app(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/admin", response_class=HTMLResponse, include_in_schema=False)
async def admin_app(request: Request):
    return templates.TemplateResponse("admin.html", {"request": request})

@app.get("/sales", response_class=HTMLResponse, include_in_schema=False)
async def sales_dashboard(request: Request):
    return templates.TemplateResponse("sales.html", {"request": request})

@app.get("/health")
async def health():
    return {"status": "ok", "app": "Swati's Kitchen", "version": "7.0.0"}
