
"""AES-GCM encryption for the Secure Classroom Voting System."""

import os
import base64
import secrets
import sqlite3
from datetime import datetime, timezone

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from authentication import connect_database

KEY_ENVIRONMENT_VARIABLE = "VOTING_ENCRYPTION_KEY"
DEFAULT_KEY_FILE = "encryption.key"
NONCE_SIZE = 12
KEY_SIZE = 32
ASSOCIATED_DATA = b"secure-classroom-vote:v1"


class EncryptionError(Exception):
    """Raised when vote encryption or decryption fails."""


def _decode_key(encoded_key):
    try:
        key = base64.urlsafe_b64decode(encoded_key.encode("ascii"))
    except Exception as exc:
        raise EncryptionError("Invalid encryption key encoding.") from exc

    if len(key) != KEY_SIZE:
        raise EncryptionError("Encryption key must be 32 bytes (AES-256).")

    return key


def generate_encryption_key():
    """Generate a new AES-256 key encoded as URL-safe Base64."""
    return base64.urlsafe_b64encode(
        secrets.token_bytes(KEY_SIZE)
    ).decode("ascii")


def load_or_create_key():
    """Load key from environment or local key file; create if missing."""
    env_key = os.environ.get(KEY_ENVIRONMENT_VARIABLE)
    if env_key:
        return _decode_key(env_key)

    if os.path.exists(DEFAULT_KEY_FILE):
        with open(DEFAULT_KEY_FILE, "r", encoding="utf-8") as file:
            return _decode_key(file.read().strip())

    new_key = generate_encryption_key()

    try:
        # Exclusive creation avoids overwriting an existing key.
        with open(DEFAULT_KEY_FILE, "x", encoding="utf-8") as file:
            file.write(new_key)
    except FileExistsError:
        # Another process may have created it at the same time.
        with open(DEFAULT_KEY_FILE, "r", encoding="utf-8") as file:
            return _decode_key(file.read().strip())

    return _decode_key(new_key)


def _key_bytes(key=None):
    if key is None:
        return load_or_create_key()

    if isinstance(key, str):
        return _decode_key(key)

    if isinstance(key, bytes):
        if len(key) != KEY_SIZE:
            raise EncryptionError("Encryption key must be 32 bytes.")
        return key

    raise EncryptionError("Unsupported encryption key format.")


def encrypt_vote(candidate_id, key=None):
    """Encrypt candidate ID with AES-256-GCM."""
    if not isinstance(candidate_id, str) or not candidate_id:
        raise EncryptionError("Candidate ID must be a non-empty string.")

    try:
        actual_key = _key_bytes(key)
        nonce = secrets.token_bytes(NONCE_SIZE)
        ciphertext = AESGCM(actual_key).encrypt(
            nonce,
            candidate_id.encode("utf-8"),
            ASSOCIATED_DATA,
        )
        payload = nonce + ciphertext
        return base64.urlsafe_b64encode(payload).decode("ascii")
    except EncryptionError:
        raise
    except Exception as exc:
        raise EncryptionError("Unable to encrypt vote.") from exc


def decrypt_vote(encrypted_vote, key=None):
    """Decrypt and authenticate one encrypted ballot."""
    try:
        payload = base64.urlsafe_b64decode(encrypted_vote.encode("ascii"))

        if len(payload) <= NONCE_SIZE:
            raise EncryptionError("Encrypted vote is incomplete.")

        nonce = payload[:NONCE_SIZE]
        ciphertext = payload[NONCE_SIZE:]

        actual_key = _key_bytes(key)
        plaintext = AESGCM(actual_key).decrypt(
            nonce,
            ciphertext,
            ASSOCIATED_DATA,
        )

        return plaintext.decode("utf-8")

    except EncryptionError:
        raise
    except (InvalidTag, ValueError, UnicodeDecodeError) as exc:
        raise EncryptionError("Vote decryption/authentication failed.") from exc
    except Exception as exc:
        raise EncryptionError("Unable to decrypt vote.") from exc


def create_votes_table():
    """Create a ballot table with no student identity column."""
    connection = connect_database()
    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS encrypted_votes (
                vote_id INTEGER PRIMARY KEY AUTOINCREMENT,
                encrypted_vote TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        connection.commit()
    finally:
        connection.close()


def store_encrypted_vote(candidate_id, key=None, created_at=None):
    """Encrypt and store a ballot (standalone helper)."""
    encrypted_payload = encrypt_vote(candidate_id, key)
    timestamp = created_at or datetime.now(timezone.utc).isoformat()

    connection = connect_database()
    try:
        connection.execute("""
            INSERT INTO encrypted_votes (encrypted_vote, created_at)
            VALUES (?, ?)
        """, (encrypted_payload, timestamp))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_encrypted_votes():
    """Return stored encrypted ballot payloads only."""
    connection = connect_database()
    try:
        rows = connection.execute("""
            SELECT encrypted_vote
            FROM encrypted_votes
            ORDER BY vote_id
        """).fetchall()
        return [row[0] for row in rows]
    finally:
        connection.close()


def decrypt_all_votes(key=None):
    """Decrypt all ballots for authorized result calculation."""
    return [
        decrypt_vote(payload, key)
        for payload in get_encrypted_votes()
    ]


def initialize_encryption():
    """Initialize encrypted ballot table and ensure key is available."""
    create_votes_table()
    load_or_create_key()


if __name__ == "__main__":
    initialize_encryption()
    print("Encryption initialized.")
