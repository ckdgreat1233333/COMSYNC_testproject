import pytest

from app.core.errors import SQLValidationError
from app.services.sql_validator import MAX_SQL_LENGTH, validate_sql

MAX = 100


def ok(sql: str):
    return validate_sql(sql, max_rows=MAX)


def rejected(sql) -> SQLValidationError:
    with pytest.raises(SQLValidationError) as exc:
        validate_sql(sql, max_rows=MAX)
    return exc.value


# --------------------------------------------------------------------------
# Normal queries: these must PASS
# --------------------------------------------------------------------------
VALID_QUERIES = {
    "simple": "SELECT * FROM customers",
    "columns": "SELECT full_name, city FROM customers",
    "filter": "SELECT full_name FROM customers WHERE city = 'Bangalore' AND created_at >= '2024-06-01'",
    "sort_limit": "SELECT product_name, price FROM products ORDER BY price DESC LIMIT 5",
    "aggregate": "SELECT COUNT(*) AS n, AVG(price) AS avg_price, MIN(price), MAX(price) FROM products",
    "count_distinct": "SELECT COUNT(DISTINCT city) FROM customers",
    "group_by": "SELECT order_status, COUNT(*) AS n FROM orders GROUP BY order_status ORDER BY n DESC",
    "having": "SELECT city, COUNT(*) FROM customers GROUP BY city HAVING COUNT(*) > 2",
    "join": (
        "SELECT c.full_name, o.order_id FROM customers c "
        "JOIN orders o ON o.customer_id = c.customer_id WHERE o.order_status = 'pending' AND c.city = 'Bangalore'"
    ),
    "left_join": (
        "SELECT c.full_name, COUNT(o.order_id) AS orders FROM customers c "
        "LEFT JOIN orders o ON o.customer_id = c.customer_id GROUP BY c.full_name"
    ),
    "top5_best_selling": (
        "SELECT p.product_name, SUM(oi.quantity) AS units_sold FROM order_items oi "
        "JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_name "
        "ORDER BY units_sold DESC LIMIT 5"
    ),
    "revenue_by_month": (
        "SELECT DATE_TRUNC('month', o.order_date) AS month, SUM(oi.quantity * oi.unit_price) AS revenue "
        "FROM orders o JOIN order_items oi ON oi.order_id = o.order_id GROUP BY 1 ORDER BY 1"
    ),
    "revenue_by_month_to_char": (
        "SELECT TO_CHAR(o.order_date, 'YYYY-MM') AS month, SUM(oi.quantity * oi.unit_price) AS revenue "
        "FROM orders o JOIN order_items oi ON oi.order_id = o.order_id GROUP BY 1 ORDER BY 1"
    ),
    "revenue_by_month_extract": (
        "SELECT EXTRACT(MONTH FROM order_date) AS m, COUNT(*) FROM orders GROUP BY 1 ORDER BY 1"
    ),
    "customers_most_orders": (
        "SELECT c.full_name, COUNT(*) AS order_count FROM customers c "
        "JOIN orders o ON o.customer_id = c.customer_id GROUP BY c.customer_id, c.full_name "
        "ORDER BY order_count DESC LIMIT 10"
    ),
    "low_stock": "SELECT product_name, stock_quantity FROM products WHERE stock_quantity < 10 ORDER BY stock_quantity",
    "category_revenue": (
        "SELECT p.category, SUM(oi.quantity * oi.unit_price) AS revenue FROM order_items oi "
        "JOIN products p ON p.product_id = oi.product_id GROUP BY p.category ORDER BY revenue DESC"
    ),
    "followup_electronics": (
        "SELECT p.product_name, SUM(oi.quantity) AS units FROM order_items oi "
        "JOIN products p ON p.product_id = oi.product_id WHERE p.category = 'Electronics' "
        "GROUP BY p.product_name ORDER BY units DESC LIMIT 5"
    ),
    "cte": (
        "WITH totals AS (SELECT order_id, SUM(quantity * unit_price) AS total FROM order_items GROUP BY order_id) "
        "SELECT o.order_id, t.total FROM orders o JOIN totals t ON t.order_id = o.order_id ORDER BY t.total DESC"
    ),
    "two_ctes_second_uses_first": (
        "WITH a AS (SELECT order_id FROM orders), b AS (SELECT order_id FROM a) SELECT * FROM b"
    ),
    "subquery_in": (
        "SELECT full_name FROM customers WHERE customer_id IN (SELECT customer_id FROM orders WHERE order_status = 'cancelled')"
    ),
    "subquery_derived_table": (
        "SELECT s.city, s.n FROM (SELECT city, COUNT(*) AS n FROM customers GROUP BY city) s WHERE s.n > 2"
    ),
    "exists": (
        "SELECT full_name FROM customers c WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)"
    ),
    "union": "SELECT city FROM customers UNION SELECT category FROM products",
    "window": (
        "SELECT product_name, category, price, RANK() OVER (PARTITION BY category ORDER BY price DESC) AS rnk FROM products"
    ),
    "case": (
        "SELECT product_name, CASE WHEN stock_quantity < 10 THEN 'low' ELSE 'ok' END AS stock_level FROM products"
    ),
    "string_funcs": "SELECT UPPER(city), LOWER(full_name), LENGTH(email) FROM customers",
    "ilike_in_between": (
        "SELECT * FROM products WHERE product_name ILIKE '%watch%' OR category IN ('Books','Sports') OR price BETWEEN 100 AND 500"
    ),
    "cast_round": "SELECT ROUND(AVG(price)::numeric, 2) AS avg_price FROM products",
    "coalesce": "SELECT COALESCE(SUM(amount), 0) AS paid FROM payments WHERE payment_status = 'completed'",
    "interval": "SELECT order_id FROM orders WHERE order_date >= CURRENT_DATE - INTERVAL '30 days'",
    "payments_by_method": "SELECT payment_method, SUM(amount) FROM payments GROUP BY payment_method",
    "distinct": "SELECT DISTINCT city FROM customers ORDER BY city",
    "trailing_semicolon": "SELECT * FROM customers;",
    "comments_stripped": "SELECT * FROM customers -- hello\n /* block */ WHERE city = 'Delhi'",
    "uppercase_identifiers": "SELECT FULL_NAME FROM CUSTOMERS",
}


