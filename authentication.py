
"""Authentication module for the Secure Classroom Voting System."""

import sqlite3
import secrets
import hashlib
import hmac

DATABASE_NAME = "voting_system.db"
PBKDF2_ITERATIONS = 200_000


def connect_database():
    """Open a connection to the shared SQLite database."""
    connection = sqlite3.connect(DATABASE_NAME, timeout=30)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def hash_password(password, salt=None):
    """Hash a password with PBKDF2-HMAC-SHA256 and a random salt."""
    if salt is None:
        salt = secrets.token_bytes(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )

    return salt, password_hash


def create_students_table(connection):
    connection.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id TEXT PRIMARY KEY,
            student_name TEXT NOT NULL,
            password_salt BLOB NOT NULL,
            password_hash BLOB NOT NULL,
            eligible INTEGER NOT NULL DEFAULT 1,
            token_issued INTEGER NOT NULL DEFAULT 0
        )
    """)


def add_demo_students(connection):
    """Create demo accounts if they do not already exist."""
    demo_students = [
        ("20261001", "Student One", "DemoPass123!", 1),
        ("20261002", "Student Two", "DemoPass456!", 1),
        ("20261003", "Student Three", "DemoPass789!", 0),
        ("20261004", "Student Four", "DemoPass321!", 1),
    ]

    for student_id, name, password, eligible in demo_students:
        existing = connection.execute(
            "SELECT student_id FROM students WHERE student_id = ?",
            (student_id,),
        ).fetchone()

        if existing is None:
            salt, password_hash = hash_password(password)
            connection.execute("""
                INSERT INTO students (
                    student_id, student_name, password_salt,
                    password_hash, eligible, token_issued
                )
                VALUES (?, ?, ?, ?, ?, 0)
            """, (student_id, name, salt, password_hash, eligible))


def initialize_authentication():
    """Initialize student table and demo accounts."""
    connection = connect_database()
    try:
        create_students_table(connection)
        add_demo_students(connection)
        connection.commit()
    finally:
        connection.close()


def verify_student(student_id, password):
    """Verify student ID, password, and voting eligibility."""
    connection = connect_database()
    try:
        record = connection.execute("""
            SELECT password_salt, password_hash, eligible
            FROM students
            WHERE student_id = ?
        """, (student_id,)).fetchone()

        if record is None:
            return False, "Student ID or password is incorrect."

        salt, stored_hash, eligible = record
        _, entered_hash = hash_password(password, salt)

        if not hmac.compare_digest(stored_hash, entered_hash):
            return False, "Student ID or password is incorrect."

        if not eligible:
            return False, "This student is not eligible to vote."

        return True, "Authentication successful."
    finally:
        connection.close()


def issue_voting_token(student_id, password):
    """
    Authenticate and issue one random voting token per eligible student.
    A student cannot request a second token.
    """
    connection = connect_database()

    try:
        connection.execute("BEGIN IMMEDIATE")

        record = connection.execute("""
            SELECT password_salt, password_hash, eligible, token_issued
            FROM students
            WHERE student_id = ?
        """, (student_id,)).fetchone()

        if record is None:
            connection.rollback()
            return None, "Student ID or password is incorrect."

        salt, stored_hash, eligible, token_issued = record
        _, entered_hash = hash_password(password, salt)

        if not hmac.compare_digest(stored_hash, entered_hash):
            connection.rollback()
            return None, "Student ID or password is incorrect."

        if not eligible:
            connection.rollback()
            return None, "This student is not eligible to vote."

        if token_issued:
            connection.rollback()
            return None, "A voting token has already been issued."

        token = secrets.token_urlsafe(32)

        connection.execute("""
            UPDATE students
            SET token_issued = 1
            WHERE student_id = ?
        """, (student_id,))

        connection.commit()
        return token, "Voting token issued successfully."

    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    initialize_authentication()
    print("Authentication database initialized.")
