
"""Authorized result calculation and display after voting closes."""

import os
import tkinter as tk
from tkinter import messagebox, simpledialog

from encryption import decrypt_all_votes
from voting_config import CANDIDATES, voting_has_ended

ADMIN_PASSWORD_ENV = "VOTING_ADMIN_PASSWORD"


def calculate_results(now=None, encryption_key=None):
    """Decrypt and tally votes only after voting has ended."""

    if not voting_has_ended(now):
        raise RuntimeError("Results are available only after voting ends.")

    votes = decrypt_all_votes(encryption_key)

    counts = {candidate_id: 0 for candidate_id in CANDIDATES}

    for candidate_id in votes:
        if candidate_id in counts:
            counts[candidate_id] += 1

    total_votes = sum(counts.values())

    if total_votes == 0:
        winners = []
    else:
        highest = max(counts.values())
        winners = [
            candidate_id
            for candidate_id, count in counts.items()
            if count == highest
        ]

    winner_names = [CANDIDATES[cid] for cid in winners]

    return {
        "counts": counts,
        "total_votes": total_votes,
        "winners": winners,
        "winner_names": winner_names,
        "is_tie": len(winners) > 1,
    }


def show_results_window(parent=None):
    """Password-protected admin results display."""

    admin_password = os.environ.get(ADMIN_PASSWORD_ENV)

    if not admin_password:
        messagebox.showerror(
            "Admin configuration missing",
            f"Set {ADMIN_PASSWORD_ENV} before viewing results.",
            parent=parent,
        )
        return

    if not voting_has_ended():
        messagebox.showinfo(
            "Voting still open",
            "Results can be viewed only after voting ends.",
            parent=parent,
        )
        return

    entered_password = simpledialog.askstring(
        "Administrator",
        "Enter admin password:",
        show="*",
        parent=parent,
    )

    if entered_password is None:
        return

    if entered_password != admin_password:
        messagebox.showerror(
            "Access denied",
            "Incorrect admin password.",
            parent=parent,
        )
        return

    try:
        results = calculate_results()

    except Exception as exc:
        messagebox.showerror(
            "Results error",
            f"Unable to calculate results:\n{exc}",
            parent=parent,
        )
        return

    lines = [
        f"Total valid votes: {results['total_votes']}",
        "",
        "Vote count:",
    ]

    for candidate_id, name in CANDIDATES.items():
        lines.append(
            f"{name}: {results['counts'][candidate_id]}"
        )

    lines.append("")

    if results["total_votes"] == 0:
        lines.append("No votes were recorded.")

    elif results["is_tie"]:
        lines.append(
            "Tie between: " + ", ".join(results["winner_names"])
        )

    else:
        lines.append(
            "Winner: " + results["winner_names"][0]
        )

    if parent is None:
        window = tk.Tk()
    else:
        window = tk.Toplevel(parent)

    window.title("Authorized Voting Results")
    window.geometry("420x330")
    window.resizable(False, False)

    tk.Label(
        window,
        text="Final Results",
        font=("Arial", 16, "bold"),
    ).pack(pady=12)

    tk.Label(
        window,
        text="\n".join(lines),
        justify="left",
        font=("Arial", 12),
    ).pack(padx=24, anchor="w")

    tk.Button(
        window,
        text="Close",
        command=window.destroy,
    ).pack(pady=16)

    if parent is None:
        window.mainloop()


if __name__ == "__main__":
    from main import initialize_system

    initialize_system()
    show_results_window()
