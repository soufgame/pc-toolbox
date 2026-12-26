"""Fenêtre principale (widgets tk classiques : le thème du hub reste intact)."""
import ctypes
import re
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox
from tkinter.scrolledtext import ScrolledText

from ..repair.commands import COMMANDS
from ..repair.runner import Runner

BG, PANEL, FG, MUTED = "#17202b", "#212d3b", "#e6edf3", "#93a4b5"
ACCENT, OK, WARN, LOG_BG = "#4aa8ff", "#4cc38a", "#f0b44c", "#0f161e"
PROGRESS = re.compile(r"\d+([.,]\d+)?\s*%")


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


class WinRepairApp(tk.Toplevel):
    def __init__(self, parent=None, standalone=False):
        super().__init__(parent)
        self.standalone = standalone
        self.admin = is_admin()
        self.runner = Runner(
            lambda line: self._post(self._log, line),
            lambda i, n, c: self._post(self._step, i, n, c),
            lambda stop, fail: self._post(self._done, stop, fail))
        self._last_progress = False
        self.title("win_repair : réparation Windows")
        self.geometry("980x640")
        self.minsize(820, 560)
        self.configure(bg=BG, padx=14, pady=12)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._build()

    def _button(self, master, text, command, primary=False):
        return tk.Button(
            master, text=text, command=command, relief="flat",
            padx=12, pady=5, cursor="hand2",
            bg=ACCENT if primary else PANEL, fg=LOG_BG if primary else FG,
            activebackground=ACCENT, activeforeground=LOG_BG,
            disabledforeground=MUTED)

    def _build(self):
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", pady=(0, 10))
        tk.Label(header, text="Réparation Windows", bg=BG, fg=FG,
                 font=("Segoe UI", 16, "bold")).pack(side="left")
        if not self.admin:
            self._button(header, "Relancer en Admin",
                         self._elevate).pack(side="right")
        tk.Label(header, padx=10, pady=4, bg=OK if self.admin else WARN,
                 fg=LOG_BG,
                 text="Administrateur" if self.admin else "Non administrateur"
                 ).pack(side="right", padx=8)

        footer = tk.Frame(self, bg=BG)
        footer.pack(side="bottom", fill="x", pady=(10, 0))
        self.start_btn = self._button(
            footer, "Lancer la réparation", self._start, primary=True)
        self.start_btn.pack(side="left")
        self.stop_btn = self._button(footer, "Arrêter", self._stop)
        self.stop_btn.pack(side="left", padx=8)
        self.stop_btn.config(state="disabled")
        self.status = tk.Label(footer, text="Prêt", bg=BG, fg=MUTED)
        self.status.pack(side="right")

        self.bar = tk.Canvas(self, height=8, bg=PANEL, highlightthickness=0)
        self.bar.pack(side="bottom", fill="x", pady=(10, 0))
        self.fill = self.bar.create_rectangle(0, 0, 0, 8, fill=ACCENT, width=0)
        self.ratio = 0.0
        self.bar.bind("<Configure>", lambda _e: self._set_progress(self.ratio))

        side = tk.Frame(self, bg=PANEL, padx=10, pady=10)
        side.pack(side="left", fill="y", padx=(0, 10))
        self.choices, self.toggles = [], []
        for command in COMMANDS:
            var = tk.BooleanVar(self, value=True)
            box = tk.Checkbutton(
                side, text=command.label, variable=var, anchor="w",
                bg=PANEL, fg=FG, selectcolor=LOG_BG,
                activebackground=PANEL, activeforeground=FG)
            box.pack(fill="x", pady=2)
            self.choices.append((var, command))
            self.toggles.append(box)
        for text, value in (("Tout cocher", True), ("Tout décocher", False)):
            button = self._button(side, text, lambda v=value: self._check(v))
            button.config(bg=BG)
            button.pack(fill="x", pady=(8, 0))
            self.toggles.append(button)

        self.console = ScrolledText(
            self, bg=LOG_BG, fg=FG, font=("Consolas", 10), relief="flat",
            wrap="word", state="disabled", padx=8, pady=8)
        self.console.pack(side="left", fill="both", expand=True)

    def _post(self, func, *args):
        try:
            self.after(0, func, *args)
        except (RuntimeError, tk.TclError):
            pass  # fenêtre déjà fermée

    def _check(self, value):
        for var, _ in self.choices:
            var.set(value)

    def _log(self, line):
        progress = bool(PROGRESS.search(line))
        follow = self.console.yview()[1] >= 0.99
        self.console.config(state="normal")
        # Une progression remplace la précédente au lieu de s'empiler.
        if progress and self._last_progress:
            self.console.delete("end-2l linestart", "end-1l linestart")
        self.console.insert("end", line + "\n")
        self.console.config(state="disabled")
        if follow:
            self.console.see("end")
        self._last_progress = progress

    def _set_progress(self, ratio):
        self.ratio = ratio
        self.bar.coords(self.fill, 0, 0, self.bar.winfo_width() * ratio, 8)

    def _busy(self, busy):
        state = "disabled" if busy else "normal"
        for widget in [*self.toggles, self.start_btn]:
            widget.config(state=state)
        self.stop_btn.config(state="normal" if busy else "disabled")

    def _start(self):
        selected = [command for var, command in self.choices if var.get()]
        if not selected:
            messagebox.showinfo("win_repair", "Cochez au moins une commande.",
                                parent=self)
            return
        if not self.admin:
            messagebox.showwarning(
                "win_repair", "Ces commandes exigent les droits "
                "administrateur. Cliquez sur « Relancer en Admin ».",
                parent=self)
            return
        self._busy(True)
        self._set_progress(0)
        self.runner.start(selected)

    def _step(self, index, total, command):
        self.status.config(text=f"Étape {index}/{total} : {command.label}")
        self._set_progress((index - 1) / total)

    def _done(self, cancelled, failures):
        self._busy(False)
        if cancelled:
            text = "Arrêté par l'utilisateur"
        else:
            self._set_progress(1)
            text = (f"Terminé, {failures} étape(s) à vérifier dans le journal"
                    if failures else "Terminé sans erreur signalée")
        self.status.config(text=text)
        self._log(f"\n{text}.")

    def _confirm_stop(self):
        return messagebox.askyesno(
            "win_repair", "Interrompre une réparation peut la laisser "
            "incomplète. Arrêter quand même ?", parent=self)

    def _stop(self):
        if self.runner.running and self._confirm_stop():
            self.status.config(text="Arrêt en cours...")
            self.stop_btn.config(state="disabled")
            self.runner.stop()

    def _elevate(self):
        if self.runner.running:
            return
        if getattr(sys, "frozen", False):
            args = sys.argv[1:]
        else:
            args = [str(Path(__file__).resolve().parents[1] / "main.py")]
        try:
            result = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable,
                subprocess.list2cmdline(args), None, 1)
        except (AttributeError, OSError):
            result = 0
        if result > 32:
            self._close()
        else:
            messagebox.showerror(
                "win_repair", "Élévation refusée ou impossible.", parent=self)

    def _close(self):
        if self.runner.running:
            if not self._confirm_stop():
                return
            self.runner.stop()
        root = self.master
        self.destroy()
        if self.standalone:
            root.destroy()
