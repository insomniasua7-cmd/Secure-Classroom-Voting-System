
"""Automated tests for the Secure Classroom Voting System."""

import os
import tempfile
import threading
import unittest
from datetime import datetime, timezone

import authentication
import encryption
import main
import token_security
import results
import voting_config


OPEN_TIME = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
AFTER_END = datetime(2026, 12, 31, 0, 0, tzinfo=timezone.utc)

class SecureVotingSystemTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        self.original_database = authentication.DATABASE_NAME
        self.original_key_file = encryption.DEFAULT_KEY_FILE
        self.original_env_key = os.environ.get(
            encryption.KEY_ENVIRONMENT_VARIABLE
        )

        authentication.DATABASE_NAME = os.path.join(
            self.temp_dir.name,
            "test_voting.db",
        )

        encryption.DEFAULT_KEY_FILE = os.path.join(
            self.temp_dir.name,
            "test_encryption.key",
        )

        os.environ.pop(encryption.KEY_ENVIRONMENT_VARIABLE, None)

        main.initialize_system()

    def tearDown(self):
        authentication.DATABASE_NAME = self.original_database
        encryption.DEFAULT_KEY_FILE = self.original_key_file

        if self.original_env_key is None:
            os.environ.pop(encryption.KEY_ENVIRONMENT_VARIABLE, None)
        else:
            os.environ[encryption.KEY_ENVIRONMENT_VARIABLE] = (
                self.original_env_key
            )

        self.temp_dir.cleanup()

    def get_token(self, student_id="20261001", password="DemoPass123!"):
        token, message = token_security.request_voting_token(
            student_id,
            password,
        )
        self.assertIsNotNone(token, message)
        return token

    def test_eligible_student_can_login_and_get_token(self):
        token, message = token_security.request_voting_token(
            "20261001",
            "DemoPass123!",
        )
        self.assertIsNotNone(token)
        self.assertTrue(message)

    def test_ineligible_student_cannot_get_token(self):
        token, message = token_security.request_voting_token(
            "20261003",
            "DemoPass789!",
        )
        self.assertIsNone(token)
        self.assertIn("eligible", message.lower())

    def test_student_cannot_get_second_token(self):
        token1 = self.get_token()
        token2, message = token_security.request_voting_token(
            "20261001",
            "DemoPass123!",
        )
        self.assertIsNotNone(token1)
        self.assertIsNone(token2)
        self.assertIn("already", message.lower())

    def test_token_hash_stored_not_plain_token(self):
        token = self.get_token()
        token_digest = token_security.hash_token(token)

        connection = authentication.connect_database()
        try:
            rows = connection.execute(
                "SELECT token_hash FROM voting_tokens"
            ).fetchall()
        finally:
            connection.close()

        stored_hashes = [row[0] for row in rows]

        self.assertIn(token_digest, stored_hashes)
        self.assertNotIn(token, stored_hashes)
        self.assertEqual(len(token_digest), 64)

    def test_valid_vote_is_encrypted_and_saved(self):
        token = self.get_token()

        success = main.cast_vote(
            token,
            "1",
            now=OPEN_TIME,
        )

        self.assertTrue(success)

        stored_votes = encryption.get_encrypted_votes()
        self.assertEqual(len(stored_votes), 1)
        self.assertNotEqual(stored_votes[0], "1")

        decrypted_votes = encryption.decrypt_all_votes()
        self.assertEqual(decrypted_votes, ["1"])

    def test_token_cannot_vote_twice(self):
        token = self.get_token()

        first_vote = main.cast_vote(token, "1", now=OPEN_TIME)
        second_vote = main.cast_vote(token, "2", now=OPEN_TIME)

        self.assertTrue(first_vote)
        self.assertFalse(second_vote)
        self.assertEqual(len(encryption.get_encrypted_votes()), 1)

    def test_invalid_token_rejected(self):
        success = main.cast_vote(
            "not-a-valid-token",
            "1",
            now=OPEN_TIME,
        )
        self.assertFalse(success)
        self.assertEqual(len(encryption.get_encrypted_votes()), 0)

    def test_invalid_candidate_rejected(self):
        token = self.get_token()

        success = main.cast_vote(
            token,
            "999",
            now=OPEN_TIME,
        )

        self.assertFalse(success)
        self.assertEqual(len(encryption.get_encrypted_votes()), 0)

    def test_vote_rejected_after_deadline(self):
        token = self.get_token()

        success = main.cast_vote(
            token,
            "1",
            now=AFTER_END,
        )

        self.assertFalse(success)
        self.assertEqual(len(encryption.get_encrypted_votes()), 0)

    def test_vote_rejected_at_exact_end_time(self):
        token = self.get_token()

        success = main.cast_vote(
            token,
            "1",
            now=voting_config.VOTING_END,
        )

        self.assertFalse(success)

    def test_results_not_available_before_end(self):
        with self.assertRaises(RuntimeError):
            results.calculate_results(now=OPEN_TIME)

    def test_results_and_tie_calculated_after_deadline(self):
        token1 = self.get_token("20261001", "DemoPass123!")
        token2 = self.get_token("20261002", "DemoPass456!")

        self.assertTrue(main.cast_vote(token1, "1", now=OPEN_TIME))
        self.assertTrue(main.cast_vote(token2, "2", now=OPEN_TIME))

        calculated = results.calculate_results(now=AFTER_END)

        self.assertEqual(calculated["total_votes"], 2)
        self.assertEqual(calculated["counts"]["1"], 1)
        self.assertEqual(calculated["counts"]["2"], 1)
        self.assertTrue(calculated["is_tie"])
        self.assertEqual(set(calculated["winners"]), {"1", "2"})

    def test_concurrent_use_of_same_token_only_one_vote_succeeds(self):
        token = self.get_token()
        outcomes = []
        outcomes_lock = threading.Lock()

        def attempt(candidate_id):
            outcome = main.cast_vote(
                token,
                candidate_id,
                now=OPEN_TIME,
            )
            with outcomes_lock:
                outcomes.append(outcome)

        threads = [
            threading.Thread(target=attempt, args=("1",)),
            threading.Thread(target=attempt, args=("2",)),
        ]

        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join()

        self.assertEqual(outcomes.count(True), 1)
        self.assertEqual(outcomes.count(False), 1)
        self.assertEqual(len(encryption.get_encrypted_votes()), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
