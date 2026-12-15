from app.core import schema_catalog as sc


def test_expected_tables():
    assert sc.table_names() == {"customers", "products", "orders", "order_items", "payments"}


def test_each_table_has_exactly_one_primary_key():
    for table in sc.CATALOG.values():
        assert sum(c.primary_key for c in table.columns) == 1, table.name


def test_foreign_keys_point_to_real_columns():
    fks = sc.foreign_keys()
    assert len(fks) == 4
    for table, col, ref_table, ref_col in fks:
        assert sc.has_column(table, col)
        assert sc.has_column(ref_table, ref_col)


def test_lookups_are_case_insensitive_and_reject_unknown():
    assert sc.has_table("ORDERS")
    assert sc.has_column("Orders", "ORDER_STATUS")
    assert not sc.has_table("pg_user")
    assert not sc.has_column("orders", "password")
    assert sc.columns_of("nonexistent") == frozenset()


def test_prompt_mentions_every_table_and_column():
    prompt = sc.schema_prompt()
    for table in sc.CATALOG.values():
        assert table.name in prompt
        for col in table.columns:
            assert col.name in prompt