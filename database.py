"""
database.py — SQLite persistence layer for the Translator application.
Handles creating the translations table and all CRUD operations.
"""

import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "translations.db")


def _get_connection():
    """Return a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_db():
    """Create the translations table if it does not already exist."""
    conn = _get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS translations (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            original_text   TEXT    NOT NULL,
            translated_text TEXT    NOT NULL,
            source_lang     TEXT    NOT NULL,
            target_lang     TEXT    NOT NULL,
            timestamp       TEXT    NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def save_translation(original: str, translated: str, src: str, tgt: str):
    """Insert a new translation record."""
    conn = _get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO translations (original_text, translated_text, source_lang, target_lang, timestamp)
        VALUES (?, ?, ?, ?, ?)
        """,
        (original, translated, src, tgt, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    conn.close()


def fetch_all_translations():
    """Return every translation row, newest first."""
    conn = _get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM translations ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return rows


def delete_all_translations():
    """Wipe every record from the translations table."""
    conn = _get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM translations")
    conn.commit()
    conn.close()
