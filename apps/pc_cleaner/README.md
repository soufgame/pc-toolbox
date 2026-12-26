# pc-cleaner (« Mon PC propre »)

Application desktop Windows ultra-simple pour libérer de l'espace **sans risque**, pensée pour les **utilisateurs débutants**.  
Développée à **100 % avec la bibliothèque standard Python** (zéro dépendance externe, aucun `pip install`).

## Prérequis

- Windows 10 ou Windows 11
- Python 3.10 ou supérieur

## Lancer l'application

Depuis le dossier `pc-cleaner/` :

```bash
python main.py
```

## Lancer les tests unitaires

Les tests sont totalement isolés et utilisent uniquement des dossiers temporaires factices :

```bash
python -m unittest discover -s tests -v
```

## Ce que l'application nettoie (liste blanche stricte)

1. **Corbeille** : éléments déjà supprimés par l'utilisateur (`SHQueryRecycleBinW` / `SHEmptyRecycleBinW` via `ctypes`).
2. **Fichiers temporaires** : contenu non verrouillé de `%TEMP%` et `C:\Windows\Temp`.
3. **Anciens installateurs** : uniquement les fichiers `.exe` et `.msi` de **plus de 30 jours** placés directement dans le dossier `Téléchargements` (`Downloads`). Les sous-dossiers ne sont pas parcourus.

### Garanties de sécurité

- **Jamais** de suppression dans `Documents`, `Images`, `Bureau`, `Vidéos` ou `Musique`.
- Chaque suppression passe par `is_safe_path(target, allowed_root)` (`resolve()` + `is_relative_to()`), refuse les racines et ignore les liens symboliques / jonctions NTFS.
- Les fichiers verrouillés par Windows ou un programme en cours d'utilisation sont ignorés silencieusement (`PermissionError`, `OSError`) sans jamais faire planter l'application.
- Aucun scan ni nettoyage n'est exécuté sur le thread principal de l'interface graphique (`threading.Thread` daemon + `queue.Queue` + `root.after(100, ...)`).

## Structure du projet

```text
pc-cleaner/
├── README.md
├── main.py
├── cleaner/
│   ├── __init__.py
│   ├── config.py
│   ├── models.py
│   ├── safety.py
│   ├── system_info.py
│   ├── modules/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── recycle_bin.py
│   │   ├── temp_files.py
│   │   └── old_installers.py
│   ├── engine.py
│   └── worker.py
├── ui/
│   ├── __init__.py
│   └── app.py
└── tests/
    ├── __init__.py
    └── test_engine.py
```
