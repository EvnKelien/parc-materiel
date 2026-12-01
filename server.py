"""
Gestion de parc matériel — petit serveur local.

Ce fichier est le "serveur" : il fait le lien entre les écrans de
l'application (navigateur) et la base de données (un seul fichier .db
posé dans le dossier partagé du réseau).

Pour le lancer :
    python server.py

Puis ouvrir http://localhost:8000 sur le PC,
ou http://ADRESSE-IP-DU-PC:8000 sur le mobile (même réseau).
"""

import csv
import io
import json
import os
import sqlite3
import struct
import zlib
from datetime import datetime, timezone

from flask import Flask, g, jsonify, request, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

CONFIG_PAR_DEFAUT = {
    "data_dir": "data",
    "port": 8000,
    "host": "0.0.0.0",
}

ETATS = ["en_service", "maintenance", "panne", "reforme"]
STATUTS = ["a_faire", "en_cours", "fait"]
TYPES = ["revision", "reparation", "controle", "autre"]

COLONNES_MATERIEL = ["nom", "categorie", "marque", "modele", "numero_serie", "annee", "etat", "notes"]
COLONNES_INTERVENTION = ["materiel_nom", "date", "type", "description", "cout", "technicien", "statut"]


def charger_config():
    config = dict(CONFIG_PAR_DEFAUT)
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            config.update(json.load(f))
    return config


CONFIG = charger_config()
DATA_DIR = CONFIG["data_dir"] if os.path.isabs(CONFIG["data_dir"]) else os.path.join(BASE_DIR, CONFIG["data_dir"])
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "parc.db")

app = Flask(__name__, static_folder="static", static_url_path="")


def connexion():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@app.before_request
def ouvrir_db():
    g.db = connexion()


