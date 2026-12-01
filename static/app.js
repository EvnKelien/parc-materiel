/* Logique de l'application : parle au serveur (http://…:8000) via l'API. */

const ETIQUETTES_ETAT = {
  en_service: "En service",
  maintenance: "Maintenance",
  panne: "Panne",
  reforme: "Réformé",
};
const ETIQUETTES_STATUT = { a_faire: "À faire", en_cours: "En cours", fait: "Fait" };
const ETIQUETTES_TYPE = { revision: "Révision", reparation: "Réparation", controle: "Contrôle", autre: "Autre" };

let materielCourantId = null;
let interventionEnEditionId = null;

/* ---------------- Aides ---------------- */

async function api(chemin, options = {}) {
  const reponse = await fetch(chemin, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const donnees = await reponse.json().catch(() => ({}));
  if (!reponse.ok) {
    throw new Error(donnees.erreur || "Erreur du serveur");
  }
  return donnees;
}

function toast(message) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.classList.remove("cache");
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => el.classList.add("cache"), 3000);
}

function dateFR(s) {
  if (!s) return "";
  const [a, m, j] = s.split("-");
  if (a && m && j) return `${j}/${m}/${a}`;
  return s;
}

function formaterCout(v) {
  if (v === "" || v === null || v === undefined) return "";
  const n = parseFloat(String(v).replace(",", "."));
  if (isNaN(n)) return v;
  return n.toLocaleString("fr-FR", { style: "currency", currency: "EUR" });
}

function montrerVue(nom) {
  document.querySelectorAll(".vue").forEach((v) => v.classList.add("cache"));
  document.getElementById("vue-" + nom).classList.remove("cache");
  document.querySelectorAll(".onglet").forEach((o) => {
    o.classList.toggle("actif", o.dataset.vue === (nom === "detail" ? "liste" : nom));
  });
  window.scrollTo(0, 0);
}

/* ---------------- Matériel ---------------- */

async function chargerMateriel() {
  const q = document.getElementById("recherche").value.trim();
  const etat = document.getElementById("filtre-etat").value;
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (etat) params.set("etat", etat);

  const liste = await api("/api/materiel?" + params.toString());
  const conteneur = document.getElementById("liste-materiel");
  conteneur.innerHTML = "";
  document.getElementById("liste-vide").classList.toggle("cache", liste.length > 0);

  for (const m of liste) {
    const div = document.createElement("div");
    div.className = "carte";
    const details = [m.marque, m.modele, m.numero_serie ? "N° " + m.numero_serie : ""].filter(Boolean).join(" · ");
    div.innerHTML = `
      <div>
        <h3>${echapper(m.nom)}</h3>
        <div class="details">${echapper(details || (m.categorie || ""))}
          ${m.nb_interventions ? `<br>${m.nb_interventions} intervention(s)` : ""}</div>
      </div>
      <span class="badge ${m.etat}">${ETIQUETTES_ETAT[m.etat] || m.etat}</span>`;
    div.addEventListener("click", () => ouvrirDetail(m.id));
    conteneur.appendChild(div);
  }
}

function echapper(texte) {
  const d = document.createElement("div");
  d.textContent = texte == null ? "" : String(texte);
  return d.innerHTML;
}

