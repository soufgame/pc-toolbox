# big_files : détecteur de gros fichiers

Module PcToolBox (Python 3.10+, Windows) qui liste les 20, 50 ou 100 plus gros fichiers d'un dossier,
avec filtres, tri par colonne, ouverture dans l'Explorateur et mise à la corbeille.

## Installation
Extraire l'archive dans `apps/` pour obtenir `apps/big_files/`. Dépendance optionnelle,
nécessaire uniquement pour la corbeille :

    pip install send2trash

## Lancement autonome
    cd apps
    python -m big_files.main
ou `python big_files/main.py`.

## Intégration au hub
    from apps.big_files import create_frame

    frame = create_frame(container, on_back=show_hub)   # show_hub : votre fonction
    frame.pack(fill="both", expand=True)

Sans `on_back`, le bouton « Retour au Hub » est masqué. « Retour » interrompt l'analyse en cours ;
le hub peut ensuite masquer ou détruire le cadre.

## Tests
Depuis `apps/` :

    python -m unittest discover -s big_files -t .

## Bon à savoir
- Liens symboliques et jonctions sont ignorés ; les éléments inaccessibles sont comptés.
- La corbeille est refusée pour les clés USB, lecteurs réseau, le dossier Windows et les fichiers d'échange.
- Un fichier trop gros pour la corbeille peut être supprimé définitivement par Windows.
- Les fichiers OneDrive « en ligne uniquement » affichent leur taille réelle sans occuper le disque.
- L'espace n'est libéré qu'après avoir vidé la corbeille.
