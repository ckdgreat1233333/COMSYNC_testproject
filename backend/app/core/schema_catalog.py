"""Single source of truth for the demo database schema.

Feeds BOTH the LLM prompt (Step 5) and the validator allowlist (Step 3).
If the schema changes, change it here only.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Column:
    name: str
    type: str
    description: str
    primary_key: bool = False
    references: str | None = None  # "table.column"
    allowed_values: tuple[str, ...] = ()


@dataclass(frozen=True)
class Table:
    name: str
    description: str
    columns: tuple[Column, ...]

    @property
    def column_names(self) -> frozenset[str]:
        return frozenset(c.name for c in self.columns)


_TABLES: tuple[Table, ...] = (
    Table("customers", "Registered customers", (
        Column("customer_id", "INTEGER", "Primary key", primary_key=True),
        Column("full_name", "VARCHAR", "Customer name"),
        Column("email", "VARCHAR", "Customer email"),
        Column("city", "VARCHAR", "Customer city"),
        Column("created_at", "TIMESTAMP", "Registration date"),
    )),
    Table("products", "Products for sale", (
        Column("product_id", "INTEGER", "Primary key", primary_key=True),
        Column("product_name", "VARCHAR", "Product name"),
        Column("category", "VARCHAR", "Product category"),
        Column("price", "NUMERIC", "Current product price"),
        Column("stock_quantity", "INTEGER", "Available stock"),
    )),
    Table("orders", "Customer orders", (
        Column("order_id", "INTEGER", "Primary key", primary_key=True),
        Column("customer_id", "INTEGER", "Customer who placed the order",
               references="customers.customer_id"),
        Column("order_date", "TIMESTAMP", "Order date"),
        Column("order_status", "VARCHAR", "Order status",
               allowed_values=("pending", "processing", "shipped", "delivered", "cancelled")),
    )),
    Table("order_items", "Line items of each order", (
        Column("order_item_id", "INTEGER", "Primary key", primary_key=True),
        Column("order_id", "INTEGER", "Parent order", references="orders.order_id"),
        Column("product_id", "INTEGER", "Product purchased", references="products.product_id"),
        Column("quantity", "INTEGER", "Quantity purchased"),
        Column("unit_price", "NUMERIC", "Price per unit at purchase time"),
    )),
    Table("payments", "Payments made for orders", (
        Column("payment_id", "INTEGER", "Primary key", primary_key=True),
        Column("order_id", "INTEGER", "Order being paid", references="orders.order_id"),
        Column("payment_method", "VARCHAR", "Payment method",
               allowed_values=("credit_card", "debit_card", "upi", "net_banking", "cash_on_delivery")),
        Column("payment_status", "VARCHAR", "Payment status",
               allowed_values=("completed", "pending", "failed", "refunded")),
        Column("amount", "NUMERIC", "Payment amount"),
        Column("payment_date", "TIMESTAMP", "Payment date"),
    )),
)

CATALOG: dict[str, Table] = {t.name: t for t in _TABLES}

# Domain hints that help the LLM produce correct queries.
QUERY_HINTS: tuple[str, ...] = (
    "Revenue or sales value = SUM(order_items.quantity * order_items.unit_price), "
    "unless the user explicitly asks about payments.",
    "Best-selling usually means highest total quantity sold, i.e. SUM(order_items.quantity).",
    "Order data covers calendar year 2025; customers registered during 2024.",
    "Cities are stored in plain English, e.g. 'Bangalore', 'Mumbai', 'Delhi'.",
    "Product categories: Electronics, Home & Kitchen, Books, Clothing, Sports, Beauty.",
)


def table_names() -> frozenset[str]:
    return frozenset(CATALOG)


def has_table(name: str) -> bool:
    return name.lower() in CATALOG


def columns_of(table: str) -> frozenset[str]:
    t = CATALOG.get(table.lower())
    return t.column_names if t else frozenset()


def has_column(table: str, column: str) -> bool:
    return column.lower() in columns_of(table)


def foreign_keys() -> list[tuple[str, str, str, str]]:
    """Returns (table, column, referenced_table, referenced_column) tuples."""
    result = []
    for t in CATALOG.values():
        for c in t.columns:
            if c.references:
                ref_table, ref_col = c.references.split(".")
                result.append((t.name, c.name, ref_table, ref_col))
    return result


def schema_prompt() -> str:
    """Human/LLM-readable description of the schema."""
    lines: list[str] = []
    for t in CATALOG.values():
        lines.append(f"Table {t.name}: {t.description}")
        for c in t.columns:
            extra = " PRIMARY KEY" if c.primary_key else ""
            if c.allowed_values:
                vals = ", ".join(f"'{v}'" for v in c.allowed_values)
                extra += f" (one of: {vals})"
            lines.append(f"  - {c.name} {c.type}{extra} -- {c.description}")
        lines.append("")
    lines.append("Relationships:")
    for table, col, ref_table, ref_col in foreign_keys():
        lines.append(f"  {table}.{col} -> {ref_table}.{ref_col}")
    lines.append("")
    lines.append("Notes:")
    for hint in QUERY_HINTS:
        lines.append(f"  - {hint}")
    return "\n".join(lines)