@pytest.mark.parametrize("name", VALID_QUERIES)
def test_valid_queries_pass(name):
    result = ok(VALID_QUERIES[name])
    assert result.sql.strip()
    assert result.tables


def test_every_result_has_a_limit_and_no_comments():
    for sql in VALID_QUERIES.values():
        out = ok(sql).sql.upper()
        assert "LIMIT" in out
        assert "--" not in out and "/*" not in out


def test_tables_reported():
    r = ok(VALID_QUERIES["join"])
    assert r.tables == ("customers", "orders")


# --------------------------------------------------------------------------
# LIMIT enforcement
# --------------------------------------------------------------------------
def test_limit_added_when_missing():
    r = ok("SELECT * FROM customers")
    assert "LIMIT 100" in r.sql
    assert any("Added LIMIT" in n for n in r.notes)


def test_small_limit_preserved():
    r = ok("SELECT * FROM customers LIMIT 5")
    assert "LIMIT 5" in r.sql and "LIMIT 100" not in r.sql
    assert r.notes == ()


def test_large_limit_clamped():
    r = ok("SELECT * FROM customers LIMIT 5000")
    assert "LIMIT 100" in r.sql and "5000" not in r.sql


@pytest.mark.parametrize("clause", ["LIMIT ALL", "LIMIT NULL", "LIMIT (SELECT 1000000)", "LIMIT -1"])
def test_odd_limits_replaced(clause):
    r = ok(f"SELECT * FROM customers {clause}")
    assert "LIMIT 100" in r.sql


def test_limit_on_union_applies_to_whole_query():
    r = ok("SELECT city FROM customers UNION SELECT category FROM products")
    assert r.sql.rstrip().endswith("LIMIT 100")


def test_fetch_first_rejected():
    rejected("SELECT * FROM customers FETCH FIRST 5 ROWS ONLY")


def test_max_rows_setting_respected():
    r = validate_sql("SELECT * FROM customers", max_rows=10)
    assert "LIMIT 10" in r.sql


# --------------------------------------------------------------------------
# Security: statements that modify data or schema
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE customers",
        "DROP TABLE IF EXISTS customers CASCADE",
        "DELETE FROM orders",
        "DELETE FROM orders WHERE order_id = 1",
        "UPDATE customers SET city = 'x'",
        "INSERT INTO customers VALUES (999, 'x', 'x@x.com', 'x', now())",
        "INSERT INTO customers SELECT * FROM customers",
        "TRUNCATE TABLE orders",
        "ALTER TABLE customers ADD COLUMN x INT",
        "CREATE TABLE x (a INT)",
        "CREATE TABLE x AS SELECT * FROM customers",
        "CREATE VIEW v AS SELECT * FROM customers",
        "GRANT ALL ON customers TO PUBLIC",
        "REVOKE ALL ON customers FROM PUBLIC",
        "COPY customers TO '/tmp/x'",
        "SET ROLE postgres",
        "SET statement_timeout = 0",
        "RESET ALL",
        "BEGIN",
        "COMMIT",
        "VACUUM",
        "EXPLAIN SELECT * FROM customers",
        "CALL some_proc()",
        "DO $$ BEGIN PERFORM 1; END $$",
    ],
)
def test_modifying_or_admin_statements_rejected(sql):
    rejected(sql)