async function ouvrirDetail(id) {
  const m = await api("/api/materiel/" + id);
  materielCourantId = id;

  const lignes = [
    ["Catégorie", m.categorie],
    ["Marque", m.marque],
    ["Modèle", m.modele],
    ["N° de série", m.numero_serie],
    ["Année", m.annee],
    ["État", ETIQUETTES_ETAT[m.etat] || m.etat],
    ["Notes", m.notes],
  ];

  document.getElementById("detail-carte").innerHTML = `
    <div class="carte-info">
      <h2>${echapper(m.nom)} <span class="badge ${m.etat}">${ETIQUETTES_ETAT[m.etat] || m.etat}</span></h2>
      <div class="grille-info">
        ${lignes
          .filter(([, v]) => v)
          .map(([k, v]) => `<div><b>${k}</b>${echapper(v)}</div>`)
          .join("")}
      </div>
      <div class="actions-detail">
        <button class="btn btn-secondaire btn-petit" id="btn-modifier-materiel">Modifier</button>
        <button class="btn btn-danger btn-petit" id="btn-supprimer-materiel">Supprimer</button>
      </div>
    </div>`;

  document.getElementById("btn-modifier-materiel").addEventListener("click", () => ouvrirFormulaireMateriel(m));
  document.getElementById("btn-supprimer-materiel").addEventListener("click", () => {
    if (!confirm(`Supprimer « ${m.nom} » et toutes ses interventions ?`)) return;
    api("/api/materiel/" + id, { method: "DELETE" })
      .then(() => {
        toast("Matériel supprimé");
        retourListe();
      })
      .catch((e) => toast(e.message));
  });

  const conteneur = document.getElementById("liste-interventions-detail");
  conteneur.innerHTML = "";
  document.getElementById("detail-interventions-vide").classList.toggle("cache", m.interventions.length > 0);
  for (const i of m.interventions) {
    conteneur.appendChild(carteIntervention(i, { ouvrirMaterielAuClic: false }));
  }

  montrerVue("detail");
}

function retourListe() {
  materielCourantId = null;
  montrerVue("liste");
  chargerMateriel();
}

/* ---------------- Interventions ---------------- */

function carteIntervention(i, { ouvrirMaterielAuClic = true } = {}) {
  const div = document.createElement("div");
  div.className = "ligne";
  div.innerHTML = `
    <div class="contenu">
      <div class="entete">
        <span class="date">${dateFR(i.date)}</span>
        <span class="badge ${i.statut}">${ETIQUETTES_STATUT[i.statut] || i.statut}</span>
        <span class="materiel-nom ${ouvrirMaterielAuClic ? "" : "cache"}" ${ouvrirMaterielAuClic ? 'style="cursor:pointer"' : ""}>${echapper(i.materiel_nom || "")}</span>
        <span>${ETIQUETTES_TYPE[i.type] || i.type}</span>
      </div>
      ${i.description ? `<div class="desc">${echapper(i.description)}</div>` : ""}
      <div class="meta">
        ${i.cout ? formaterCout(i.cout) + " · " : ""}${echapper(i.technicien || "")}
      </div>
    </div>
    <div class="actions-detail" style="flex-direction:column">
      <button class="btn btn-secondaire btn-petit btn-modifier">Modifier</button>
      <button class="btn btn-danger btn-petit btn-supprimer">Supprimer</button>
    </div>`;

  const nomEl = div.querySelector(".materiel-nom");
  if (ouvrirMaterielAuClic && i.materiel_id) {
    nomEl.addEventListener("click", () => ouvrirDetail(i.materiel_id));
  }
  div.querySelector(".btn-modifier").addEventListener("click", () => ouvrirFormulaireIntervention(i));
  div.querySelector(".btn-supprimer").addEventListener("click", () => {
    if (!confirm("Supprimer cette intervention ?")) return;
    api("/api/interventions/" + i.id, { method: "DELETE" })
      .then(() => {
        toast("Intervention supprimée");
        rafraichirVueCourante();
      })
      .catch((e) => toast(e.message));
  });
  return div;
}

async function chargerInterventions() {
  const statut = document.getElementById("filtre-statut").value;
  const params = new URLSearchParams();
  if (statut) params.set("statut", statut);
  const liste = await api("/api/interventions?" + params.toString());
  const conteneur = document.getElementById("liste-interventions");
  conteneur.innerHTML = "";
  document.getElementById("interventions-vide").classList.toggle("cache", liste.length > 0);
  for (const i of liste) {
    conteneur.appendChild(carteIntervention(i));
  }
}

function rafraichirVueCourante() {
  if (!document.getElementById("vue-detail").classList.contains("cache")) {
    if (materielCourantId) ouvrirDetail(materielCourantId);
  } else if (!document.getElementById("vue-interventions").classList.contains("cache")) {
    chargerInterventions();
  } else {
    chargerMateriel();
  }
}

