-- ============================================================
-- Swati's Kitchen — Full Reset Script  (run once)
-- psql -U postgres -d your_database_name -f reset_to_indian_menu.sql
-- Then restart: uvicorn backend.main:app --reload --port 8000
-- ============================================================
BEGIN;
DELETE FROM order_status_history;
DELETE FROM order_items;
DELETE FROM orders;
DELETE FROM chat_messages;
DELETE FROM chat_sessions;
DELETE FROM menu_items;
DELETE FROM categories;
DELETE FROM offers;
DELETE FROM seed_meta WHERE key = 'menu_version';
COMMIT;
SELECT 'Reset done! Now restart uvicorn.' AS result;

-- One-line fix if you just want to update Idli image without full reset:
-- UPDATE menu_items SET image_url = '/static/images/menu/Idli.jpg' WHERE name = 'Idli Sambar';
