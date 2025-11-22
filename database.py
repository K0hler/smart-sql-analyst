import sqlite3
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine
import re


def init_db(db_path: str = "data/sales.db"):
    """
    Creates SQLite database with sample sales data.
    Creates tables: products, managers, sales
    """
    # Ensure the data directory exists
    Path(db_path).parent.mkdir(exist_ok=True)

    # Create SQLite connection
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Drop tables if they exist (for fresh start)
    cursor.execute("DROP TABLE IF EXISTS sales")
    cursor.execute("DROP TABLE IF EXISTS products")
    cursor.execute("DROP TABLE IF EXISTS managers")

    # Create products table
    cursor.execute("""
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL
        )
    """)

    # Create managers table
    cursor.execute("""
        CREATE TABLE managers (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            region TEXT NOT NULL
        )
    """)

    # Create sales table
    cursor.execute("""
        CREATE TABLE sales (
            id INTEGER PRIMARY KEY,
            date TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            manager_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            FOREIGN KEY (product_id) REFERENCES products (id),
            FOREIGN KEY (manager_id) REFERENCES managers (id)
        )
    """)

    # Insert sample data for products
    products_data = [
        (1, "Laptop", "Electronics", 999.99),
        (2, "Mouse", "Electronics", 29.99),
        (3, "Keyboard", "Electronics", 79.99),
        (4, "Monitor", "Electronics", 299.99),
        (5, "Desk Chair", "Furniture", 199.99),
        (6, "Desk", "Furniture", 499.99),
        (7, "Headphones", "Electronics", 149.99),
        (8, "Tablet", "Electronics", 399.99),
        (9, "Smartphone", "Electronics", 699.99),
        (10, "Notebook", "Stationery", 4.99)
    ]
    cursor.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", products_data)

    # Insert sample data for managers
    managers_data = [
        (1, "John Smith", "North America"),
        (2, "Jane Doe", "Europe"),
        (3, "Robert Johnson", "Asia"),
        (4, "Emily Davis", "North America"),
        (5, "Michael Wilson", "Europe")
    ]
    cursor.executemany("INSERT INTO managers VALUES (?, ?, ?)", managers_data)

    # Insert sample data for sales
    sales_data = [
        (1, "2023-01-15", 1, 1, 5),
        (2, "2023-01-20", 2, 1, 10),
        (3, "2023-02-10", 3, 2, 8),
        (4, "2023-02-18", 4, 3, 3),
        (5, "2023-03-05", 5, 4, 6),
        (6, "2023-03-12", 6, 5, 2),
        (7, "2023-04-01", 7, 1, 12),
        (8, "2023-04-15", 8, 2, 4),
        (9, "2023-05-10", 9, 3, 7),
        (10, "2023-05-20", 10, 4, 20),
        (11, "2023-06-01", 1, 5, 3),
        (12, "2023-06-15", 4, 1, 2),
        (13, "2023-07-01", 6, 2, 1),
        (14, "2023-07-20", 2, 3, 15),
        (15, "2023-08-05", 8, 4, 5),
        (16, "2023-08-18", 9, 5, 8),
        (17, "2023-09-10", 3, 1, 6),
        (18, "2023-09-25", 7, 2, 9),
        (19, "2023-10-05", 1, 3, 4),
        (20, "2023-10-20", 5, 4, 3)
    ]
    cursor.executemany("INSERT INTO sales VALUES (?, ?, ?, ?, ?)", sales_data)

    # Commit changes and close connection
    conn.commit()
    conn.close()

    print(f"Database initialized at {db_path}")


def get_db_schema_sqlite(db_path: str) -> str:
    """
    Returns the SQLite database schema as text (CREATE TABLE statements for all tables).
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get all table names
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()

    schema = ""
    for table in tables:
        table_name = table[0]
        # Get the CREATE statement for each table
        cursor.execute(f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table_name}';")
        create_statement = cursor.fetchone()[0]
        schema += f"{create_statement};\n\n"

    conn.close()
    return schema.strip()


def test_connection(db_path: str) -> bool:
    """
    Tests the database connection by attempting to execute a simple query.
    """
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        conn.close()
        return True
    except Exception:
        return False


def get_db_schema(db_path: str) -> str:
    """
    Returns the database schema as text (CREATE TABLE statements for all tables).
    Supports different database types based on file extension or connection string.
    """
    # For SQLite files
    if db_path.endswith('.db') or db_path.endswith('.sqlite') or db_path.endswith('.sqlite3'):
        return get_db_schema_sqlite(db_path)

    # For other database types, we would add different implementations here
    # This is a placeholder for future expansion
    return get_db_schema_sqlite(db_path)


if __name__ == "__main__":
    # Initialize the database when run directly
    init_db()
    print("Database schema:")
    print(get_db_schema())