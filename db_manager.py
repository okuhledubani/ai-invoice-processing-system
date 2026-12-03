import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join("data", "database", "invoices.db")


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initializes the SQLite database and creates the invoices table."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT NOT NULL,
            file_hash TEXT,
            supplier_name TEXT,
            invoice_number TEXT,
            invoice_date TEXT,
            currency TEXT,
            subtotal REAL,
            tax_amount REAL,
            total_amount REAL,
            status TEXT NOT NULL,
            exception_reasons TEXT,
            reviewer_notes TEXT,
            processed_at TEXT NOT NULL,
            reviewed_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def check_duplicate(supplier_name: str, invoice_number: str, total_amount: float, invoice_date: str) -> list[str]:
    """Checks for exact or suspected duplicate invoices in SQLite."""
    flags = []
    if not supplier_name:
        return flags

    conn = get_connection()
    cursor = conn.cursor()

    # 1. Exact duplicate: same supplier + invoice number
    if invoice_number:
        cursor.execute(
            """
            SELECT id FROM invoices
            WHERE LOWER(TRIM(supplier_name)) = LOWER(TRIM(?))
              AND LOWER(TRIM(invoice_number)) = LOWER(TRIM(?))
            """,
            (supplier_name, invoice_number)
        )
        match = cursor.fetchone()
        if match:
            flags.append(f"Exact Duplicate: Invoice #{invoice_number} from {supplier_name} already exists (Record ID {match['id']}).")

    # 2. Suspected duplicate: same supplier + total + date (catches OCR typos in invoice number)
    if not flags and total_amount is not None and invoice_date:
        cursor.execute(
            """
            SELECT id, invoice_number FROM invoices
            WHERE LOWER(TRIM(supplier_name)) = LOWER(TRIM(?))
              AND ABS(total_amount - ?) < 0.01
              AND invoice_date = ?
            """,
            (supplier_name, total_amount, invoice_date)
        )
        match = cursor.fetchone()
        if match:
            flags.append(
                f"Suspected Duplicate: Matches supplier, date ({invoice_date}), and total ({total_amount}) of Record ID {match['id']}."
            )

    conn.close()
    return flags


def insert_invoice(record: dict) -> int:
    """Inserts a new processed invoice record and returns its row ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO invoices (
            file_name, file_hash, supplier_name, invoice_number, invoice_date,
            currency, subtotal, tax_amount, total_amount, status,
            exception_reasons, processed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        record.get("file_name"),
        record.get("file_hash"),
        record.get("supplier_name"),
        record.get("invoice_number"),
        record.get("invoice_date"),
        record.get("currency"),
        record.get("subtotal"),
        record.get("tax_amount"),
        record.get("total_amount"),
        record.get("status", "Needs Review"),
        record.get("exception_reasons", ""),
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id


def get_all_invoices() -> list[dict]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_flagged_invoices() -> list[dict]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM invoices WHERE status = 'Needs Review' ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def update_invoice_review(invoice_id: int, updated_fields: dict, new_status: str, notes: str):
    """Updates corrected invoice values and saves human review outcome."""
    conn = get_connection()
    conn.execute("""
        UPDATE invoices
        SET supplier_name = ?, invoice_number = ?, invoice_date = ?,
            currency = ?, subtotal = ?, tax_amount = ?, total_amount = ?,
            status = ?, reviewer_notes = ?, reviewed_at = ?
        WHERE id = ?
    """, (
        updated_fields["supplier_name"],
        updated_fields["invoice_number"],
        updated_fields["invoice_date"],
        updated_fields["currency"],
        updated_fields["subtotal"],
        updated_fields["tax_amount"],
        updated_fields["total_amount"],
        new_status,
        notes,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        invoice_id
    ))
    conn.commit()
    conn.close()