
"""Main integration for the Secure Classroom Voting System."""

import tkinter as tk
from tkinter import messagebox

from authentication import connect_database
from token_security import (
    initialize_token_security,
    request_voting_token,
    hash_token,
)
from encryption import initialize_encryption, encrypt_vote
from voting_interface import open_voting_window
from voting_config import (
    CANDIDATES,
    voting_is_open,
    utc_now,
    as_utc,
)


def initialize_system():
    """Initialize authentication, tokens, encrypted ballots, and key."""
    initialize_token_security()
    initialize_encryption()


def cast_vote(token, candidate_id, now=None, encryption_key=None):
    """Validate token and save encrypted vote atomically."""

    moment = as_utc(now or utc_now())

    if not voting_is_open(moment):
        return False

    if candidate_id not in CANDIDATES:
        return False

    if not isinstance(token, str) or not token.strip():
        return False

    token_digest = hash_token(token.strip())
    encrypted_payload = encrypt_vote(candidate_id, encryption_key)
    created_at = moment.isoformat()

    connection = connect_database()

    try:
        connection.execute("BEGIN IMMEDIATE")

        token_row = connection.execute("""
            SELECT used
            FROM voting_tokens
            WHERE token_hash = ?
        """, (token_digest,)).fetchone()

        if token_row is None or token_row[0] != 0:
            connection.rollback()
            return False

        connection.execute("""
            INSERT INTO encrypted_votes (encrypted_vote, created_at)
            VALUES (?, ?)
        """, (encrypted_payload, created_at))

        updated = connection.execute("""
            UPDATE voting_tokens
            SET used = 1
            WHERE token_hash = ? AND used = 0
        """, (token_digest,)).rowcount

        if updated != 1:
            connection.rollback()
            return False

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def launch_login(parent):
    """Open student login and safely preserve an issued token."""

    issued_token = None

    login_window = tk.Toplevel(parent)
    login_window.title("Student Login")
    login_window.geometry("440x300")
    login_window.resizable(False, False)

    frame = tk.Frame(login_window, padx=24, pady=24)
    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="Student Login",
        font=("Arial", 16, "bold"),
    ).pack(pady=(0, 12))

    tk.Label(frame, text="Student ID").pack(anchor="w")

    student_entry = tk.Entry(frame)
    student_entry.pack(fill="x", pady=(3, 10))

    tk.Label(frame, text="Password").pack(anchor="w")

    password_entry = tk.Entry(frame, show="*")
    password_entry.pack(fill="x", pady=(3, 12))

    tk.Label(
        frame,
        text="Voting period (Saudi time):\n"
             "29 Nov 2026, 3:00 AM – 30 Dec 2026, 11:59 PM",
        fg="#555555",
    ).pack(pady=(0, 10))

    def show_token_window():
        """Display the same issued token without requesting another one."""

        login_window.withdraw()

        token_window = tk.Toplevel(login_window)
        token_window.title("Your Voting Token")
        token_window.geometry("440x250")
        token_window.resizable(False, False)

        tk.Label(
            token_window,
            text="Your voting token was generated successfully.",
            font=("Arial", 11, "bold"),
            wraplength=380,
        ).pack(pady=(20, 10))

        tk.Label(
            token_window,
            text="Copy this token. It will be needed on the voting screen:",
        ).pack(pady=5)

        token_entry = tk.Entry(
            token_window,
            width=48,
            justify="center",
        )
        token_entry.pack(padx=20, pady=8)
        token_entry.insert(0, issued_token)
        token_entry.config(state="readonly")

        def copy_token(show_message=True):
            token_window.clipboard_clear()
            token_window.clipboard_append(issued_token)
            token_window.update()

            if show_message:
                messagebox.showinfo(
                    "Copied",
                    "Your voting token has been copied.",
                    parent=token_window,
                )

        def continue_to_vote():
            copy_token(show_message=False)

            token_window.destroy()
            login_window.destroy()
            parent.destroy()

            open_voting_window(CANDIDATES, cast_vote, "")

        def close_token_window():
            token_window.destroy()
            login_window.deiconify()

        tk.Button(
            token_window,
            text="Copy Token",
            command=copy_token,
        ).pack(fill="x", padx=30, pady=5)

        tk.Button(
            token_window,
            text="Continue to Voting",
            command=continue_to_vote,
        ).pack(fill="x", padx=30, pady=5)

        token_window.protocol(
            "WM_DELETE_WINDOW",
            close_token_window,
        )

    def close_login():
        if issued_token is not None:
            show_token_window()
        else:
            login_window.destroy()
            parent.deiconify()

    login_window.protocol("WM_DELETE_WINDOW", close_login)

    def login():
        nonlocal issued_token

        if issued_token is not None:
            show_token_window()
            return

        student_id = student_entry.get().strip()
        password = password_entry.get()

        if not student_id or not password:
            messagebox.showerror(
                "Missing information",
                "Enter your student ID and password.",
                parent=login_window,
            )
            return

        if not voting_is_open():
            messagebox.showerror(
                "Voting closed",
                "Voting is not currently open.",
                parent=login_window,
            )
            return

        token, message = request_voting_token(student_id, password)

        if token is None:
            messagebox.showerror(
                "Login failed",
                message,
                parent=login_window,
            )
            return

        issued_token = token
        show_token_window()

    tk.Button(
        frame,
        text="Login and Vote",
        command=login,
    ).pack(fill="x", ipady=5)

    student_entry.focus_set()


def launch_main_menu():
    """Display the student and administrator main menu."""

    root = tk.Tk()
    root.title("Secure Classroom Voting System")
    root.geometry("460x340")
    root.resizable(False, False)

    frame = tk.Frame(root, padx=30, pady=25)
    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="Secure Classroom Voting System",
        font=("Arial", 16, "bold"),
    ).pack(pady=(10, 8))

    tk.Label(
        frame,
        text="Welcome! Choose your role:",
        font=("Arial", 11),
    ).pack(pady=(0, 20))

    tk.Button(
        frame,
        text="Student Login",
        font=("Arial", 12),
        command=lambda: (
            root.withdraw(),
            launch_login(root),
        ),
    ).pack(fill="x", ipady=10, pady=8)

    def open_admin_results():
        from results import show_results_window
        show_results_window(root)

    tk.Button(
        frame,
        text="Administrator - View Results",
        font=("Arial", 12),
        command=open_admin_results,
    ).pack(fill="x", ipady=10, pady=8)

    tk.Label(
        frame,
        text="Results are available only after voting closes.",
        fg="#555555",
    ).pack(pady=(15, 0))

    root.mainloop()


if __name__ == "__main__":
    initialize_system()
    launch_main_menu()