/* ---------------- Formulaire matériel ---------------- */

const dialogMateriel = document.getElementById("dialog-materiel");
const formMateriel = document.getElementById("form-materiel");
let materielEnEditionId = null;

function ouvrirFormulaireMateriel(m = null) {
  materielEnEditionId = m ? m.id : null;
  document.getElementById("titre-form-materiel").textContent = m ? "Modifier l'engin" : "Ajouter un engin";
  formMateriel.reset();
  formMateriel.etat.value = m ? m.etat : "en_service";
  if (m) {
    for (const champ of ["nom", "categorie", "marque", "modele", "numero_serie", "annee", "notes"]) {
      formMateriel[champ].value = m[champ] || "";
    }
  }
  document.getElementById("erreur-materiel").classList.add("cache");
  dialogMateriel.showModal();
}

async function enregistrerMateriel() {
  const data = Object.fromEntries(new FormData(formMateriel).entries());
  try {
    if (materielEnEditionId) {
      await api("/api/materiel/" + materielEnEditionId, { method: "PUT", body: JSON.stringify(data) });
      toast("Modifications enregistrées");
    } else {
      await api("/api/materiel", { method: "POST", body: JSON.stringify(data) });
      toast("Matériel ajouté");
    }
    dialogMateriel.close();
    if (materielCourantId && materielEnEditionId) {
      ouvrirDetail(materielCourantId);
    } else {
      chargerMateriel();
    }
  } catch (e) {
    const el = document.getElementById("erreur-materiel");
    el.textContent = e.message;
    el.classList.remove("cache");
  }
}

/* ---------------- Formulaire intervention ---------------- */

const dialogIntervention = document.getElementById("dialog-intervention");
const formIntervention = document.getElementById("form-intervention");

function ouvrirFormulaireIntervention(i = null) {
  interventionEnEditionId = i ? i.id : null;
  document.getElementById("titre-form-intervention").textContent = i ? "Modifier l'intervention" : "Nouvelle intervention";
  formIntervention.reset();
  formIntervention.date.value = i ? i.date : new Date().toISOString().slice(0, 10);
  formIntervention.type.value = i ? i.type : "revision";
  formIntervention.statut.value = i ? i.statut : "a_faire";
  if (i) {
    formIntervention.description.value = i.description || "";
    formIntervention.cout.value = i.cout || "";
    formIntervention.technicien.value = i.technicien || "";
  }
  document.getElementById("erreur-intervention").classList.add("cache");
  dialogIntervention.showModal();
}

async function enregistrerIntervention() {
  const data = Object.fromEntries(new FormData(formIntervention).entries());
  try {
    if (interventionEnEditionId) {
      await api("/api/interventions/" + interventionEnEditionId, { method: "PUT", body: JSON.stringify(data) });
      toast("Intervention modifiée");
    } else {
      data.materiel_id = materielCourantId;
      await api("/api/interventions", { method: "POST", body: JSON.stringify(data) });
      toast("Intervention ajoutée");
    }
    dialogIntervention.close();
    rafraichirVueCourante();
  } catch (e) {
    const el = document.getElementById("erreur-intervention");
    el.textContent = e.message;
    el.classList.remove("cache");
  }
}

/* ---------------- Import CSV ---------------- */

async function importerCSV(url, inputId, resultatId) {
  const input = document.getElementById(inputId);
  const resultat = document.getElementById(resultatId);
  resultat.classList.add("cache");
  if (!input.files || !input.files[0]) {
    toast("Choisissez d'abord un fichier CSV");
    return;
  }
  const formData = new FormData();
  formData.append("fichier", input.files[0]);
  try {
    const reponse = await fetch(url, { method: "POST", body: formData });
    const donnees = await reponse.json();
    resultat.classList.remove("cache");
    let texte = `${donnees.ajoutes} ligne(s) importée(s).`;
    if (donnees.ignorees && donnees.ignorees.length) {
      texte += "\nLignes ignorées :\n- " + donnees.ignorees.join("\n- ");
    }
    resultat.textContent = texte;
    toast("Import terminé : " + donnees.ajoutes + " ligne(s)");
    if (!document.getElementById("vue-liste").classList.contains("cache")) chargerMateriel();
  } catch (e) {
    resultat.classList.remove("cache");
    resultat.textContent = "Erreur : " + e.message;
  }
}

