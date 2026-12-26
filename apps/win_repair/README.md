# win_repair

Diagnostic et réparation Windows pour PcToolBox. Python 3.8+ avec Tkinter, sans dépendance externe.

## Lancement
Depuis le dossier **parent** de `win_repair/` :

    python -m win_repair.main

Les commandes exigent les droits administrateur (bouton « Relancer en Admin »).

## Intégration au hub

    from win_repair.main import launch
    launch(parent=fenetre_du_hub)

La relance en administrateur ouvre `win_repair` seul, et le hub reste ouvert
(avec un hub compilé en .exe, c'est le hub entier qui est relancé).

## Tests

    python -m unittest discover -s win_repair/tests -t .

## À savoir
- Aucun redémarrage n'est déclenché (DISM reçoit `/NoRestart`).
- La séquence peut être longue. `RestoreHealth` peut avoir besoin d'Internet (Windows Update).
- « Arrêter » force la fin du processus. Le service de maintenance Windows peut
  poursuivre brièvement son travail en arrière-plan.