@app.teardown_request
def fermer_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = connexion()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS materiel (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            categorie TEXT DEFAULT '',
            marque TEXT DEFAULT '',
            modele TEXT DEFAULT '',
            numero_serie TEXT DEFAULT '',
            annee TEXT DEFAULT '',
            etat TEXT DEFAULT 'en_service',
            notes TEXT DEFAULT '',
            cree_le TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS interventions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            materiel_id INTEGER NOT NULL REFERENCES materiel(id) ON DELETE CASCADE,
            date TEXT NOT NULL,
            type TEXT DEFAULT 'autre',
            description TEXT DEFAULT '',
            cout TEXT DEFAULT '',
            technicien TEXT DEFAULT '',
            statut TEXT DEFAULT 'a_faire',
            cree_le TEXT NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()


def maintenant():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def generer_icone(chemin, taille):
    """Crée l'icône de l'application (carré bleu arrondi + anneau blanc)
    sans aucune dépendance, au premier démarrage du serveur."""
    s = taille
    marge = s // 8
    rayon_coin = s // 6
    rayon_anneau = int(s * 0.22)
    epaisseur = max(4, s // 18)
    bleu = (30, 90, 168, 255)
    blanc = (255, 255, 255, 255)
    transparent = (0, 0, 0, 0)

    lignes = []
    for y in range(s):
        ligne = bytearray(b"\x00")
        for x in range(s):
            if not (marge <= x < s - marge and marge <= y < s - marge):
                ligne += bytes(transparent)
                continue
            cx = min(x - marge, s - marge - 1 - x)
            cy = min(y - marge, s - marge - 1 - y)
            if cx < rayon_coin and cy < rayon_coin:
                dx, dy = rayon_coin - cx, rayon_coin - cy
                if dx * dx + dy * dy > rayon_coin * rayon_coin:
                    ligne += bytes(transparent)
                    continue
            dx, dy = x - s / 2, y - s / 2
            d = (dx * dx + dy * dy) ** 0.5
            ligne += bytes(blanc if abs(d - rayon_anneau) <= epaisseur / 2 else bleu)
        lignes.append(bytes(ligne))

    brut = b"".join(lignes)

    def morceau(type_morceau, donnees):
        return (
            struct.pack(">I", len(donnees))
            + type_morceau
            + donnees
            + struct.pack(">I", zlib.crc32(type_morceau + donnees) & 0xFFFFFFFF)
        )

    png = b"\x89PNG\r\n\x1a\n"
    png += morceau(b"IHDR", struct.pack(">IIBBBBB", s, s, 8, 6, 0, 0, 0))
    png += morceau(b"IDAT", zlib.compress(brut, 9))
    png += morceau(b"IEND", b"")
    with open(chemin, "wb") as f:
        f.write(png)


def generer_icones():
    dossier = os.path.join(BASE_DIR, "static", "icons")
    os.makedirs(dossier, exist_ok=True)
    for taille in (192, 512):
        chemin = os.path.join(dossier, f"icon-{taille}.png")
        if not os.path.exists(chemin):
            generer_icone(chemin, taille)
    chemin = os.path.join(dossier, "icon-512-maskable.png")
    if not os.path.exists(chemin):
        generer_icone(chemin, 512)


def ligne_vers_dict(row):
    return {k: row[k] for k in row.keys()}


def valider_materiel(data):
    if not (data.get("nom") or "").strip():
        return "Le nom du matériel est obligatoire."
    if data.get("etat") and data["etat"] not in ETATS:
        return "État inconnu : " + str(data["etat"])
    return None


def valider_intervention(data):
    if not data.get("materiel_id"):
        return "Il faut indiquer de quel matériel il s'agit."
    if not (data.get("date") or "").strip():
        return "La date est obligatoire."
    if data.get("type") and data["type"] not in TYPES:
        return "Type inconnu : " + str(data["type"])
    if data.get("statut") and data["statut"] not in STATUTS:
        return "Statut inconnu : " + str(data["statut"])
    return None


def read_csv_upload(file_storage):
    raw = file_storage.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    reader = csv.DictReader(io.StringIO(text))
    return [dict(row) for row in reader if any((v or "").strip() for v in row.values())]


def trouver_materiel_par_nom(conn, nom):
    row = conn.execute(
        "SELECT * FROM materiel WHERE LOWER(TRIM(nom)) = LOWER(?) ORDER BY id LIMIT 1", (nom.strip(),)
    ).fetchone()
    return row


@app.route("/api/constantes")
def constantes():
    return jsonify({"etats": ETATS, "statuts": STATUTS, "types": TYPES})


@app.route("/api/materiel", methods=["GET"])
def lister_materiel():
    recherche = (request.args.get("q") or "").strip().lower()
    etat = (request.args.get("etat") or "").strip()
    categorie = (request.args.get("categorie") or "").strip()

    sql = "SELECT * FROM materiel WHERE 1=1"
    params = []
    if recherche:
        sql += " AND (LOWER(nom) LIKE ? OR LOWER(marque) LIKE ? OR LOWER(modele) LIKE ? OR LOWER(numero_serie) LIKE ?)"
        motif = f"%{recherche}%"
        params += [motif, motif, motif, motif]
    if etat:
        sql += " AND etat = ?"
        params.append(etat)
    if categorie:
        sql += " AND LOWER(categorie) = LOWER(?)"
        params.append(categorie)
    sql += " ORDER BY LOWER(nom)"

    rows = g.db.execute(sql, params).fetchall()
    resultats = []
    for row in rows:
        item = ligne_vers_dict(row)
        nb = g.db.execute(
            "SELECT COUNT(*) AS n FROM interventions WHERE materiel_id = ?", (item["id"],)
        ).fetchone()
        item["nb_interventions"] = nb["n"]
        resultats.append(item)
    return jsonify(resultats)


@app.route("/api/materiel", methods=["POST"])
def creer_materiel():
    data = request.get_json(force=True)
    erreur = valider_materiel(data)
    if erreur:
        return jsonify({"erreur": erreur}), 400

    cur = g.db.execute(
        "INSERT INTO materiel (nom, categorie, marque, modele, numero_serie, annee, etat, notes, cree_le)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            data["nom"].strip(),
            (data.get("categorie") or "").strip(),
            (data.get("marque") or "").strip(),
            (data.get("modele") or "").strip(),
            (data.get("numero_serie") or "").strip(),
            (data.get("annee") or "").strip(),
            data.get("etat") or "en_service",
            (data.get("notes") or "").strip(),
            maintenant(),
        ),
    )
    g.db.commit()
    row = g.db.execute("SELECT * FROM materiel WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(ligne_vers_dict(row)), 201


@app.route("/api/materiel/<int:materiel_id>", methods=["GET"])
def voir_materiel(materiel_id):
    row = g.db.execute("SELECT * FROM materiel WHERE id = ?", (materiel_id,)).fetchone()
    if row is None:
        return jsonify({"erreur": "Matériel introuvable."}), 404
    item = ligne_vers_dict(row)
    item["interventions"] = [
        ligne_vers_dict(r)
        for r in g.db.execute(
            "SELECT * FROM interventions WHERE materiel_id = ? ORDER BY date DESC, id DESC", (materiel_id,)
        ).fetchall()
    ]
    return jsonify(item)


@app.route("/api/materiel/<int:materiel_id>", methods=["PUT"])
def modifier_materiel(materiel_id):
    row = g.db.execute("SELECT * FROM materiel WHERE id = ?", (materiel_id,)).fetchone()
    if row is None:
        return jsonify({"erreur": "Matériel introuvable."}), 404
    data = request.get_json(force=True)
    erreur = valider_materiel(data)
    if erreur:
        return jsonify({"erreur": erreur}), 400

    g.db.execute(
        "UPDATE materiel SET nom=?, categorie=?, marque=?, modele=?, numero_serie=?, annee=?, etat=?, notes=? WHERE id=?",
        (
            data["nom"].strip(),
            (data.get("categorie") or "").strip(),
            (data.get("marque") or "").strip(),
            (data.get("modele") or "").strip(),
            (data.get("numero_serie") or "").strip(),
            (data.get("annee") or "").strip(),
            data.get("etat") or "en_service",
            (data.get("notes") or "").strip(),
            materiel_id,
        ),
    )
    g.db.commit()
    row = g.db.execute("SELECT * FROM materiel WHERE id = ?", (materiel_id,)).fetchone()
    return jsonify(ligne_vers_dict(row))


@app.route("/api/materiel/<int:materiel_id>", methods=["DELETE"])
def supprimer_materiel(materiel_id):
    cur = g.db.execute("DELETE FROM materiel WHERE id = ?", (materiel_id,))
    g.db.commit()
    if cur.rowcount == 0:
        return jsonify({"erreur": "Matériel introuvable."}), 404
    return jsonify({"ok": True})


@app.route("/api/interventions", methods=["GET"])
def lister_interventions():
    materiel_id = request.args.get("materiel_id")
    statut = (request.args.get("statut") or "").strip()

    sql = (
        "SELECT i.*, m.nom AS materiel_nom FROM interventions i"
        " JOIN materiel m ON m.id = i.materiel_id WHERE 1=1"
    )
    params = []
    if materiel_id:
        sql += " AND i.materiel_id = ?"
        params.append(materiel_id)
    if statut:
        sql += " AND i.statut = ?"
        params.append(statut)
    sql += " ORDER BY i.date DESC, i.id DESC"

    rows = g.db.execute(sql, params).fetchall()
    return jsonify([ligne_vers_dict(r) for r in rows])


@app.route("/api/interventions", methods=["POST"])
def creer_intervention():
    data = request.get_json(force=True)
    erreur = valider_intervention(data)
    if erreur:
        return jsonify({"erreur": erreur}), 400
    if g.db.execute("SELECT 1 FROM materiel WHERE id = ?", (data["materiel_id"],)).fetchone() is None:
        return jsonify({"erreur": "Matériel introuvable."}), 404

    cur = g.db.execute(
        "INSERT INTO interventions (materiel_id, date, type, description, cout, technicien, statut, cree_le)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            data["materiel_id"],
            data["date"].strip(),
            data.get("type") or "autre",
            (data.get("description") or "").strip(),
            str(data.get("cout") or "").strip(),
            (data.get("technicien") or "").strip(),
            data.get("statut") or "a_faire",
            maintenant(),
        ),
    )
    g.db.commit()
    row = g.db.execute("SELECT * FROM interventions WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(ligne_vers_dict(row)), 201


@app.route("/api/interventions/<int:intervention_id>", methods=["PUT"])
def modifier_intervention(intervention_id):
    row = g.db.execute("SELECT * FROM interventions WHERE id = ?", (intervention_id,)).fetchone()
    if row is None:
        return jsonify({"erreur": "Intervention introuvable."}), 404
    data = request.get_json(force=True)
    erreur = valider_intervention({**ligne_vers_dict(row), **data})
    if erreur:
        return jsonify({"erreur": erreur}), 400

    g.db.execute(
        "UPDATE interventions SET date=?, type=?, description=?, cout=?, technicien=?, statut=? WHERE id=?",
        (
            (data.get("date") or row["date"]).strip(),
            data.get("type") or row["type"],
            (data.get("description") or row["description"]).strip(),
            str(data.get("cout") if data.get("cout") is not None else row["cout"]).strip(),
            (data.get("technicien") if data.get("technicien") is not None else row["technicien"]).strip(),
            data.get("statut") or row["statut"],
            intervention_id,
        ),
    )
    g.db.commit()
    row = g.db.execute("SELECT * FROM interventions WHERE id = ?", (intervention_id,)).fetchone()
    return jsonify(ligne_vers_dict(row))


@app.route("/api/interventions/<int:intervention_id>", methods=["DELETE"])
def supprimer_intervention(intervention_id):
    cur = g.db.execute("DELETE FROM interventions WHERE id = ?", (intervention_id,))
    g.db.commit()
    if cur.rowcount == 0:
        return jsonify({"erreur": "Intervention introuvable."}), 404
    return jsonify({"ok": True})


@app.route("/api/import/materiel", methods=["POST"])
def importer_materiel():
    if "fichier" not in request.files:
        return jsonify({"erreur": "Aucun fichier reçu."}), 400
    lignes = read_csv_upload(request.files["fichier"])
    ajoutes, ignorees = 0, []
    for i, ligne in enumerate(lignes, start=2):
        nom = (ligne.get("nom") or "").strip()
        if not nom:
            ignorees.append(f"ligne {i} : nom vide")
            continue
        etat = (ligne.get("etat") or "en_service").strip().lower()
        if etat not in ETATS:
            etat = "en_service"
        g.db.execute(
            "INSERT INTO materiel (nom, categorie, marque, modele, numero_serie, annee, etat, notes, cree_le)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                nom,
                (ligne.get("categorie") or "").strip(),
                (ligne.get("marque") or "").strip(),
                (ligne.get("modele") or "").strip(),
                (ligne.get("numero_serie") or "").strip(),
                (ligne.get("annee") or "").strip(),
                etat,
                (ligne.get("notes") or "").strip(),
                maintenant(),
            ),
        )
        ajoutes += 1
    g.db.commit()
    return jsonify({"ajoutes": ajoutes, "ignorees": ignorees})


@app.route("/api/import/interventions", methods=["POST"])
def importer_interventions():
    if "fichier" not in request.files:
        return jsonify({"erreur": "Aucun fichier reçu."}), 400
    lignes = read_csv_upload(request.files["fichier"])
    ajoutes, ignorees = 0, []
    for i, ligne in enumerate(lignes, start=2):
        nom = (ligne.get("materiel_nom") or "").strip()
        date = (ligne.get("date") or "").strip()
        if not nom or not date:
            ignorees.append(f"ligne {i} : nom de matériel ou date manquant")
            continue
        m = trouver_materiel_par_nom(g.db, nom)
        if m is None:
            ignorees.append(f"ligne {i} : matériel « {nom} » introuvable")
            continue
        type_i = (ligne.get("type") or "autre").strip().lower()
        if type_i not in TYPES:
            type_i = "autre"
        statut = (ligne.get("statut") or "fait").strip().lower()
        if statut not in STATUTS:
            statut = "fait"
        g.db.execute(
            "INSERT INTO interventions (materiel_id, date, type, description, cout, technicien, statut, cree_le)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                m["id"],
                date,
                type_i,
                (ligne.get("description") or "").strip(),
                str(ligne.get("cout") or "").strip(),
                (ligne.get("technicien") or "").strip(),
                statut,
                maintenant(),
            ),
        )
        ajoutes += 1
    g.db.commit()
    return jsonify({"ajoutes": ajoutes, "ignorees": ignorees})


