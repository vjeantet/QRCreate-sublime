# QRCreate-sublime

Package Sublime Text 4 qui affiche le texte sélectionné sous forme de QR code, directement dans l'éditeur. macOS et Windows, sans dépendance externe ni accès réseau : l'encodeur est en Python pur, exécuté par l'interpréteur intégré à Sublime Text.

## Utilisation

Sélectionner du texte, clic droit, **Créer un QR code**. L'entrée n'apparaît que s'il y a une sélection. La commande est aussi dans la palette : **QR code : créer depuis la sélection**.

Le QR code s'affiche dans un popup, fermé avec Échap. S'il est trop dense pour la fenêtre, il s'ouvre dans un onglet.

- Limite : 2953 octets en UTF-8 (2952 avec des caractères non ASCII).
- Sélections multiples : réunies, une par ligne.
- Le saut de ligne final d'une sélection de ligne entière est retiré.

## Installation

Télécharger `QRCreate.sublime-package` depuis la [dernière release](https://github.com/vjeantet/QRCreate-sublime/releases/latest), sans le décompresser. Le copier dans le dossier `Installed Packages`, puis redémarrer Sublime Text :

- macOS : `~/Library/Application Support/Sublime Text/Installed Packages/`
- Windows : `%APPDATA%\Sublime Text\Installed Packages\`

## Publication

Chaque tag poussé lance les tests, construit l'archive et crée la release GitHub :

```sh
git tag v1.0.0 && git push origin v1.0.0
```

Pour construire l'archive en local, à partir du dernier commit :

```sh
git archive --format=zip -o QRCreate.sublime-package HEAD \
  .python-version qr_create.py Context.sublime-menu Default.sublime-commands lib LICENSE
```

## Tests

```sh
python3 -m unittest discover tests
```
