-- ============================================================
--  EmberKitchen — PostgreSQL Schema + Seed Data
-- ============================================================

-- Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";   -- fuzzy search on menu

-- ── Enum types ────────────────────────────────────────────
CREATE TYPE order_status AS ENUM (
  'pending', 'confirmed', 'preparing',
  'ready', 'out_for_delivery', 'delivered', 'cancelled'
);

CREATE TYPE user_role AS ENUM ('customer', 'admin', 'kitchen_staff');
CREATE TYPE payment_status AS ENUM ('pending', 'paid', 'refunded', 'failed');
CREATE TYPE offer_type AS ENUM ('percentage', 'fixed', 'free_delivery', 'bogo');

-- ── Users ─────────────────────────────────────────────────
CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  email         VARCHAR(255) UNIQUE NOT NULL,
  hashed_password TEXT NOT NULL,
  full_name     VARCHAR(255) NOT NULL,
  phone         VARCHAR(30),
  role          user_role DEFAULT 'customer',
  loyalty_points INTEGER DEFAULT 0,
  is_active     BOOLEAN DEFAULT TRUE,
  created_at    TIMESTAMPTZ DEFAULT NOW(),
  updated_at    TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_users_email ON users(email);

-- ── Addresses ─────────────────────────────────────────────
CREATE TABLE addresses (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id     UUID REFERENCES users(id) ON DELETE CASCADE,
  label       VARCHAR(50) DEFAULT 'Home',
  line1       VARCHAR(255) NOT NULL,
  line2       VARCHAR(255),
  city        VARCHAR(100) NOT NULL,
  postcode    VARCHAR(20) NOT NULL,
  is_default  BOOLEAN DEFAULT FALSE,
  created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ── Menu categories ───────────────────────────────────────
CREATE TABLE categories (
  id          SERIAL PRIMARY KEY,
  name        VARCHAR(100) NOT NULL,
  slug        VARCHAR(100) UNIQUE NOT NULL,
  icon        VARCHAR(10),           -- emoji
  sort_order  INTEGER DEFAULT 0,
  is_active   BOOLEAN DEFAULT TRUE
);

-- ── Menu items ────────────────────────────────────────────
CREATE TABLE menu_items (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  category_id     INTEGER REFERENCES categories(id),
  name            VARCHAR(255) NOT NULL,
  description     TEXT,
  price           NUMERIC(8,2) NOT NULL,
  image_emoji     VARCHAR(10),
  image_url       VARCHAR(500),
  is_vegetarian   BOOLEAN DEFAULT FALSE,
  is_vegan        BOOLEAN DEFAULT FALSE,
  is_gluten_free  BOOLEAN DEFAULT FALSE,
  allergens       TEXT[],             -- ['nuts','dairy','gluten']
  calories        INTEGER,
  prep_time_mins  INTEGER DEFAULT 15,
  is_available    BOOLEAN DEFAULT TRUE,
  is_featured     BOOLEAN DEFAULT FALSE,
  sort_order      INTEGER DEFAULT 0,
  created_at      TIMESTAMPTZ DEFAULT NOW(),
  updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_menu_name_trgm ON menu_items USING GIN (name gin_trgm_ops);
CREATE INDEX idx_menu_category  ON menu_items(category_id);

-- ── Offers / promotions ───────────────────────────────────
CREATE TABLE offers (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  code            VARCHAR(50) UNIQUE,
  title           VARCHAR(255) NOT NULL,
  description     TEXT,
  offer_type      offer_type NOT NULL,
  discount_value  NUMERIC(8,2),       -- % or fixed amount
  min_order_value NUMERIC(8,2) DEFAULT 0,
  max_uses        INTEGER,
  uses_count      INTEGER DEFAULT 0,
  valid_from      TIMESTAMPTZ DEFAULT NOW(),
  valid_until     TIMESTAMPTZ,
  is_active       BOOLEAN DEFAULT TRUE,
  applies_to      UUID[],             -- specific menu_item ids, null = all
  created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── Orders ────────────────────────────────────────────────
CREATE TABLE orders (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  order_number    VARCHAR(20) UNIQUE NOT NULL,  -- EMB-0001
  user_id         UUID REFERENCES users(id),
  delivery_address_id UUID REFERENCES addresses(id),
  status          order_status DEFAULT 'pending',
  payment_status  payment_status DEFAULT 'pending',
  subtotal        NUMERIC(8,2) NOT NULL,
  delivery_fee    NUMERIC(8,2) DEFAULT 0,
  discount_amount NUMERIC(8,2) DEFAULT 0,
  total           NUMERIC(8,2) NOT NULL,
  offer_id        UUID REFERENCES offers(id),
  special_instructions TEXT,
  estimated_ready_at   TIMESTAMPTZ,
  estimated_delivery_at TIMESTAMPTZ,
  delivered_at    TIMESTAMPTZ,
  created_at      TIMESTAMPTZ DEFAULT NOW(),
  updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_orders_user    ON orders(user_id);
CREATE INDEX idx_orders_status  ON orders(status);
CREATE INDEX idx_orders_created ON orders(created_at DESC);

-- ── Order items ───────────────────────────────────────────
CREATE TABLE order_items (
  id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  order_id      UUID REFERENCES orders(id) ON DELETE CASCADE,
  menu_item_id  UUID REFERENCES menu_items(id),
  name          VARCHAR(255) NOT NULL,   -- snapshot at time of order
  price         NUMERIC(8,2) NOT NULL,
  quantity      INTEGER NOT NULL CHECK (quantity > 0),
  subtotal      NUMERIC(8,2) NOT NULL,
  special_req   TEXT
);

CREATE INDEX idx_order_items_order ON order_items(order_id);

-- ── Order status history ──────────────────────────────────
CREATE TABLE order_status_history (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  order_id    UUID REFERENCES orders(id) ON DELETE CASCADE,
  status      order_status NOT NULL,
  note        TEXT,
  changed_by  UUID REFERENCES users(id),
  created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ── Chat sessions ─────────────────────────────────────────
CREATE TABLE chat_sessions (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id     UUID REFERENCES users(id),
  session_key VARCHAR(100),           -- anonymous sessions
  created_at  TIMESTAMPTZ DEFAULT NOW(),
  updated_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE chat_messages (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  session_id  UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
  role        VARCHAR(20) NOT NULL CHECK (role IN ('user','assistant')),
  content     TEXT NOT NULL,
  created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ── Reviews ───────────────────────────────────────────────
CREATE TABLE reviews (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  order_id    UUID REFERENCES orders(id),
  user_id     UUID REFERENCES users(id),
  rating      SMALLINT CHECK (rating BETWEEN 1 AND 5),
  comment     TEXT,
  is_public   BOOLEAN DEFAULT TRUE,
  created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ── Updated_at trigger ────────────────────────────────────
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN NEW.updated_at = NOW(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_users_updated_at        BEFORE UPDATE ON users        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_menu_items_updated_at   BEFORE UPDATE ON menu_items   FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_orders_updated_at       BEFORE UPDATE ON orders       FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_chat_sessions_updated   BEFORE UPDATE ON chat_sessions FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ── Order number sequence ─────────────────────────────────
CREATE SEQUENCE order_seq START 1000;

CREATE OR REPLACE FUNCTION next_order_number()
RETURNS TEXT AS $$
BEGIN RETURN 'EMB-' || LPAD(nextval('order_seq')::TEXT, 4, '0'); END;
$$ LANGUAGE plpgsql;

-- ============================================================
--  SEED DATA
-- ============================================================

-- Admin user (password: admin123)
INSERT INTO users (email, hashed_password, full_name, role) VALUES
('admin@emberkitchen.com',
 '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW',
 'Admin User', 'admin');

-- Categories
INSERT INTO categories (name, slug, icon, sort_order) VALUES
('Starters',  'starters',  '🥗', 1),
('Mains',     'mains',     '🍽️', 2),
('Pizza',     'pizza',     '🍕', 3),
('Desserts',  'desserts',  '🍮', 4),
('Drinks',    'drinks',    '🥤', 5);

-- Menu Items
INSERT INTO menu_items (category_id, name, description, price, image_emoji, is_vegetarian, is_vegan, allergens, prep_time_mins, is_featured) VALUES
(1, 'Garlic Mushroom Bruschetta',   'Toasted sourdough, wild mushrooms, truffle oil',           8.90,  '🍄', TRUE,  TRUE,  ARRAY['gluten'],              10, TRUE),
(1, 'Crispy Calamari',              'Lemon aioli, smoked paprika, sea salt',                    9.50,  '🦑', FALSE, FALSE, ARRAY['gluten','shellfish'],   12, FALSE),
(1, 'Soup of the Day',              'Ask your server — freshly made daily',                     6.50,  '🥣', FALSE, FALSE, ARRAY['dairy'],                8,  FALSE),
(2, 'Chicken Tikka Masala',         'Rich tomato-cream sauce, basmati rice, naan',              16.90, '🍛', FALSE, FALSE, ARRAY['dairy','gluten'],       20, TRUE),
(2, 'Pasta Arrabbiata',             'Penne, spicy tomato, capers, fresh basil',                 13.90, '🍝', TRUE,  TRUE,  ARRAY['gluten'],               15, FALSE),
(2, 'Grilled Salmon',               'Herb crust, lemon butter, seasonal vegetables',            21.50, '🐟', FALSE, FALSE, ARRAY['fish','dairy'],         22, TRUE),
(2, 'Beef Burger',                  'Double patty, cheddar, pickles, house sauce, brioche bun', 17.90, '🍔', FALSE, FALSE, ARRAY['gluten','dairy'],       18, FALSE),
(3, 'Margherita Pizza',             'San Marzano tomatoes, fior di latte, fresh basil',         13.50, '🍕', TRUE,  FALSE, ARRAY['gluten','dairy'],       16, TRUE),
(3, 'BBQ Chicken Pizza',            'Smoky BBQ base, grilled chicken, red onion, mozzarella',   15.90, '🍕', FALSE, FALSE, ARRAY['gluten','dairy'],       18, FALSE),
(3, 'Truffle & Mushroom Pizza',     'White base, mixed mushrooms, truffle oil, rocket',         16.50, '🍕', TRUE,  FALSE, ARRAY['gluten','dairy'],       18, FALSE),
(4, 'Tiramisu',                     'Classic Italian, Savoiardi, mascarpone, espresso',          7.50,  '🍮', TRUE,  FALSE, ARRAY['dairy','eggs','gluten'],10, TRUE),
(4, 'Gelato (2 scoops)',            'Vanilla, pistachio, strawberry or mango sorbet',            5.90,  '🍨', TRUE,  FALSE, ARRAY['dairy'],                5,  FALSE),
(4, 'Chocolate Lava Cake',          'Warm dark chocolate, vanilla cream, berry coulis',          8.50,  '🍫', TRUE,  FALSE, ARRAY['dairy','eggs','gluten'],12, FALSE),
(5, 'Sparkling Water 500ml',        'Chilled sparkling mineral water',                           2.50,  '💧', TRUE,  TRUE,  ARRAY[]::TEXT[],               1,  FALSE),
(5, 'House Red Wine (glass)',       'Smooth Italian Sangiovese blend',                           6.90,  '🍷', TRUE,  TRUE,  ARRAY['sulphites'],            1,  FALSE),
(5, 'Fresh Lemonade',               'Hand-squeezed, mint, sparkling water',                      3.90,  '🍋', TRUE,  TRUE,  ARRAY[]::TEXT[],               3,  FALSE);

-- Offers
INSERT INTO offers (code, title, description, offer_type, discount_value, min_order_value, valid_until) VALUES
('WELCOME20', 'Welcome 20% Off',     'First order discount',             'percentage',     20.00, 15.00, NOW() + INTERVAL '1 year'),
('FREESHIP',  'Free Delivery',       'Free delivery on any order',       'free_delivery',  NULL,  0.00,  NOW() + INTERVAL '30 days'),
('SAVE5',     '€5 Off Orders €30+',  'Fixed €5 discount on large orders','fixed',          5.00,  30.00, NOW() + INTERVAL '60 days');
