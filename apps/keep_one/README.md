# Libérer mes photos en double (`photo-dedup`)

Application de bureau Windows simple et rassurante pour repérer et nettoyer les photos et vidéos copiées plusieurs fois, développée **100 % avec la bibliothèque standard Python** (aucune installation externe, zéro dépendance).

## Pourquoi c'est sûr ?

- **Au moins 1 copie est toujours conservée** dans chaque groupe de photos identiques (par défaut la plus récente, ou la plus ancienne selon votre choix).
- **Envoi vers la Corbeille Windows** uniquement (`SHFileOperationW` avec `FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT`) : vos fichiers ne sont jamais supprimés définitivement.
- **Protection stricte des chemins** : chaque fichier traité est validé dans le dossier choisi (`is_safe_path`), les liens symboliques et jonctions sont refusés, et si la copie originale a disparu entre l'analyse et le nettoyage, tout le groupe est laissé intact.
- **Gestion douce des fichiers verrouillés** : les erreurs de permission ou fichiers en cours d'utilisation sont ignorés sans bloquer l'application.

## Comment lancer l'application

Prérequis : Windows 10 ou 11 avec Python 3.10+.

```powershell
cd photo-dedup
python main.py
```

1. Cliquez sur **« Choisir un dossier »**.
2. Choisissez **« Garder la plus récente »** ou **« Garder la plus ancienne »**.
3. Cliquez sur **« Trouver les photos identiques »**.
4. Vérifiez la liste (vous pouvez aussi cliquer sur **« Garder ce fichier »** ou double-cliquer pour ouvrir une photo).
5. Cliquez sur **« Nettoyer les doubles »** pour envoyer les copies en trop dans la Corbeille Windows.

## Lancer les tests unitaires

Les tests sont totalement isolés dans des dossiers temporaires et n'envoient rien dans votre vraie Corbeille :

```powershell
cd photo-dedup
python -m unittest discover -s tests -v
```

## Architecture

```text
photo-dedup
├── README.md
├── main.py                  # Point d'entrée (lance l'application GUI)
├── dedup
│   ├── __init__.py
│   ├── config.py            # Extensions photo/vidéo autorisées, BUFFER_SIZE = 8192, dossiers ignorés
│   ├── models.py            # Dataclasses (PhotoFile, DuplicateGroup, ScanReport, CleanReport, ProgressEvent)
│   ├── safety.py            # Garde-fou is_safe_path() + validation qu'il reste au moins 1 copie
│   ├── scanner.py           # os.scandir() avec pile explicite + pré-groupement par taille
│   ├── hasher.py            # SHA-256 en streaming (8 Ko, memoryview, readinto)
│   ├── recycle.py           # Envoi sécurisé vers la Corbeille Windows via ctypes (SHFileOperationW)
│   ├── engine.py            # Orchestrateur (scan_duplicates, clean_duplicates, sélection de la copie à garder)
│   └── worker.py            # Thread daemon + queue.Queue pour Tkinter
├── ui
│   ├── __init__.py
│   └── app.py               # Interface Tkinter épurée, claire et rassurante
└── tests
    ├── __init__.py
    └── test_engine.py       # Tests unitaires isolés (dossiers temporaires factices)
```