def ecrire_csv_reponse(lignes, colonnes):
    sortie = io.StringIO()
    writer = csv.DictWriter(sortie, fieldnames=colonnes, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(lignes)
    return sortie.getvalue()


@app.route("/api/export/materiel.csv", methods=["GET"])
def exporter_materiel():
    rows = g.db.execute("SELECT * FROM materiel ORDER BY id").fetchall()
    contenu = ecrire_csv_reponse([ligne_vers_dict(r) for r in rows], COLONNES_MATERIEL + ["id"])
    return app.response_class(contenu, mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=materiel.csv"})


@app.route("/api/export/interventions.csv", methods=["GET"])
def exporter_interventions():
    rows = g.db.execute(
        "SELECT i.*, m.nom AS materiel_nom FROM interventions i JOIN materiel m ON m.id = i.materiel_id ORDER BY i.id"
    ).fetchall()
    contenu = ecrire_csv_reponse([ligne_vers_dict(r) for r in rows], COLONNES_INTERVENTION + ["id"])
    return app.response_class(contenu, mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=interventions.csv"})


@app.route("/api/sante")
def sante():
    return jsonify({"ok": True, "base_de_donnees": DB_PATH})


@app.route("/")
def accueil():
    return send_from_directory("static", "index.html")


if __name__ == "__main__":
    init_db()
    generer_icones()
    print("=" * 60)
    print("Gestion de parc matériel")
    print(f"Base de données : {DB_PATH}")
    print("Sur ce PC       : http://localhost:" + str(CONFIG["port"]))
    print("Sur le réseau   : http://ADRESSE-IP-DE-CE-PC:" + str(CONFIG["port"]))
    print("Pour arrêter : Ctrl+C")
    print("=" * 60)
    app.run(host=CONFIG["host"], port=CONFIG["port"])
