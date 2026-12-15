Write-File "database/03_readonly_role.sql" @'
-- QueryPilot: least-privilege read-only role

-- 1. Create the role (login allowed, no special privileges)
CREATE ROLE querypilot_ro
    WITH LOGIN PASSWORD 'CHANGE_ME_STRONG_PASSWORD'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

-- Lets you test with SET ROLE from the SQL Editor
GRANT querypilot_ro TO postgres;

-- 2. Safe defaults for every session this role opens
ALTER ROLE querypilot_ro SET default_transaction_read_only = on;
ALTER ROLE querypilot_ro SET statement_timeout = '5s';
ALTER ROLE querypilot_ro SET idle_in_transaction_session_timeout = '10s';
ALTER ROLE querypilot_ro CONNECTION LIMIT 10;

-- 3. Schema access: use the schema, never create objects in it
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM querypilot_ro;
GRANT USAGE ON SCHEMA public TO querypilot_ro;

-- 4. Table access: SELECT on exactly the five demo tables
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM querypilot_ro;
GRANT SELECT ON customers, products, orders, order_items, payments TO querypilot_ro;

-- 5. Row Level Security: blocks Supabase's public REST API (anon/authenticated)
--    from reading these tables, while allowing our role to SELECT.
ALTER TABLE customers   ENABLE ROW LEVEL SECURITY;
ALTER TABLE products    ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders      ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments    ENABLE ROW LEVEL SECURITY;

CREATE POLICY ro_select ON customers   FOR SELECT TO querypilot_ro USING (true);
CREATE POLICY ro_select ON products    FOR SELECT TO querypilot_ro USING (true);
CREATE POLICY ro_select ON orders      FOR SELECT TO querypilot_ro USING (true);
CREATE POLICY ro_select ON order_items FOR SELECT TO querypilot_ro USING (true);
CREATE POLICY ro_select ON payments    FOR SELECT TO querypilot_ro USING (true);
'@