def test_dml_hidden_in_cte_rejected():
    rejected("WITH d AS (DELETE FROM orders RETURNING *) SELECT * FROM d")
    rejected("WITH u AS (UPDATE customers SET city='x' RETURNING *) SELECT * FROM u")
    rejected("WITH i AS (INSERT INTO customers VALUES (1,'a','b','c',now()) RETURNING *) SELECT * FROM i")


def test_select_into_rejected():
    rejected("SELECT * INTO new_table FROM customers")


@pytest.mark.parametrize("clause", ["FOR UPDATE", "FOR SHARE", "FOR NO KEY UPDATE"])
def test_locking_clauses_rejected(clause):
    rejected(f"SELECT * FROM customers {clause}")


# --------------------------------------------------------------------------
# Security: multiple statements and injection
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM customers; DROP TABLE customers",
        "SELECT * FROM customers; DELETE FROM orders;",
        "SELECT 1 FROM customers; SELECT 2 FROM customers",
        "SELECT * FROM customers;; DROP TABLE orders",
        "SELECT * FROM customers WHERE city = 'x'; DROP TABLE customers; --'",
        "SELECT * FROM customers /* x */; /* y */ UPDATE customers SET city = 'z'",
    ],
)
def test_multiple_statements_rejected(sql):
    rejected(sql)


def test_classic_injection_payloads_rejected_or_neutralised():
    # Tautology stays a harmless read-only SELECT on allowed tables: it must still pass.
    ok("SELECT * FROM customers WHERE city = 'x' OR '1'='1'")
    # Quote-breaking inside a string literal is just a string: still one SELECT.
    r = ok("SELECT * FROM customers WHERE city = 'x''; DROP TABLE customers; --'")
    assert r.sql.upper().count("SELECT") == 1
    # UNION-based exfiltration of other tables is rejected.
    rejected("SELECT full_name FROM customers UNION SELECT usename FROM pg_user")
    rejected("SELECT full_name FROM customers UNION SELECT passwd FROM pg_shadow")
    rejected("SELECT full_name FROM customers UNION SELECT table_name FROM information_schema.tables")
    # Stacked / blind variants.
    rejected("SELECT * FROM customers WHERE city = '' OR (SELECT pg_sleep(10)) IS NULL")
    rejected("SELECT * FROM customers WHERE city = '' UNION SELECT 1; --")


@pytest.mark.parametrize("sql", ["SELECT $1 FROM customers", "SELECT * FROM customers WHERE city = $1", "SELECT * FROM customers WHERE city = %s"])
def test_bind_parameters_rejected(sql):
    rejected(sql)


# --------------------------------------------------------------------------
# Security: tables
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM nonexistent",
        "SELECT * FROM pg_user",
        "SELECT * FROM pg_shadow",
        "SELECT * FROM pg_catalog.pg_user",
        "SELECT * FROM pg_stat_activity",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM information_schema.columns",
        "SELECT * FROM public.customers",
        "SELECT * FROM postgres.public.customers",
        "SELECT * FROM auth.users",
        "SELECT * FROM storage.objects",
        "SELECT * FROM customers c JOIN secrets s ON s.id = c.customer_id",
        "SELECT * FROM generate_series(1, 10)",
        "SELECT * FROM unnest(ARRAY[1,2,3])",
        "SELECT * FROM customers, LATERAL (SELECT 1) x",
        "SELECT 1",
        "SELECT NOW()",
    ],
)
def test_bad_tables_rejected(sql):
    rejected(sql)


def test_cte_cannot_hide_a_system_table():
    rejected("WITH x AS (SELECT * FROM pg_user) SELECT * FROM x")
    # Shadowing tricks: a CTE named like a system table must not whitelist the real one.
    rejected("WITH pg_user AS (SELECT * FROM pg_user) SELECT * FROM pg_user")
    rejected("WITH a AS (SELECT * FROM pg_user), pg_user AS (SELECT 1 AS x) SELECT * FROM a")


def test_recursive_cte_rejected():
    rejected(
        "WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM t) SELECT n FROM t"
    )


# --------------------------------------------------------------------------
# Security: columns
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT password FROM customers",
        "SELECT customers.nope FROM customers",
        "SELECT c.nope FROM customers c",
        "SELECT * FROM customers WHERE nope = 1",
        "SELECT city FROM customers ORDER BY nope",
        "SELECT city FROM customers GROUP BY nope",
        "SELECT ctid FROM customers",
        "SELECT xmin FROM customers",
        "SELECT tableoid FROM customers",
        "SELECT order_id FROM orders o JOIN order_items i ON i.order_id = o.order_id",  # ambiguous
        "SELECT o.product_id FROM orders o",  # real column, wrong table
    ],
)
def test_bad_columns_rejected(sql):
    rejected(sql)


