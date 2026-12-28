# img_convert

Convertisseur d'images local (hors ligne) : JPG, PNG, WEBP, BMP, TIFF, ICO, et HEIC/HEIF en option.

## Installation
Python 3.10+ requis. Depuis la racine de PcToolBox :

    python -m pip install -r img_convert/requirements.txt
    python -m pip install pillow-heif    # facultatif : HEIC/HEIF

## Lancement

    python -m img_convert.main

## Utilisation
1. Ajoutez des images ou un dossier (cochez d'abord « Inclure les sous-dossiers » si besoin).
2. Choisissez le format et les options.
3. Choisissez la destination, puis cliquez sur « Convertir ».

## Comportement à connaître
- Aucun fichier n'est écrasé : suffixes `_1`, `_2`, etc.
- Les dossiers `converted/` sont ignorés lors d'un scan avec sous-dossiers.
- Images animées ou multipages : seule la première image est convertie.
- ICO : image centrée sur un carré transparent, 256 px maximum.
- Les métadonnées EXIF (dont une éventuelle position GPS) sont conservées en JPG, PNG et WEBP.
- L'annulation prend effet après l'image en cours.

## Tests

    python -m unittest discover -s img_convert/tests -t .

## Intégration dans hub/registry.py
Bloc à copier dans `APPS`, en supposant une liste de dictionnaires :

```python
{
    "id": "img_convert",
    "name": "Convertisseur d'images",
    "description": "Conversion d'images par lot, 100 % locale",
    "module": "img_convert.main",
    "entry": "main",
},
```

Adaptez les noms des clés à ceux utilisés par `pc_cleaner` et `big_files`.

`main()` crée sa propre fenêtre en mode autonome. Si le hub a déjà une fenêtre Tk,
l'outil s'ouvre en fenêtre fille ; vous pouvez aussi appeler `main(parent=fenetre_du_hub)`.
