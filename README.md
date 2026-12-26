# 🧰 Mes Outils PC (`pc-toolbox`)

Une boîte à outils desktop Windows pensée pour les débutants : **une seule application principale** (façon « mini store ») qui regroupe plusieurs utilitaires pratiques, **100 % locaux**, **sans installation de dépendances externes** et **sans jargon technique**.

Passez la souris sur une carte pour lire une explication rassurante de ce que fait l'outil, puis cliquez pour l'ouvrir.

---

## ✨ Applications incluses

| Outil | Icône | Description |
| :--- | :---: | :--- |
| **Nettoyer mon PC** (`pc_cleaner`) | 🧹 | Repère les fichiers temporaires et éléments inutiles sans jamais toucher à vos photos, documents ou musiques. |
| **KeepOne — Photos en double** (`keep_one`) | 🖼️ | Compare vos fichiers identiques, garde toujours une copie et envoie les doublons choisis dans la Corbeille Windows. |
| **TidyOne — Ranger mon dossier** (`tidy_one`) | 🗂️ | Classe automatiquement les fichiers d'un dossier dans `Photos`, `Documents`, `Vidéos`, `Musique` et `Autres`, avec **annulation en 1 clic** via historique local. |

---

## 🛡️ Principes & Sécurité

* **Zéro dépendance externe (`pip`)** : 100 % bibliothèque standard Python (`tkinter`, `pathlib`, `shutil`, `json`, `threading`, `queue`, etc.).
* **Hors ligne & privé** : aucune donnée n'est envoyée sur Internet.
* **Sécurité fichiers** : vérifications de chemins (`is_safe_path`), protection anti-écrasement lors des déplacements et utilisation de la Corbeille Windows pour les suppressions.
* **Interface fluide** : les opérations longues s'exécutent dans des threads en arrière-plan (`threading.Thread` + `queue.Queue`) pour ne jamais bloquer la fenêtre.

---

## 🏗️ Architecture du projet

```text
code3/
├── main.py                  # Point d'entrée unique (crée tk.Tk() et mainloop())
├── hub/
│   ├── main_window.py       # Fenêtre principale (« Mini Store » + grille de cartes)
│   ├── registry.py          # Dataclass AppDefinition + registre central APPS
│   └── tooltip.py           # Composant d'infobulle réutilisable au survol
└── apps/
    ├── __init__.py
    ├── pc_cleaner/          # Sous-application 1 (cleaner/, ui/, tests/, main.py)
    ├── keep_one/            # Sous-application 2 (dedup/, ui/, tests/, main.py)
    └── tidy_one/            # Sous-application 3 (organizer/, ui/, tests/, main.py)
```

---

## 🚀 Lancer l'application

**Prérequis :** Windows 10/11 et Python 3.10+.

Depuis la racine du projet :

```powershell
python main.py
```

---

## 🧪 Lancer les tests

Pour tester **TidyOne** (les tests utilisent des imports relatifs, il faut donc préciser `-t .`) :

```powershell
python -m unittest discover -s apps/tidy_one/tests -t . -v
```

---

## ➕ Ajouter une nouvelle sous-application

Grâce au registre central, vous n'avez pas besoin de modifier `main.py` ni `hub/main_window.py` :

1. Créez un nouveau dossier dans `apps/` (ex. `apps/mon_outil/`) avec un `__init__.py` et votre interface `MonOutilApp(parent, on_back)`.
   * La sous-application ne doit pas créer son propre `tk.Tk()` ni appeler `mainloop()`.
   * Son bouton de retour appelle simplement `on_back()`.
2. Dans `hub/registry.py`, ajoutez une fonction de montage et une entrée dans `APPS` :

```python
def _mount_mon_outil(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    from apps.mon_outil.ui.app import MonOutilApp
    return MonOutilApp(parent, on_back=on_back)
```

```python
AppDefinition(
    id="mon-outil",
    title="Mon outil",
    icon="🔧",
    short_desc="Description courte",
    hover_description="Explication simple et rassurante affichée au survol.",
    factory=_mount_mon_outil,
),
```

---

## 🗺️ Feuille de route

* \[x\] Hub principal (« Mini Store ») avec infobulles au survol
* \[x\] `pc_cleaner` — Nettoyeur de fichiers temporaires
* \[x\] `keep_one` — Détecteur de photos en double
* \[x\] `tidy_one` — Rangement automatique de dossier avec annulation
* \[ \] Ajout de nouveaux utilitaires (ex. Top 20 des plus gros fichiers, Détecteur de dossiers vides)
* \[ \] Compilation en exécutable Windows `.exe` avec PyInstaller