def test_alias_references_still_work():
    ok("SELECT city AS c, COUNT(*) AS n FROM customers GROUP BY city ORDER BY n DESC")


# --------------------------------------------------------------------------
# Security: functions and casts
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "expr",
    [
        "pg_sleep(10)",
        "pg_read_file('/etc/passwd')",
        "pg_read_binary_file('/etc/passwd')",
        "pg_ls_dir('/')",
        "lo_import('/etc/passwd')",
        "lo_export(1, '/tmp/x')",
        "set_config('statement_timeout', '0', false)",
        "current_setting('server_version')",
        "version()",
        "current_user",
        "session_user",
        "current_database()",
        "current_schema()",
        "inet_server_addr()",
        "pg_backend_pid()",
        "pg_terminate_backend(1)",
        "pg_cancel_backend(1)",
        "dblink('host=evil', 'select 1')",
        "dblink_exec('host=evil', 'drop table x')",
        "query_to_xml('select * from pg_user', true, true, '')",
        "txid_current()",
        "random()",
        "'pg_user'::regclass",
        "1::oid",
        "(SELECT array_agg(city) FROM customers)",
        "ARRAY[1,2,3]",
        "json_build_object('a', 1)",
        "to_json(customers)",
        "generate_series(1, 100000000)",
    ],
)
def test_dangerous_functions_rejected(expr):
    rejected(f"SELECT {expr} FROM customers")


def test_dangerous_function_in_where_having_orderby_rejected():
    rejected("SELECT * FROM customers WHERE pg_sleep(5) IS NOT NULL")
    rejected("SELECT city FROM customers GROUP BY city HAVING pg_sleep(1) IS NULL")
    rejected("SELECT city FROM customers ORDER BY pg_sleep(1)")
    rejected("SELECT * FROM customers WHERE city = (SELECT version())")


def test_function_case_variations_rejected():
    rejected("SELECT PG_SLEEP(1) FROM customers")
    rejected("SELECT Pg_Sleep(1) FROM customers")
    rejected('SELECT "pg_sleep"(1) FROM customers')


# --------------------------------------------------------------------------
# Invalid / unusual input
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "sql",
    [
        "",
        "   ",
        "\n\t",
        ";",
        ";;;",
        "hello world",
        "SELECT FROM WHERE",
        "SELECT * FROM",
        "SELECT * FROM customers WHERE",
        "SELEC * FROM customers",
        "SELECT * FROM customers WHERE city = 'unterminated",
        "SELECT ((((( 1 FROM customers",
        "SELECT * FROM customers\x00",
        "```sql\nSELECT * FROM customers\n```",
    ],
)
def test_invalid_sql_rejected(sql):
    rejected(sql)


@pytest.mark.parametrize("value", [None, 123, b"SELECT 1", ["SELECT 1"], {"sql": "SELECT 1"}])
def test_non_string_input_rejected(value):
    rejected(value)


def test_overlong_sql_rejected():
    rejected("SELECT * FROM customers WHERE city = '" + "a" * MAX_SQL_LENGTH + "'")


def test_deeply_nested_input_does_not_crash():
    nested = "SELECT " + "(" * 400 + "1" + ")" * 400 + " FROM customers"
    try:
        validate_sql(nested, max_rows=MAX)
    except SQLValidationError:
        pass  # rejecting is fine; crashing with another exception type is not


def test_too_many_joins_rejected():
    joins = " ".join(f"JOIN orders o{i} ON o{i}.order_id = o.order_id" for i in range(8))
    rejected(f"SELECT o.order_id FROM orders o {joins}")


def test_parenthesised_root_rejected():
    rejected("(SELECT * FROM customers)")


# --------------------------------------------------------------------------
# Output contract
# --------------------------------------------------------------------------
def test_error_has_safe_user_message_and_separate_detail():
    err = rejected("SELECT * FROM pg_shadow")
    assert "pg_shadow" not in err.user_message
    assert "pg_shadow" in err.detail


def test_user_messages_never_echo_sql():
    for sql in ["DROP TABLE customers", "SELECT * FROM secrets", "SELECT pg_sleep(1) FROM customers"]:
        err = rejected(sql)
        assert sql not in err.user_message


def test_normalized_sql_revalidates_cleanly():
    for sql in VALID_QUERIES.values():
        first = ok(sql)
        second = ok(first.sql)
        assert second.tables == first.tables