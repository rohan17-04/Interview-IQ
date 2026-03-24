"""
Database connection module for AI Interview Coach.

Configure database credentials via environment variables or update defaults below.
"""

import mysql.connector
import os

# Database configuration - uses environment variables with fallbacks
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "rohan366"),
    "database": os.getenv("DB_NAME", "interview_ai")
}


def get_connection():
    """Get a database connection."""
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except mysql.connector.Error as e:
        print(f"Database connection error: {e}")
        raise


def test_connection():
    """Test database connectivity."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.close()
        conn.close()
        return True
    except Exception as e:
        print(f"Database test failed: {e}")
        return False
