
"""Tkinter voting interface for the Secure Classroom Voting System."""

import tkinter as tk
from tkinter import ttk, messagebox


class VotingInterface(ttk.Frame):
    def __init__(self, master, candidates, submit_vote=None, token=""):
        super().__init__(master, padding=26)

        self.candidates = dict(candidates)
        self.submit_vote = submit_vote
        self.selection = tk.StringVar(master, value="")
        self.busy = False
        self.submitted = False

        self.pack(fill="both", expand=True)

        ttk.Label(
            self,
            text="Secure Classroom Voting System",
            font=("Arial", 16, "bold"),
        ).pack(pady=(0, 8))

        ttk.Label(
            self,
            text="Enter your voting token and select one candidate.",
        ).pack(pady=(0, 12))

        ttk.Label(
            self,
            text="Voting Token:",
        ).pack(anchor="w")

        self.token_entry = ttk.Entry(self, width=48)
        self.token_entry.pack(fill="x", pady=(4, 14))

        options_frame = ttk.LabelFrame(
            self,
            text="Candidates",
            padding=12,
        )
        options_frame.pack(fill="x", pady=8)

        for candidate_id, candidate_name in self.candidates.items():
            ttk.Radiobutton(
                options_frame,
                text=candidate_name,
                variable=self.selection,
                value=candidate_id,
            ).pack(anchor="w", pady=5)

        self.submit_button = ttk.Button(
            self,
            text="Submit Vote",
            command=self.submit,
        )
        self.submit_button.pack(fill="x", pady=(16, 8))

        self.status_label = ttk.Label(self, text="", wraplength=350)
        self.status_label.pack(pady=4)

    def submit(self):
        if self.busy or self.submitted:
            return

        token = self.token_entry.get().strip()
        candidate_id = self.selection.get()

        if not token:
            messagebox.showwarning(
                "Missing Token",
                "Please enter your voting token.",
                parent=self,
            )
            return

        if not candidate_id:
            messagebox.showwarning(
                "No Candidate Selected",
                "Please select a candidate before submitting.",
                parent=self,
            )
            return

        confirmed = messagebox.askyesno(
            "Confirm Vote",
            "Are you sure you want to submit your vote?\n"
            "You cannot vote again after successful submission.",
            parent=self,
        )

        if not confirmed:
            return

        self.busy = True
        self.submit_button.config(state="disabled")
        self.status_label.config(text="Submitting your vote...")

        try:
            if self.submit_vote is None:
                success = False
                message = "Voting system is not connected."
            else:
                success = self.submit_vote(token, candidate_id)
                message = (
                    "Vote successfully submitted."
                    if success
                    else "Invalid token, already used token, or voting period closed."
                )

            if success:
                self.submitted = True
                self.status_label.config(text=message)
                self.token_entry.config(state="disabled")
                messagebox.showinfo(
                    "Success",
                    message,
                    parent=self,
                )
            else:
                self.status_label.config(text=message)
                self.submit_button.config(state="normal")
                messagebox.showerror(
                    "Vote Rejected",
                    message,
                    parent=self,
                )

        except Exception as exc:
            self.status_label.config(text="An error occurred.")
            self.submit_button.config(state="normal")
            messagebox.showerror(
                "Error",
                str(exc),
                parent=self,
            )

        finally:
            self.busy = False


def open_voting_window(candidates, submit_vote, token=""):
    root = tk.Tk()
    root.title("Secure Classroom Voting System")
    root.geometry("440x480")
    root.resizable(False, False)

    VotingInterface(root, candidates, submit_vote, token)
    root.mainloop()


if __name__ == "__main__":
    print("Run the voting system using main.py")
