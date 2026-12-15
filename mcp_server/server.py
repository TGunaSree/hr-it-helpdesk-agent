"""MCP Server exposing parameterized PostgreSQL HR & IT helpdesk tools."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row
from mcp.server.mcpserver import MCPServer

from mcp_server.db_queries import (
    fetch_employee_assets,
    fetch_employee_profile,
    fetch_employee_tickets,
    fetch_leave_balance,
    insert_ticket,
    search_employees_by_name,
)

mcp = MCPServer("hr-it-postgres-mcp")


def _get_database_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/helpdesk")


@contextmanager
def get_db_connection() -> Iterator[psycopg.Connection[Any]]:
    """Open a short-lived PostgreSQL connection with dict rows."""
    conn = psycopg.connect(_get_database_url(), row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()


@mcp.tool()
def get_employee_profile(employee_id: str) -> dict[str, Any]:
    """Get an employee's profile (department, role, manager, location, hire date) by employee ID such as E102."""
    with get_db_connection() as conn:
        return fetch_employee_profile(conn, employee_id)


@mcp.tool()
def get_leave_balance(employee_id: str, leave_year: int = 2026) -> dict[str, Any]:
    """Get remaining annual, sick, and casual leave days for an employee ID (e.g., E102)."""
    with get_db_connection() as conn:
        return fetch_leave_balance(conn, employee_id, leave_year)


@mcp.tool()
def get_employee_assets(employee_id: str) -> dict[str, Any]:
    """List IT hardware and security assets (laptop, monitor, YubiKey) assigned to an employee ID."""
    with get_db_connection() as conn:
        return fetch_employee_assets(conn, employee_id)


@mcp.tool()
def list_employee_tickets(employee_id: str) -> dict[str, Any]:
    """List existing HR and IT helpdesk tickets for an employee ID."""
    with get_db_connection() as conn:
        return fetch_employee_tickets(conn, employee_id)


@mcp.tool()
def lookup_employee_by_name(name_query: str) -> dict[str, Any]:
    """Find an employee ID and basic role info by full or partial name."""
    with get_db_connection() as conn:
        return search_employees_by_name(conn, name_query)


@mcp.tool()
def create_db_ticket(
    employee_id: str,
    category: str,
    priority: str,
    title: str,
    description: str,
    external_url: str | None = None,
) -> dict[str, Any]:
    """Create a support ticket in the PostgreSQL tickets table."""
    with get_db_connection() as conn:
        return insert_ticket(
            conn=conn,
            employee_id=employee_id,
            category=category,
            priority=priority,
            title=title,
            description=description,
            external_url=external_url,
        )


if __name__ == "__main__":
    mcp.run(transport="stdio")
