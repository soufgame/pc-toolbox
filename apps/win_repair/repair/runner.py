"""Exécution séquentielle et annulable des commandes (sans Tkinter)."""
import codecs
import os
import re
import subprocess
import threading

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
REBOOT_REQUIRED = 3010


def system_exe(name):
    """Chemin complet dans System32 (Sysnative si Python 32 bits)."""
    root = os.environ.get("SystemRoot", r"C:\Windows")
    for folder in ("Sysnative", "System32"):
        path = os.path.join(root, folder, name)
        if os.path.isfile(path):
            return path
    return name


class Runner:
    def __init__(self, on_line, on_step, on_done):
        """Les callbacks sont appelés depuis le thread de travail."""
        self.on_line = on_line
        self.on_step = on_step
        self.on_done = on_done
        self._cancel = threading.Event()
        self._lock = threading.Lock()
        self._process = None
        self._thread = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self, commands):
        if self.running:
            return
        self._cancel.clear()
        self._thread = threading.Thread(
            target=self._run, args=(list(commands),), daemon=True)
        self._thread.start()

    def stop(self):
        """Annule la séquence et termine l'arbre du processus en cours."""
        self._cancel.set()
        with self._lock:
            process = self._process
        if process is None or process.poll() is not None:
            return
        try:
            if os.name == "nt":
                subprocess.run(
                    [system_exe("taskkill.exe"), "/PID", str(process.pid),
                     "/T", "/F"],
                    capture_output=True, creationflags=NO_WINDOW, timeout=15)
            else:
                process.kill()
        except (OSError, subprocess.SubprocessError) as exc:
            self.on_line(f"Arrêt impossible : {exc}")

    def _run(self, commands):
        failures = 0
        total = len(commands)
        try:
            for index, command in enumerate(commands, 1):
                if self._cancel.is_set():
                    break
                self.on_step(index, total, command)
                self.on_line(f"\n> {' '.join(command.args)}")
                try:
                    code = self._execute(command)
                except OSError as exc:
                    failures += 1
                    self.on_line(f"Lancement impossible : {exc}")
                    continue
                if self._cancel.is_set():
                    break
                if code == REBOOT_REQUIRED:
                    self.on_line("Terminé. Redémarrage requis, non déclenché : "
                                 "redémarrez quand vous le souhaitez.")
                elif code != 0:
                    failures += 1
                    self.on_line(f"Terminé avec le code {code}.")
                else:
                    self.on_line("Terminé (code 0).")
        finally:
            self.on_done(self._cancel.is_set(), failures)

    def _execute(self, command):
        with self._lock:
            if self._cancel.is_set():
                return None
            process = self._process = subprocess.Popen(
                [system_exe(command.args[0]), *command.args[1:]],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        decoder = codecs.getincrementaldecoder(command.encoding)("replace")
        pending = ""
        with process:
            while True:
                chunk = process.stdout.read1(4096)
                pending += decoder.decode(chunk, final=not chunk)
                # \r sert aux pourcentages de progression.
                *lines, pending = re.split(r"[\r\n]+", pending)
                if not chunk:
                    lines.append(pending)
                for line in lines:
                    line = line.replace("\x00", "").replace("\ufeff", "")
                    if line.strip():
                        self.on_line(line.rstrip())
                if not chunk:
                    break
        return process.returncode
