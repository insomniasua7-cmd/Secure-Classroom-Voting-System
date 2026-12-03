
"""Token security tests for the Secure Classroom Voting System."""

import os
import sqlite3
import tempfile
from unittest.mock import patch

import authentication
import token_security


def run_token_security_tests():

    # Use a temporary database.
    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = os.path.join(
            temp_dir, "token_security_test.db"
        )

        with patch.object(authentication, "DATABASE_NAME", database_path):
            token_security.initialize_token_security()

            print("===== TOKEN SECURITY TESTING =====")

            # Test 1: Valid Token
            print("\nTest 1: Valid Token")

            valid_token, message = token_security.request_voting_token(
                "20261001", "DemoPass123!"
            )

            assert valid_token is not None

            result, validation_message = token_security.validate_token(
                valid_token
            )

            print(validation_message)
            print(f"Result: {result}")
            assert result is True

            # Test 2: Invalid Token
            print("\nTest 2: Invalid Token")

            result, validation_message = token_security.validate_token(
                "this-is-not-a-valid-token"
            )

            print(validation_message)
            print(f"Result: {result}")
            assert result is False

            # Test 3: Previously Used Token
            print("\nTest 3: Previously Used Token")

            used_token, message = token_security.request_voting_token(
                "20261002", "DemoPass456!"
            )

            assert used_token is not None

            token_security.validate_token(used_token)

            result, validation_message = token_security.validate_token(
                used_token
            )

            print(validation_message)
            print(f"Result: {result}")
            assert result is False

            # Test 4: Secure Hash Storage
            print("\nTest 4: Secure Hash Storage")

            storage_token, message = token_security.request_voting_token(
                "20261004", "DemoPass321!"
            )

            assert storage_token is not None

            expected_hash = token_security.hash_token(storage_token)

            connection = sqlite3.connect(database_path)

            try:
                record = connection.execute(
                    """
                    SELECT token_hash
                    FROM voting_tokens
                    WHERE token_hash = ?
                    """,
                    (expected_hash,)
                ).fetchone()

                original_token_record = connection.execute(
                    """
                    SELECT token_hash
                    FROM voting_tokens
                    WHERE token_hash = ?
                    """,
                    (storage_token,)
                ).fetchone()

            finally:
                connection.close()

            hash_stored = record is not None
            original_stored = original_token_record is not None
            hash_length = len(record[0]) if record else 0

            print(f"SHA-256 hash stored: {hash_stored}")
            print(f"Original token stored: {original_stored}")
            print(f"Hash length: {hash_length}")

            assert hash_stored is True
            assert original_stored is False
            assert hash_length == 64

            print("\n===== ALL TESTS PASSED =====")


if __name__ == "__main__":
    run_token_security_tests()
