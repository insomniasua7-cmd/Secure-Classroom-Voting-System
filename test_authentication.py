
"""Unit tests for the authentication module."""

import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import authentication


class AuthenticationTests(unittest.TestCase):

    def setUp(self):
        # Create a separate temporary database for each test.
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(
            self.temp_dir.name, "test_voting_system.db"
        )

        self.patcher = patch.object(
            authentication, "DATABASE_NAME", self.db_path
        )
        self.patcher.start()

        authentication.initialize_authentication()

    def tearDown(self):
        self.patcher.stop()
        self.temp_dir.cleanup()

    def test_valid_student_authentication(self):
        success, message = authentication.verify_student(
            "20261001", "DemoPass123!"
        )
        self.assertTrue(success)
        self.assertEqual(message, "Authentication successful.")

    def test_wrong_password_is_rejected(self):
        success, message = authentication.verify_student(
            "20261001", "WrongPassword"
        )
        self.assertFalse(success)
        self.assertEqual(
            message, "Student ID or password is incorrect."
        )

    def test_unknown_student_is_rejected(self):
        success, message = authentication.verify_student(
            "99999999", "DemoPass123!"
        )
        self.assertFalse(success)
        self.assertEqual(
            message, "Student ID or password is incorrect."
        )

    def test_ineligible_student_is_rejected(self):
        success, message = authentication.verify_student(
            "20261003", "DemoPass789!"
        )
        self.assertFalse(success)
        self.assertEqual(
            message, "This student is not eligible to vote."
        )

    def test_eligible_student_receives_token(self):
        token, message = authentication.issue_voting_token(
            "20261001", "DemoPass123!"
        )
        self.assertIsNotNone(token)
        self.assertEqual(
            message, "Voting token issued successfully."
        )

    def test_student_cannot_receive_second_token(self):
        authentication.issue_voting_token(
            "20261001", "DemoPass123!"
        )

        token, message = authentication.issue_voting_token(
            "20261001", "DemoPass123!"
        )

        self.assertIsNone(token)
        self.assertEqual(
            message, "A voting token has already been issued."
        )

    def test_different_students_receive_different_tokens(self):
        token1, _ = authentication.issue_voting_token(
            "20261001", "DemoPass123!"
        )
        token2, _ = authentication.issue_voting_token(
            "20261002", "DemoPass456!"
        )

        self.assertIsNotNone(token1)
        self.assertIsNotNone(token2)
        self.assertNotEqual(token1, token2)

    def test_password_is_stored_as_hash_not_plain_text(self):
        connection = sqlite3.connect(self.db_path)
        try:
            record = connection.execute(
                """
                SELECT password_salt, password_hash
                FROM students
                WHERE student_id = ?
                """,
                ("20261001",)
            ).fetchone()
        finally:
            connection.close()

        salt, stored_hash = record

        self.assertEqual(len(salt), 16)
        self.assertNotEqual(stored_hash, b"DemoPass123!")
        self.assertEqual(len(stored_hash), 32)

    def test_token_issued_status_is_saved(self):
        authentication.issue_voting_token(
            "20261001", "DemoPass123!"
        )

        connection = sqlite3.connect(self.db_path)
        try:
            record = connection.execute(
                """
                SELECT token_issued
                FROM students
                WHERE student_id = ?
                """,
                ("20261001",)
            ).fetchone()
        finally:
            connection.close()

        self.assertEqual(record[0], 1)


if __name__ == "__main__":
    unittest.main()