/* ---------------- Installation PWA ---------------- */

let evenementInstallation = null;
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  evenementInstallation = e;
  document.getElementById("btn-installer").classList.remove("cache");
});
document.getElementById("btn-installer").addEventListener("click", async () => {
  if (!evenementInstallation) return;
  evenementInstallation.prompt();
  await evenementInstallation.userChoice;
  evenementInstallation = null;
  document.getElementById("btn-installer").classList.add("cache");
});

/* ---------------- Initialisation ---------------- */

async function init() {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  const constantes = await api("/api/constantes");
  for (const [valeur, etiquette] of Object.entries(ETIQUETTES_ETAT)) {
    document.getElementById("filtre-etat").insertAdjacentHTML("beforeend", `<option value="${valeur}">${etiquette}</option>`);
    document.getElementById("form-etat").insertAdjacentHTML("beforeend", `<option value="${valeur}">${etiquette}</option>`);
  }
  for (const [valeur, etiquette] of Object.entries(ETIQUETTES_STATUT)) {
    document.getElementById("filtre-statut").insertAdjacentHTML("beforeend", `<option value="${valeur}">${etiquette}</option>`);
    document.getElementById("form-statut").insertAdjacentHTML("beforeend", `<option value="${valeur}">${etiquette}</option>`);
  }
  for (const [valeur, etiquette] of Object.entries(ETIQUETTES_TYPE)) {
    document.getElementById("form-type").insertAdjacentHTML("beforeend", `<option value="${valeur}">${etiquette}</option>`);
  }

  document.querySelectorAll(".onglet").forEach((o) => {
    o.addEventListener("click", () => {
      if (o.dataset.vue === "liste") retourListe();
      else if (o.dataset.vue === "interventions") {
        materielCourantId = null;
        montrerVue("interventions");
        chargerInterventions();
      } else {
        materielCourantId = null;
        montrerVue("import");
      }
    });
  });

  let timerRecherche = null;
  document.getElementById("recherche").addEventListener("input", () => {
    clearTimeout(timerRecherche);
    timerRecherche = setTimeout(chargerMateriel, 250);
  });
  document.getElementById("filtre-etat").addEventListener("change", chargerMateriel);
  document.getElementById("filtre-statut").addEventListener("change", chargerInterventions);
  document.getElementById("btn-retour-liste").addEventListener("click", retourListe);

  document.getElementById("btn-nouveau-materiel").addEventListener("click", () => ouvrirFormulaireMateriel());
  document.getElementById("btn-annuler-materiel").addEventListener("click", () => dialogMateriel.close());
  document.getElementById("btn-enregistrer-materiel").addEventListener("click", enregistrerMateriel);

  document.getElementById("btn-nouvelle-intervention").addEventListener("click", () => {
    if (materielCourantId) ouvrirFormulaireIntervention();
  });
  document.getElementById("btn-annuler-intervention").addEventListener("click", () => dialogIntervention.close());
  document.getElementById("btn-enregistrer-intervention").addEventListener("click", enregistrerIntervention);

  document.getElementById("btn-import-materiel").addEventListener("click", () =>
    importerCSV("/api/import/materiel", "fichier-materiel", "resultat-import-materiel")
  );
  document.getElementById("btn-import-interventions").addEventListener("click", () =>
    importerCSV("/api/import/interventions", "fichier-interventions", "resultat-import-interventions")
  );

  montrerVue("liste");
  await chargerMateriel();
}

init().catch((e) => {
  document.getElementById("liste-vide").textContent =
    "Impossible de joindre le serveur. Vérifiez que server.py est lancé sur le PC principal.";
  document.getElementById("liste-vide").classList.remove("cache");
  console.error(e);
});
