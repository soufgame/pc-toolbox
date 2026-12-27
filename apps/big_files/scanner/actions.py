"""Actions sur les fichiers : Explorateur et corbeille (jamais de suppression directe)."""
import os
import subprocess
import sys

try:
    from send2trash import send2trash
except ImportError:  # dépendance optionnelle
    send2trash = None

_PROTECTED_NAMES = {"pagefile.sys", "hiberfil.sys", "swapfile.sys"}


class ActionError(Exception):
    """Erreur avec un message destiné à l'utilisateur."""


def open_location(path: str) -> None:
    if sys.platform != "win32":
        raise ActionError("L'ouverture de l'emplacement nécessite Windows.")
    path = os.path.normpath(path)
    if not os.path.exists(path):
        raise ActionError("Ce fichier n'existe plus.")
    # Chaîne unique : explorer exige les guillemets après la virgule.
    subprocess.Popen(f'explorer /select,"{path}"')


def _is_protected(path: str) -> bool:
    if os.path.basename(path).lower() in _PROTECTED_NAMES:
        return True
    windir = os.environ.get("SystemRoot")
    if not windir:
        return False
    prefix = os.path.normcase(os.path.abspath(windir)) + os.sep
    return os.path.normcase(os.path.abspath(path)).startswith(prefix)


def _has_recycle_bin(path: str) -> bool:
    """Sous Windows, seuls les disques fixes sont acceptés (USB/réseau : risque)."""
    if sys.platform != "win32":
        return True
    import ctypes

    drive = os.path.splitdrive(os.path.abspath(path))[0] + "\\"
    return ctypes.windll.kernel32.GetDriveTypeW(drive) == 3  # DRIVE_FIXED


def move_to_trash(path: str) -> None:
    if send2trash is None:
        raise ActionError("Le module « send2trash » est absent : rien n'a été supprimé.\n"
                          "Installez-le avec : pip install send2trash")
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        raise ActionError("Ce fichier n'existe plus.")
    if _is_protected(path):
        raise ActionError("Fichier système protégé : suppression refusée.")
    if not _has_recycle_bin(path):
        raise ActionError("Ce lecteur n'est pas un disque fixe : la corbeille n'est pas "
                          "garantie. Supprimez le fichier depuis l'Explorateur.")
    try:
        send2trash(path)
    except OSError as exc:
        raise ActionError(f"Mise à la corbeille impossible : {exc}") from exc
