"""Liste ordonnée des commandes de réparation (aucune ne redémarre le PC)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class RepairCommand:
    id: str
    label: str
    args: tuple
    encoding: str = "cp850"


def _dism(cid, label, action):
    # /NoRestart : interdit à DISM de redémarrer la machine.
    return RepairCommand(
        cid, label,
        ("DISM.exe", "/Online", "/Cleanup-Image", action, "/NoRestart"))


# sfc.exe écrit en UTF-16 LE quand sa sortie est redirigée.
COMMANDS = (
    _dism("dism_check", "DISM : vérification rapide", "/CheckHealth"),
    _dism("dism_scan", "DISM : analyse approfondie", "/ScanHealth"),
    _dism("dism_restore", "DISM : réparation de l'image", "/RestoreHealth"),
    RepairCommand("sfc_scan", "SFC : analyse et réparation",
                  ("sfc.exe", "/scannow"), "utf-16-le"),
    RepairCommand("sfc_verify", "SFC : vérification seule",
                  ("sfc.exe", "/verifyonly"), "utf-16-le"),
    _dism("dism_cleanup", "DISM : nettoyage des composants",
          "/StartComponentCleanup"),
    _dism("dism_analyze", "DISM : analyse du magasin de composants",
          "/AnalyzeComponentStore"),
    RepairCommand("chkdsk_scan", "CHKDSK : analyse en ligne de C:",
                  ("chkdsk.exe", "C:", "/scan")),
    _dism("dism_final", "DISM : vérification finale", "/CheckHealth"),
)
