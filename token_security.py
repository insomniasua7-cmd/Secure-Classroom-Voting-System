
"""Secure token issuance, hash storage, and validation."""

import hashlib
import hmac
import secrets

from authentication import (
    connect_database,
    initialize_authentication,
    hash_password,
)


def hash_token(token):
    """Hash a token with SHA-256."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_tokens_table():
    """Create the token table."""
    connection = connect_database()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS voting_tokens (
                token_hash TEXT PRIMARY KEY,
                used INTEGER NOT NULL DEFAULT 0
                    CHECK (used IN (0, 1))
            )
        """)

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def request_voting_token(student_id, password):
    """
    Authenticate and issue a token.
    Token hash insertion and student token-issued flag update are atomic.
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
        token_digest = hash_token(token)

        connection.execute("""
            INSERT INTO voting_tokens (token_hash, used)
            VALUES (?, 0)
        """, (token_digest,))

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


def validate_token(token):
    """
    Validate and consume token in standalone demonstration mode.

    The integrated main.cast_vote function should be used to consume
    a token together with saving the encrypted vote atomically.
    """
    if not isinstance(token, str) or not token:
        return False, "Invalid voting token."

    token_digest = hash_token(token)
    connection = connect_database()

    try:
        connection.execute("BEGIN IMMEDIATE")

        record = connection.execute("""
            SELECT used
            FROM voting_tokens
            WHERE token_hash = ?
        """, (token_digest,)).fetchone()

        if record is None:
            connection.rollback()
            return False, "Invalid voting token."

        if record[0] == 1:
            connection.rollback()
            return False, "Voting token has already been used."

        connection.execute("""
            UPDATE voting_tokens
            SET used = 1
            WHERE token_hash = ? AND used = 0
        """, (token_digest,))

        connection.commit()
        return True, "Voting token accepted."

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def initialize_token_security():
    initialize_authentication()
    create_tokens_table()


if __name__ == "__main__":
    initialize_token_security()
    print("Token security initialized.")
