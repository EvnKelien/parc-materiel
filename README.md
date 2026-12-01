# Parc & Interventions

Petite application pour gérer l'inventaire d'un parc de matériel (tracteurs,
remorques, machines…) et suivre les interventions faites sur chaque engin.

- Fonctionne sur **PC et mobile** (s'installe comme une application sur les deux).
- Les données sont enregistrées dans **un seul fichier de base de données**
  (parc.db) que vous pouvez placer dans votre **dossier partagé réseau** —
  l'équivalent d'un fichier Access, mais utilisable depuis le navigateur.
- Aucune donnée ne sort de votre réseau.

---

## Aperçu de l'application

**Liste du matériel (PC)** — recherche, filtre par état, badges colorés :

![Liste du matériel](docs/captures/1-pc-liste-materiel.png)

**Fiche d'un engin** avec ses interventions (date, type, coût, technicien, statut) :

![Fiche engin](docs/captures/2-pc-detail-engin.png)

**Formulaire d'ajout d'un engin :**

![Formulaire engin](docs/captures/3-pc-formulaire-engin.png)

**Formulaire d'une intervention :**

![Formulaire intervention](docs/captures/4-pc-formulaire-intervention.png)

**Historique de toutes les interventions :**

![Interventions](docs/captures/5-pc-interventions.png)

**Import / Export de vos données CSV :**

![Import Export](docs/captures/6-pc-import-export.png)

**Sur mobile** — même application, adaptée au petit écran :

![Mobile liste](docs/captures/7-mobile-liste.png)

![Mobile fiche](docs/captures/8-mobile-detail.png)

---

## Comment ça marche (le principe)

```
┌───────────────┐      ┌─────────────────────────┐      ┌──────────────────┐
│  Votre PC     │      │  Le PC "principal"      │      │ Dossier partagé  │
│  (navigateur) │◄────►│  python server.py       │◄────►│ réseau           │
└───────────────┘      │  (petit serveur)        │      │  └─ parc.db      │
┌───────────────┐      └─────────────────────────┘      └──────────────────┘
│ Votre mobile  │              la base de données est DANS le dossier
│ (navigateur)  │              partagé → sauvegarde habituelle
└───────────────┘
```

Le serveur tourne sur **un seul PC** du réseau. Tous les autres appareils
(PC, mobiles) s'y connectent avec le navigateur. Il doit donc rester allumé
quand on utilise l'application.

---

## Installation pas à pas (une seule fois)

### 1. Installer Python sur le PC principal

1. Allez sur https://www.python.org/downloads/
2. Cliquez sur le gros bouton jaune **Download Python 3.x**
3. Lancez l'installation, et **cochez bien la case "Add Python to PATH"**
   (case à cocher en bas de la première fenêtre) avant de cliquer sur
   *Install Now*.

### 2. Copier le dossier de l'application

Copiez le dossier `parc-materiel` quelque part sur le PC principal,
par exemple dans `Documents`.

### 3. Choisir l'emplacement de la base de données (dossier partagé)

Ouvrez le fichier `config.json` (s'il n'existe pas encore, faites une copie
du fichier `config.example.json` et renommez la copie en `config.json`).

Mettez le chemin de votre dossier partagé, par exemple :

```json
{
  "data_dir": "//SERVEUR/Partage/Parc",
  "port": 8000,
  "host": "0.0.0.0"
}
```

- `//SERVEUR/Partage/Parc` → à remplacer par le chemin de votre dossier
  partagé (sous Windows : `//NOM-DE-PC/NomDuPartage`, ou un lecteur réseau
  genre `Z:/Parc`).
- Créez le dossier s'il n'existe pas. Le fichier `parc.db` y sera créé
  automatiquement au premier démarrage.

### 4. Démarrer le serveur

Ouvrez une invite de commandes dans le dossier `parc-materiel`
(sous Windows : ouvrez le dossier, tapez `cmd` dans la barre d'adresse
de l'explorateur et appuyez sur Entrée), puis tapez :

```
pip install -r requirements.txt
python server.py
```

La première commande installe les dépendances (une seule fois).
La deuxième démarre l'application.

> **Astuce (Windows)** : créez un fichier `Demarrer.bat` dans le dossier
> avec ces deux lignes dedans ; un double-clic suffira ensuite :
> ```bat
> pip install -r requirements.txt
> python server.py
> pause
> ```

### 5. Trouver l'adresse du PC principal

Sur le PC principal, dans l'invite de commandes, tapez :

```
ipconfig
```

Cherchez la ligne **Adresse IPv4**, par exemple `192.168.1.42`.
L'adresse de l'application sera : **http://192.168.1.42:8000**

### 6. Installer l'application sur vos appareils

Sur le **PC** : ouvrez http://192.168.1.42:8000 dans Chrome ou Edge,
cliquez sur l'icône "installer" dans la barre d'adresse (ou sur le bouton
"Installer l'app" en haut à droite).

Sur le **mobile** (connecté au même Wi-Fi) : ouvrez la même adresse dans
Chrome, puis menu ⋮ → **"Ajouter à l'écran d'accueil"** / **"Installer
l'application"**. L'icône apparaît sur l'écran d'accueil comme une
vraie application.

---

## Utiliser l'application

- **Onglet Matériel** : liste de vos engins, recherche, filtre par état.
  Cliquez sur un engin pour voir sa fiche et ses interventions.
- **Ajouter un engin** : bouton "+ Ajouter un engin". L'état peut être
  *En service*, *Maintenance*, *Panne* ou *Réformé* (avec couleur).
- **Interventions** : dans la fiche d'un engin, "+ Nouvelle intervention"
  (date, type, description, coût, technicien, statut). L'onglet
  "Interventions" montre tout l'historique de tous les engins.
- **Import / Export** : importez vos données Access/Excel (voir plus bas)
  et téléchargez des sauvegardes CSV.

---

## Importer vos données depuis Access ou Excel

1. **Dans Access** : sélectionnez la table, puis *Données externes →
   Exporter → Fichier texte* en choisissant le format **CSV (délimité par
   des virgules ou points-virgules)**. Dans Excel : *Fichier → Enregistrer
   sous → CSV*.
2. La **première ligne** du fichier doit contenir les noms de colonnes.
3. Importez **d'abord le matériel**, **puis les interventions**.
4. Colonnes attendues :
   - **Matériel** : `nom` (obligatoire), `categorie`, `marque`, `modele`,
     `numero_serie`, `annee`, `etat`, `notes`
   - **Interventions** : `materiel_nom` (le nom doit correspondre à un
     engin déjà importé), `date` (obligatoire, format `2025-03-14`),
     `type` (revision, reparation, controle, autre), `description`,
     `cout`, `technicien`, `statut` (a_faire, en_cours, fait)

Des fichiers d'exemple sont dans le dossier `exemples/`.

---

## Sauvegarde et sécurité

- **Sauvegarde** : tout est dans le fichier `parc.db` du dossier partagé.
  Copiez-le régulièrement comme n'importe quel fichier important.
  Vous pouvez aussi exporter en CSV depuis l'onglet *Import / Export*.
- **Accès** : l'application n'a pas de mot de passe : toute personne
  connectée à votre réseau peut la consulter et la modifier. C'est adapté
  à une équipe de confiance ; demandez-moi si vous voulez ajouter des
  comptes avec mot de passe.
- **Si le PC principal est éteint**, l'application n'est pas accessible
  (les données, elles, restent bien sûr intactes dans le dossier partagé).

---

## Problèmes fréquents

| Problème | Solution |
|---|---|
| Le mobile n'arrive pas sur l'adresse | Vérifiez que mobile et PC sont sur le **même réseau**, que le serveur tourne, et que le **pare-feu Windows** autorise Python (il demande normalement à la première ouverture — cliquez "Autoriser"). |
| "Impossible de joindre le serveur" dans l'app | Le serveur n'est pas lancé sur le PC principal : relancez `python server.py`. |
| Le port 8000 est déjà utilisé | Dans `config.json`, changez `"port": 8000` en `"port": 8010` (et utilisez `:8010` dans l'adresse). |
| Import CSV : lignes ignorées | Vérifiez les noms de colonnes (1ʳᵉ ligne) et que le `materiel_nom` existe bien. Le résultat d'import liste les lignes ignorées. |
| Caractères bizarres dans les CSV | Dans Excel, importez les fichiers en choisissant l'encodage **UTF-8**. |

---

## Fichiers du projet

```
parc-materiel/
├── server.py            Le serveur (Python) : API + base de données
├── requirements.txt     Dépendances à installer (flask)
├── config.example.json  Modèle de configuration (à copier en config.json)
├── static/              Les écrans de l'application (HTML/CSS/JS + PWA)
│   └── icons/           Icônes de l'app (générées automatiquement au 1er démarrage)
├── exemples/            Fichiers CSV d'exemple pour l'import
└── data/                Emplacement par défaut de la base (si pas de config)
```
