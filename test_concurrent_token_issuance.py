
"""Concurrent token issuance test for the Secure Classroom Voting System."""

import os
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import authentication


def run_concurrent_test():
    # Use a separate temporary database.
    with tempfile.TemporaryDirectory() as temp_dir:
        test_database = os.path.join(temp_dir, "concurrent_test.db")

        with patch.object(authentication, "DATABASE_NAME", test_database):
            authentication.initialize_authentication()

            start_together = threading.Barrier(2)

            def request_token():
                start_together.wait()
                return authentication.issue_voting_token(
                    "20261001", "DemoPass123!"
                )

            print("===== CONCURRENT TEST =====")

            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [
                    executor.submit(request_token),
                    executor.submit(request_token),
                ]
                results = [future.result() for future in futures]

            generated_tokens = [
                token for token, message in results if token is not None
            ]

            for token, message in results:
                print(message)
                print(f"Token generated: {token is not None}")

            print()
            print(f"Total tokens generated: {len(generated_tokens)}")

            assert len(generated_tokens) == 1, (
                "Test failed: expected exactly one token to be generated."
            )

            print("TEST PASSED")


if __name__ == "__main__":
    run_concurrent_test()
