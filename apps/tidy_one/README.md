# TidyOne — Ranger mon dossier

Sous-application Python/Tkinter autonome pour PC Toolbox. Elle analyse un dossier, propose un aperçu, classe les fichiers reconnus dans des sous-dossiers (Images, Documents, Videos, Audio, Archives, Code, Installers) et permet d'annuler le dernier rangement.

## Prérequis

- Windows 10/11 (également compatible avec les autres systèmes supportant Tkinter)
- Python 3.10 ou plus récent
- Aucune dépendance tierce : bibliothèque standard uniquement.

## Installation dans PC Toolbox

Extrayez le contenu de `tidy_one.zip` à la racine du projet `pc-toolbox`, en fusionnant le dossier `apps/` existant. Vous devez obtenir `pc-toolbox/apps/tidy_one/`.

## Lancement autonome

Depuis la racine de `pc-toolbox` :

```bash
python -m apps.tidy_one.main
```

Ou depuis le dossier `apps/tidy_one` :

```bash
python main.py
```

Pour le lancement direct depuis ce dossier, si l'import relatif échoue, utilisez la commande recommandée depuis la racine du projet.

## Tests

Depuis la racine de `pc-toolbox` :

```bash
python -m unittest apps.tidy_one.tests.test_engine -v
```

## Intégration dans `hub/registry.py`

TidyOne expose `TidyOneApp(parent, on_back)`. Ajoutez exactement l'entrée suivante dans le registre de vos sous-applications (adaptez uniquement la structure englobante si votre registre utilise un autre conteneur) :

```python
{
    "id": "tidy_one",
    "name": "TidyOne",
    "description": "Ranger mon dossier",
    "icon": "folder-symlink",
    "app_class": "apps.tidy_one.ui.app:TidyOneApp",
},
```

Si votre registre attend une classe Python plutôt qu'un chemin d'import, utilisez :

```python
from apps.tidy_one.ui.app import TidyOneApp
```

puis associez `TidyOneApp` à l'identifiant `tidy_one`.

## Sécurité et comportement

- L'aperçu ne modifie aucun fichier.
- Le rangement ne traite que les extensions déclarées dans `organizer/config.py`.
- Les fichiers cachés, liens symboliques, dossiers système et dossiers de dépendances sont ignorés.
- Les destinations sont contrôlées pour rester dans le dossier choisi.
- En cas de collision, un suffixe ` (1)`, ` (2)`, etc. est ajouté ; aucun fichier existant n'est écrasé.
- L'historique `.tidyone_history.json` est écrit atomiquement à la racine du dossier organisé.
- « Annuler » restaure le dernier rangement enregistré. Les fichiers déjà remplacés ou introuvables sont signalés et ne sont pas écrasés.
- Faites une sauvegarde des données importantes avant toute opération de masse.
