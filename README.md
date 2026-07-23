# 🍳 EmberKitchen — Cloud Kitchen Platform

A full-stack cloud kitchen platform with FastAPI backend, PostgreSQL, real-time order tracking, AI chatbot, and admin dashboard.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11+ · FastAPI · Uvicorn |
| Database | PostgreSQL 15+ · SQLAlchemy 2.0 · Alembic |
| Cache | Redis (optional, for sessions) |
| Frontend | Vanilla HTML/CSS/JS (served by FastAPI) |
| AI Chatbot | Anthropic Claude API |
| Auth | JWT (python-jose) · bcrypt |
| WebSockets | FastAPI native WebSockets |

## Project Structure

```
ember-kitchen/
├── backend/
│   ├── main.py                  # FastAPI app entry point
│   ├── config.py                # Settings & environment variables
│   ├── database.py              # SQLAlchemy engine & session
│   ├── routers/
│   │   ├── auth.py              # Login, register, JWT
│   │   ├── menu.py              # Menu CRUD
│   │   ├── orders.py            # Order placement & tracking
│   │   ├── admin.py             # Admin dashboard APIs
│   │   ├── chat.py              # AI chatbot endpoint
│   │   └── offers.py            # Promotions & offers
│   ├── models/
│   │   └── models.py            # SQLAlchemy ORM models
│   ├── schemas/
│   │   └── schemas.py           # Pydantic request/response schemas
│   └── services/
│       ├── order_service.py     # Order business logic
│       ├── chat_service.py      # Chatbot logic (Claude API)
│       └── offer_service.py     # Discount/offer engine
├── frontend/
│   ├── templates/
│   │   ├── index.html           # Customer-facing SPA
│   │   └── admin.html           # Admin dashboard
│   └── static/
│       ├── css/main.css         # Styles
│       └── js/app.js            # Frontend JavaScript
├── database/
│   └── schema.sql               # Raw PostgreSQL schema + seed data
├── .env.example                 # Environment variable template
├── requirements.txt             # Python dependencies
├── docker-compose.yml           # Docker setup (app + postgres + redis)
└── README.md
```

## Quick Start

### 1. Clone & install dependencies

```bash
cd ember-kitchen
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Set up PostgreSQL

```bash
# With Docker (recommended)
docker-compose up -d postgres redis

# OR manually create the database
createdb ember_kitchen
psql ember_kitchen < database/schema.sql
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your values (DB URL, secret key, Anthropic API key)
```

### 4. Run the app

```bash
cd backend
uvicorn main:app --reload --port 8000
```

Visit: http://localhost:8000  
Admin: http://localhost:8000/admin  
API Docs: http://localhost:8000/docs

## Default Admin Credentials

```
Email:    admin@emberkitchen.com
Password: admin123
```
**Change these immediately in production!**

## API Highlights

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register customer |
| POST | `/api/auth/login` | Get JWT token |
| GET | `/api/menu` | List all menu items |
| POST | `/api/orders` | Place an order |
| GET | `/api/orders/{id}` | Track order status |
| WS | `/ws/orders/{id}` | Real-time order updates |
| POST | `/api/chat` | AI chatbot message |
| GET | `/api/admin/dashboard` | Admin stats |
| PATCH | `/api/admin/orders/{id}/status` | Update order status |

## Environment Variables

```env
DATABASE_URL=postgresql://user:password@localhost/ember_kitchen
SECRET_KEY=your-super-secret-jwt-key
ANTHROPIC_API_KEY=your-anthropic-api-key
ENVIRONMENT=development
CORS_ORIGINS=http://localhost:3000
```
