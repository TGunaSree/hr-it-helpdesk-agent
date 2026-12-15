"""Parameterized PostgreSQL query functions used by the MCP server."""

from __future__ import annotations

import uuid
from typing import Any


def fetch_employee_profile(conn: Any, employee_id: str) -> dict[str, Any]:
    """Fetch employee profile details by employee_id."""
    emp_id = employee_id.strip().upper()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT employee_id, full_name, department, role, manager_id, location,
                   hire_date::text AS hire_date, work_email, personal_email,
                   phone, home_address, ssn_last4, annual_salary_usd
            FROM employees
            WHERE employee_id = %s
            """,
            (emp_id,),
        )
        row = cur.fetchone()
    if not row:
        return {"found": False, "employee_id": emp_id, "message": f"No employee found with ID {emp_id}."}
    return {"found": True, "employee": dict(row)}


def fetch_leave_balance(conn: Any, employee_id: str, leave_year: int = 2026) -> dict[str, Any]:
    """Fetch leave entitlements, used days, and remaining days for an employee."""
    emp_id = employee_id.strip().upper()
    base_select = """
        SELECT e.employee_id, e.full_name, e.department,
               lb.leave_year,
               lb.annual_total, lb.annual_used, (lb.annual_total - lb.annual_used) AS annual_remaining,
               lb.sick_total, lb.sick_used, (lb.sick_total - lb.sick_used) AS sick_remaining,
               lb.casual_total, lb.casual_used, (lb.casual_total - lb.casual_used) AS casual_remaining
        FROM employees e
        JOIN leave_balances lb ON e.employee_id = lb.employee_id
    """
    with conn.cursor() as cur:
        cur.execute(
            base_select + " WHERE e.employee_id = %s AND lb.leave_year = %s",
            (emp_id, leave_year),
        )
        row = cur.fetchone()
        if not row:
            # Fallback to the employee's latest active leave year if model guessed another year
            cur.execute(
                base_select + " WHERE e.employee_id = %s ORDER BY lb.leave_year DESC LIMIT 1",
                (emp_id,),
            )
            row = cur.fetchone()
    if not row:
        return {
            "found": False,
            "employee_id": emp_id,
            "leave_year": leave_year,
            "message": f"No leave balance record found for employee {emp_id}.",
        }
    record = dict(row)
    record["total_remaining"] = (
        record["annual_remaining"] + record["sick_remaining"] + record["casual_remaining"]
    )
    return {"found": True, "leave_balance": record}


def fetch_employee_assets(conn: Any, employee_id: str) -> dict[str, Any]:
    """Fetch assigned IT hardware and security assets for an employee."""
    emp_id = employee_id.strip().upper()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT asset_id, employee_id, asset_type, model, serial_number,
                   assigned_date::text AS assigned_date,
                   warranty_expiry::text AS warranty_expiry, status
            FROM it_assets
            WHERE employee_id = %s
            ORDER BY assigned_date DESC
            """,
            (emp_id,),
        )
        rows = [dict(r) for r in cur.fetchall()]
    return {"employee_id": emp_id, "asset_count": len(rows), "assets": rows}


def fetch_employee_tickets(conn: Any, employee_id: str) -> dict[str, Any]:
    """Fetch existing HR/IT support tickets for an employee."""
    emp_id = employee_id.strip().upper()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT ticket_id, employee_id, category, priority, title, description,
                   status, external_url, created_at::text AS created_at
            FROM tickets
            WHERE employee_id = %s
            ORDER BY created_at DESC
            """,
            (emp_id,),
        )
        rows = [dict(r) for r in cur.fetchall()]
    return {"employee_id": emp_id, "ticket_count": len(rows), "tickets": rows}


def search_employees_by_name(conn: Any, name_query: str) -> dict[str, Any]:
    """Search employees by partial case-insensitive name match."""
    pattern = f"%{name_query.strip()}%"
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT employee_id, full_name, department, role, location
            FROM employees
            WHERE full_name ILIKE %s
            ORDER BY employee_id
            LIMIT 10
            """,
            (pattern,),
        )
        rows = [dict(r) for r in cur.fetchall()]
    return {"query": name_query, "matches": rows}


def insert_ticket(
    conn: Any,
    employee_id: str,
    category: str,
    priority: str,
    title: str,
    description: str,
    external_url: str | None = None,
) -> dict[str, Any]:
    """Insert a new HR or IT support ticket into PostgreSQL."""
    emp_id = employee_id.strip().upper()
    norm_category = "HR" if category.strip().upper() == "HR" else "IT"
    valid_priorities = {"low": "Low", "medium": "Medium", "high": "High", "urgent": "Urgent"}
    norm_priority = valid_priorities.get(priority.strip().lower(), "Medium")
    ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO tickets (ticket_id, employee_id, category, priority, title, description, status, external_url)
            VALUES (%s, %s, %s, %s, %s, %s, 'Open', %s)
            RETURNING ticket_id, employee_id, category, priority, title, description,
                      status, external_url, created_at::text AS created_at
            """,
            (ticket_id, emp_id, norm_category, norm_priority, title.strip(), description.strip(), external_url),
        )
        row = dict(cur.fetchone())
    conn.commit()
    return {"created": True, "mode": "postgres", "ticket": row}
