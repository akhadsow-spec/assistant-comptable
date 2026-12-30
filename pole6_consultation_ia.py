import streamlit as st
import pandas as pd
from datetime import datetime
from fpdf import FPDF
import os
import re

try:
    from google import genai
    GENAI_DISPO = True
except ImportError:
    GENAI_DISPO = False


def nettoyer_texte_pdf(texte):
    if not texte:
        return ""
    remplacements = {
        "’": "'", "‘": "'", "“": '"', "”": '"',
        "–": "-", "—": "-", "…": "...", "•": "-",
        "€": "EUR", "œ": "oe", "Œ": "OE", "«": '"', "»": '"',
        "\u202f": " ", "\xa0": " "
    }
    for k, v in remplacements.items():
        texte = texte.replace(k, v)
    return texte.encode("latin-1", "replace").decode("latin-1")


class OrdonnancePDF(FPDF):
    def header(self):
        self.set_fill_color(15, 37, 55)
        self.rect(0, 0, 210, 32, "F")
        if os.path.exists("logo_aksion_bleu.jpg"):
            self.image("logo_aksion_bleu.jpg", 10, 4, 24)
        self.set_xy(38, 7)
        self.set_font("Helvetica", "B", 15)
        self.set_text_color(212, 172, 13)
        self.cell(0, 7, "AKSION FINEX", ln=True)
        self.set_x(38)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(255, 255, 255)
        self.cell(0, 5, "AUDIT  |  FINANCE  |  CONSEIL  |  ASSISTANCE COMPTABLE SYSCOHADA", ln=True)
        self.set_x(38)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(212, 172, 13)
        self.cell(0, 5, f"Ordonnance Financiere & Proposition d'Honoraires - Date : {datetime.now().strftime('%d/%m/%Y')}", ln=True)
        self.ln(8)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 110, 120)
        self.cell(0, 10, f"AKSION FINEX - Dakar / Espace OHADA - Page {self.page_no()}/{{nb}}", align="C")


def analyser_pieces_prospect(fichiers_bal, fichiers_flux, ctx):
    res = {
        "nb_fichiers": 0,
        "lignes_balance": 0,
        "lignes_flux": 0,
        "volume_flux_fcfa": 0.0,
        "ca_estime": 0.0,
        "nom_detecte": "",
        "statut_detecte": "Informel (Sans NINEA ni RCCM)",
        "regime_detecte": "Non immatriculé / Informel",
        "retards_detectes": "Aucun retard (à jour)",
        "pieces_detectees": 40,
        "comptes_detectes": 1,
        "anomalies": [],
        "resume_audit": ""
    }
    lire_plusieurs = ctx.get("lire_plusieurs_fichiers")
    nettoyer_mnt = ctx.get("nettoyer_montant")
    if not callable(lire_plusieurs) or not callable(nettoyer_mnt):
        return res

    prop_id = st.session_state.get("proposition_nouveau_dossier")
    if prop_id and prop_id.get("nom"):
        res["nom_detecte"] = prop_id["nom"]

    nb_sources_treso = 0
    if fichiers_bal:
        res["nb_fichiers"] += len(fichiers_bal)
        res["statut_detecte"] = "Société (SARL / SA / SAS)"
        res["regime_detecte"] = "Régime Réel Normal / Simplifié"
        df_b = lire_plusieurs(fichiers_bal)
        if not df_b.empty:
            res["lignes_balance"] = len(df_b)
            cols_num = [c for c in df_b.columns if any(k in str(c).lower() for k in ["debit", "débit", "credit", "crédit", "solde", "montant"])]
            for _, r in df_b.iterrows():
                ligne_txt = " ".join([str(v) for v in r.values if pd.notna(v)])
                if re.search(r'\b471\d*\b', ligne_txt):
                    res["anomalies"].append("Compte d'attente (471) non apuré détecté dans la balance")
                if re.search(r'\b571\d*\b', ligne_txt) and "-" in ligne_txt:
                    res["anomalies"].append("Risque de caisse créditrice (571) détecté dans la balance")
                if re.search(r'\b52\d+\b', ligne_txt):
                    nb_sources_treso += 1
                if re.search(r'\b70\d+\b', ligne_txt) and cols_num:
                    vals = [abs(nettoyer_mnt(r[c])) for c in cols_num]
                    res["ca_estime"] += max(vals) if vals else 0.0

    if fichiers_flux:
        res["nb_fichiers"] += len(fichiers_flux)
        nb_sources_treso = max(nb_sources_treso, len(fichiers_flux))
        df_f = lire_plusieurs(fichiers_flux)
        if not df_f.empty:
            res["lignes_flux"] = len(df_f)
            cols_mnt = [c for c in df_f.columns if any(k in str(c).lower() for k in ["debit", "débit", "credit", "crédit", "montant", "ttc", "somme", "valeur"])]
            frais_detectes = 0
            retraits_sans_piece = 0
            for _, r in df_f.iterrows():
                txt_l = " ".join([str(v).lower() for v in r.values if pd.notna(v)])
                if any(m in txt_l for m in ["solde", "total", "report"]):
                    continue
                if cols_mnt:
                    v_max = max([abs(nettoyer_mnt(r[c])) for c in cols_mnt])
                    res["volume_flux_fcfa"] += v_max
                if any(m in txt_l for m in ["agio", "frais", "commission", "tob"]):
                    frais_detectes += 1
                if any(m in txt_l for m in ["retrait", "espece", "espèce", "divers", "gab"]):
                    retraits_sans_piece += 1
            if frais_detectes > 0:
                res["anomalies"].append(f"{frais_detectes} prélèvement(s) de frais/agios bancaires ou Mobile Money relevés")
            if retraits_sans_piece > 0:
                res["anomalies"].append(f"{retraits_sans_piece} retrait(s) espèces ou sorties 'Divers' sans justificatif")

    prop_id = st.session_state.get("proposition_nouveau_dossier")
    if prop_id:
        if prop_id.get("nom") and not res["nom_detecte"]:
            res["nom_detecte"] = prop_id["nom"]
        if prop_id.get("ninea") or prop_id.get("rccm"):
            if res["statut_detecte"] == "Informel (Sans NINEA ni RCCM)":
                res["statut_detecte"] = "Entreprise Individuelle (SUARL / EI)"
                res["regime_detecte"] = "CGU (Contribution Globale Unique)"

    res["anomalies"] = list(dict.fromkeys(res["anomalies"]))
    if res["anomalies"]:
        res["retards_detectes"] = "Retards fiscaux / sociaux (< 1 an)"
    res["pieces_detectees"] = max(15, res["lignes_flux"] if res["lignes_flux"] > 0 else res["lignes_balance"])
    res["comptes_detectes"] = max(1, min(20, nb_sources_treso))

    if res["nb_fichiers"] > 0:
        parties = [f"{res['nb_fichiers']} document(s) réel(s) analysé(s)"]
        if res["lignes_balance"] > 0:
            parties.append(f"{res['lignes_balance']} lignes de balance")
        if res["lignes_flux"] > 0:
            parties.append(f"{res['lignes_flux']} mouvements relevés/factures ({res['volume_flux_fcfa']:,.0f} F CFA de flux)".replace(",", " "))
        if res["anomalies"]:
            parties.append("Alertes : " + " ; ".join(res["anomalies"]))
        res["resume_audit"] = " | ".join(parties)
    return res
def generer_pdf_ordonnance(infos_client, tarification, rapport_ia):
    pdf = OrdonnancePDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=18)

    audit_txt = nettoyer_texte_pdf(infos_client.get("audit_pieces", ""))
    lignes_audit = (len(audit_txt) // 95) + 1 if audit_txt else 0
    hauteur_cadre = 29 + (lignes_audit * 5)

    pdf.set_fill_color(244, 246, 249)
    pdf.set_draw_color(15, 37, 55)
    pdf.rect(10, 38, 190, hauteur_cadre, "FD")
    pdf.set_xy(14, 41)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(182, 6, nettoyer_texte_pdf(f"DOSSIER PROSPECT : {infos_client['nom'].upper()}")[:88], ln=True)

    pays_court = infos_client["pays"].split("(")[0].strip()
    secteur_court = infos_client["secteur"].split("/")[0].strip()
    statut_court = infos_client["statut"].split("(")[0].strip()
    regime_court = infos_client["regime"].split("(")[0].strip()

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(30, 30, 30)
    pdf.set_x(14)
    pdf.cell(90, 5.5, nettoyer_texte_pdf(f"Dirigeant : {infos_client['dirigeant']} ({infos_client['telephone']})")[:48])
    pdf.cell(92, 5.5, nettoyer_texte_pdf(f"Zone : {pays_court} | Secteur : {secteur_court}")[:48], ln=True)
    pdf.set_x(14)
    pdf.cell(90, 5.5, nettoyer_texte_pdf(f"Statut : {statut_court}")[:48])
    pdf.cell(92, 5.5, nettoyer_texte_pdf(f"Regime : {regime_court}")[:48], ln=True)
    pdf.set_x(14)
    pdf.cell(182, 5.5, nettoyer_texte_pdf(f"Volume : {infos_client['pieces']} pieces/mois | {infos_client['salaries']} salarie(s) | {infos_client['comptes']} compte(s) Banque/Mobile Money"), ln=True)
    if audit_txt:
        pdf.set_x(14)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_text_color(153, 27, 27)
        pdf.multi_cell(182, 4.8, f"Pieces reelles auditees : {audit_txt}")

    pdf.set_y(38 + hauteur_cadre + 5)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "1. PROPOSITION D'HONORAIRES & ARCHITECTURE DE MISSION", ln=True)

    pdf.set_fill_color(15, 37, 55)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(120, 8, "Prestation / Niveau d'Accompagnement", border=1, fill=True)
    pdf.cell(32, 8, "Charge Estimee", border=1, align="C", fill=True)
    pdf.cell(38, 8, "Honoraires HT", border=1, align="R", fill=True, ln=True)

    pdf.set_text_color(20, 20, 20)
    pdf.set_font("Helvetica", "", 9)

    if tarification["frais_demarrage"] > 0:
        lib_dem = nettoyer_texte_pdf(tarification["libelle_demarrage"])[:66]
        pdf.cell(120, 8, lib_dem, border=1)
        pdf.cell(32, 8, "Forfait unique", border=1, align="C")
        pdf.cell(38, 8, f"{tarification['frais_demarrage']:,.0f} F CFA".replace(",", " "), border=1, align="R", ln=True)

    pack_court = tarification["pack"].split("(")[0].strip()
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(120, 8, nettoyer_texte_pdf(f"Abonnement : {pack_court} (Outil SYSCOHADA inclus)"), border=1)
    pdf.cell(32, 8, f"{tarification['heures_mois']} h / mois", border=1, align="C")
    pdf.cell(38, 8, f"{tarification['forfait_mensuel']:,.0f} F CFA".replace(",", " "), border=1, align="R", ln=True)

    total_m1 = tarification["frais_demarrage"] + tarification["forfait_mensuel"]
    pdf.set_fill_color(250, 243, 214)
    pdf.cell(152, 8, "BUDGET TOTAL DE DEMARRAGE (1er Mois + Mise en conformite)", border=1, fill=True)
    pdf.cell(38, 8, f"{total_m1:,.0f} F CFA".replace(",", " "), border=1, align="R", fill=True, ln=True)

    pdf.ln(6)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "2. ORDONNANCE FINANCIERE, RISQUES & FEUILLE DE ROUTE", ln=True)

    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(30, 30, 30)
    for ligne in rapport_ia.split("\n"):
        ligne_clean = nettoyer_texte_pdf(ligne.strip())
        if not ligne_clean or set(ligne_clean) <= {"-", "_", "=", "*", "#"}:
            pdf.ln(3)
            continue
        ligne_clean = re.sub(r'(\S{65})(?=\S)', r'\1 ', ligne_clean)
        pdf.set_x(10)
        if ligne_clean.startswith("###") or ligne_clean.startswith("##") or ligne_clean.startswith("**"):
            titre = ligne_clean.replace("#", "").replace("*", "").strip()
            pdf.ln(2)
            pdf.set_x(10)
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(15, 37, 55)
            pdf.multi_cell(190, 5.5, titre)
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(30, 30, 30)
        else:
            texte_normal = ligne_clean.replace("**", "")
            pdf.multi_cell(190, 5, texte_normal)

    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(95, 6, "Bon pour accord - Le Client :", ln=False)
    pdf.cell(95, 6, "Le Cabinet AKSION FINEX :", ln=True)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(95, 14, "(Signature et cachet)", ln=False)
    pdf.cell(95, 14, "Direction Conseil & Audit", ln=True)

    return bytes(pdf.output())


def calculer_tarification_aksion(statut, pieces, salaries, comptes, retards, besoin_creation, besoin_bp, scan_pieces=None):
    scan_pieces = scan_pieces or {}
    pieces_reelles = max(pieces, int(scan_pieces.get("lignes_flux", 0)))
    nb_anom = len(scan_pieces.get("anomalies", []))
    vol_flux = float(scan_pieces.get("volume_flux_fcfa", 0.0)) + float(scan_pieces.get("ca_estime", 0.0))

    score = 10
    score += min(35, int(pieces_reelles * 0.25))
    score += min(20, salaries * 3)
    score += min(15, comptes * 4)
    score += 15 if retards != "Aucun retard (à jour)" else 0
    score += 5 if "Informel" in statut else 0
    score += min(15, nb_anom * 5)
    score = min(100, score)

    heures_mois = round(2.5 + (pieces_reelles * 0.035) + (salaries * 0.35) + (comptes * 0.6) + (nb_anom * 0.5), 1)

    prix_calcule = 40000 + (pieces_reelles * 320) + (salaries * 4500) + (comptes * 6000)
    if retards != "Aucun retard (à jour)" or nb_anom > 0:
        prix_calcule += 15000
    if vol_flux >= 25_000_000:
        prix_calcule += 25000

    forfait_mensuel = int(((prix_calcule + 4999) // 5000) * 5000)
    forfait_mensuel = max(50000, forfait_mensuel)

    if forfait_mensuel <= 65000:
        pack = "PACK ESSENTIEL (TPE / GIE / Démarrage)"
    elif forfait_mensuel <= 135000:
        pack = "PACK CROISSANCE (PME / Suivi Fiscal & Social)"
    else:
        pack = "PACK PILOTAGE DAF (Multi-flux / Trésorerie & Audit)"

    frais_demarrage = 0
    etapes_demarrage = []

    if besoin_creation or "Informel" in statut:
        frais_demarrage += 75000
        etapes_demarrage.append("Formalisation RCCM / NINEA / Bilan d'ouverture")
    if retards == "Retards fiscaux / sociaux (< 1 an)" or (nb_anom >= 1 and retards == "Aucun retard (à jour)"):
        frais_demarrage += 75000
        etapes_demarrage.append("Rattrapage comptable & assainissement des anomalies")
    elif retards == "Comptabilité bloquée / Contrôle en cours (> 1 an)" or nb_anom >= 3:
        frais_demarrage += 150000
        etapes_demarrage.append("Audit de reprise & assainissement complet")
    if besoin_bp:
        frais_demarrage += 100000
        etapes_demarrage.append("Business Plan & Dossier de financement")

    libelle_demarrage = " + ".join(etapes_demarrage) if etapes_demarrage else "Initialisation dossier & paramétrage SYSCOHADA"
    if frais_demarrage == 0:
        frais_demarrage = 25000

    return {
        "score": score,
        "heures_mois": heures_mois,
        "forfait_mensuel": forfait_mensuel,
        "pack": pack,
        "frais_demarrage": frais_demarrage,
        "libelle_demarrage": libelle_demarrage,
        "pieces_retenues": pieces_reelles
    }

def generer_diagnostic_secours(infos, tarif):
    est_sn = "SN" in infos["pays"] or "Sénégal" in infos["pays"]
    admin_fisc = "DGID (e-Tax)" if est_sn else "DGI (e-Impôts)"
    admin_soc = "IPRES / CSS / CFCE" if est_sn else "CNPS / FDFP"
    eco_annuelle = max(3600000, (350000 * 12)) - (tarif["forfait_mensuel"] * 12)
    bloc_audit = f"\n- **Preuves relevées sur vos pièces importées :** {infos['audit_pieces']}" if infos.get("audit_pieces") else ""

    return f"""### 1. DIAGNOSTIC CLINIQUE DES RISQUES (FISCAUX, SOCIAUX & TRÉSORERIE)
- **Vulnérabilité fiscale ({admin_fisc}) :** Avec un statut « {infos['statut']} » et une situation « {infos['retards']} », l'entreprise s'expose à une taxation d'office et à des pénalités de retard (jusqu'à 100 % des droits éludés). Les flux Wave, Orange Money et bancaires ({infos['comptes']} compte(s)) sont aujourd'hui traçables.
- **Risque social ({admin_soc}) :** Pour un effectif de {infos['salaries']} salarié(s), l'absence de bulletins conformes ou de télédéclarations DSN/CNPS entraîne des redressements rétroactifs et des blocages en cas d'inspection du travail.
- **Hémorragie de trésorerie :** Sans suivi comptable mensuel de vos {tarif['pieces_retenues']} pièces/mois, il est impossible de distinguer le chiffre d'affaires encaissé du bénéfice réel, favorisant les fuites de caisse et les agios bancaires.{bloc_audit}

### 2. ARGUMENTAIRE : POURQUOI STRUCTURER AVEC AKSION FINEX ?
- **Économie massive :** Un comptable interne à temps plein coûte entre 350 000 et 600 000 F CFA/mois (hors charges sociales). Avec le **{tarif['pack']}** à **{tarif['forfait_mensuel']:,} F CFA/mois**, vous économisez environ **{eco_annuelle:,} F CFA/an** tout en bénéficiant d'une supervision d'audit senior.
- **Crédibilité bancaire :** Seuls des états financiers SYSCOHADA certifiés ouvrent l'accès aux lignes de crédit et aux marchés publics ou privés.

### 3. FEUILLE DE ROUTE OPÉRATIONNELLE (DE LA CRÉATION À LA TENUE)
- **Étape 1 (Semaine 1) — {tarif['libelle_demarrage']} :** Constitution ou mise à jour des dossiers juridiques et fiscaux, création des journaux SYSCOHADA et paramétrage de votre espace dédié.
- **Étape 2 (Semaines 2 à 4) — Reprise & Collecte :** Ouverture du bilan initial, mise en place de la collecte digitale (factures, Wave, Orange Money, relevés bancaires).
- **Étape 3 (Chaque mois) — Pilotage Continu :** Saisie automatisée, rapprochements bancaires, déclarations fiscales ({admin_fisc}) et sociales ({admin_soc}), et remise de votre tableau de bord dirigeant.""".replace(",", " ")


def generer_diagnostic_ia(infos, tarif):
    cle_api = st.secrets.get("GEMINI_API_KEY", "")
    if not GENAI_DISPO or not cle_api:
        return generer_diagnostic_secours(infos, tarif), False
    try:
        client = genai.Client(api_key=cle_api)
        preuve_doc = f" Données réelles extraites des pièces du client : {infos['audit_pieces']}." if infos.get("audit_pieces") else ""
        demande = (
            f"Tu es l'associé fondateur d'AKSION FINEX (Dakar, espace OHADA). "
            f"Rédige en français clair une Ordonnance Financière structurée en 3 parties (1. Diagnostic des risques fiscaux/sociaux/trésorerie, "
            f"2. Argumentaire convaincant pour structurer et choisir AKSION FINEX, 3. Feuille de route création -> tenue comptable) pour : "
            f"{infos['nom']} ({infos['secteur']}, {infos['pays']}), statut {infos['statut']}, régime {infos['regime']}, "
            f"{tarif['pieces_retenues']} pièces/mois, {infos['salaries']} salarié(s), {infos['comptes']} compte(s), situation : {infos['retards']}.{preuve_doc} "
            f"Forfait recommandé : {tarif['pack']} à {tarif['forfait_mensuel']} F CFA/mois + démarrage {tarif['frais_demarrage']} F CFA."
        )
        rep = client.models.generate_content(model="gemini-2.5-flash", contents=demande)
        return (rep.text.strip() if rep and rep.text else generer_diagnostic_secours(infos, tarif)), True
    except Exception:
        return generer_diagnostic_secours(infos, tarif), False


def afficher(ctx):
    st.subheader("🩺 Consultation Client & Diagnostic Financier Intelligent (AKSION FINEX)")
    st.caption("Importez les pièces réelles du prospect (Balance, Relevés Banque/Wave/OM, Factures) pour pré-remplir automatiquement la fiche, puis corrigez ou complétez librement avant de lancer le diagnostic.")

    st.markdown("**📎 1. Importer les documents réels du prospect (Auto-remplissage instantané) :**")
    up_c1, up_c2 = st.columns(2)
    with up_c1:
        f_bal_p6 = st.file_uploader("Entreprise formelle : Balance / Grand Livre (Excel, CSV, PDF)", type=["xlsx", "xls", "csv", "pdf"], accept_multiple_files=True, key="p6_up_bal")
    with up_c2:
        f_flx_p6 = st.file_uploader("Informel / PME : Relevés Banque, Wave, OM ou Factures (PDF, Excel, CSV, JPG/PNG)", type=["pdf", "xlsx", "xls", "csv", "jpg", "jpeg", "png", "txt"], accept_multiple_files=True, key="p6_up_flx")

    sig_fichiers = tuple((f.name, f.size) for f in (f_bal_p6 or []) + (f_flx_p6 or []))
    if sig_fichiers != st.session_state.get("p6_sig_fichiers", ()):
        st.session_state["p6_sig_fichiers"] = sig_fichiers
        if sig_fichiers:
            scan_auto = analyser_pieces_prospect(f_bal_p6, f_flx_p6, ctx)
            st.session_state["p6_scan_auto"] = scan_auto
            if scan_auto["nom_detecte"]:
                st.session_state["p6_nom"] = scan_auto["nom_detecte"]
            st.session_state["p6_statut"] = scan_auto["statut_detecte"]
            st.session_state["p6_regime"] = scan_auto["regime_detecte"]
            st.session_state["p6_pieces"] = int(scan_auto["pieces_detectees"])
            st.session_state["p6_comptes"] = int(scan_auto["comptes_detectes"])
            st.session_state["p6_retards"] = scan_auto["retards_detectes"]
            st.session_state["p6_creation"] = ("Informel" in scan_auto["statut_detecte"])
            st.success(f"⚡ Auto-remplissage effectué depuis vos {len(sig_fichiers)} document(s) ! Vérifiez ou corrigez les champs ci-dessous si besoin.")
        else:
            st.session_state["p6_scan_auto"] = {}

    scan_courant = st.session_state.get("p6_scan_auto", {})
    if scan_courant.get("resume_audit"):
        st.info(f"🔎 **Pré-analyse détectée :** {scan_courant['resume_audit']}")

    st.markdown("**✍️ 2. Vérifier, corriger ou compléter les informations du prospect :**")
    with st.form("form_consult_p6"):
        c1, c2 = st.columns(2)
        with c1:
            nom_ent = st.text_input("Nom de l'entreprise ou projet :", key="p6_nom", placeholder="Ex: Société Teranga Négoce")
            dirigeant = st.text_input("Nom du dirigeant :", key="p6_dirigeant", placeholder="Ex: M. Moussa Ndiaye")
            tel = st.text_input("Téléphone / WhatsApp :", key="p6_tel", placeholder="Ex: +221 77 000 00 00")
            pays = st.selectbox("Pays / Juridiction :", ["Sénégal (SN - OHADA / CGI / IPRES-CSS)", "Côte d'Ivoire (CI - OHADA / CGI / CNPS)", "Zone UEMOA / CEMAC"], key="p6_pays")
            secteur = st.selectbox("Secteur d'activité :", ["Commerce, Négoce & Prestations", "BTP, Immobilier & Industrie", "Courtage d'Assurance (Code CIMA)", "Cabinet de Conseil / Profession Libérale"], key="p6_secteur")
        with c2:
            statut = st.selectbox("Statut actuel :", ["Informel (Sans NINEA ni RCCM)", "Entreprise Individuelle (SUARL / EI)", "Société (SARL / SA / SAS)", "GIE / Association"], key="p6_statut")
            regime = st.selectbox("Régime fiscal :", ["Non immatriculé / Informel", "CGU (Contribution Globale Unique)", "Régime Réel Normal / Simplifié"], key="p6_regime")
            pieces = st.number_input("Volume mensuel estimé (factures + reçus) :", min_value=5, max_value=2000, value=st.session_state.get("p6_pieces", 40), step=5, key="p6_pieces")
            salaries = st.number_input("Nombre de salariés :", min_value=0, max_value=200, value=st.session_state.get("p6_salaries", 2), step=1, key="p6_salaries")
            comptes = st.number_input("Comptes Banques + Wave / Orange Money :", min_value=1, max_value=20, value=st.session_state.get("p6_comptes", 2), step=1, key="p6_comptes")

        retards = st.selectbox("Situation comptable et fiscale actuelle :", [
            "Aucun retard (à jour)",
            "Retards fiscaux / sociaux (< 1 an)",
            "Comptabilité bloquée / Contrôle en cours (> 1 an)"
        ], key="p6_retards")
        b1, b2 = st.columns(2)
        with b1:
            besoin_creation = st.checkbox("Inclure la formalisation (RCCM / NINEA)", key="p6_creation")
        with b2:
            besoin_bp = st.checkbox("Inclure un Business Plan / Dossier bancaire", key="p6_bp")

        objectif = st.text_input("Objectif prioritaire du dirigeant :", value="Sortir de l'informel, éviter les redressements et structurer la trésorerie", key="p6_obj")
        btn_diag = st.form_submit_button("🩺 Valider & Générer l'Ordonnance Financière + Devis", type="primary", use_container_width=True)
    if btn_diag:
        if not nom_ent.strip():
            st.warning("Veuillez renseigner le nom de l'entreprise ou du projet.")
        else:
            with st.spinner("Génération de l'Ordonnance Financière AKSION FINEX..."):
                infos = {
                    "nom": nom_ent.strip(),
                    "dirigeant": dirigeant.strip() or "Non précisé",
                    "telephone": tel.strip() or "Non précisé",
                    "pays": pays,
                    "secteur": secteur,
                    "statut": statut,
                    "regime": regime,
                    "pieces": int(pieces),
                    "salaries": int(salaries),
                    "comptes": int(comptes),
                    "retards": retards,
                    "objectif": objectif.strip(),
                    "audit_pieces": scan_courant.get("resume_audit", "")
                }
                tarif = calculer_tarification_aksion(statut, pieces, salaries, comptes, retards, besoin_creation, besoin_bp, scan_courant)
                rapport_ia, mode_gemini = generer_diagnostic_ia(infos, tarif)
            st.session_state["consult_p6_res"] = {
                "infos": infos,
                "tarif": tarif,
                "scan": scan_courant,
                "rapport": rapport_ia,
                "gemini": mode_gemini
            }

    if "consult_p6_res" in st.session_state:
        res = st.session_state["consult_p6_res"]
        inf, trf, rap = res["infos"], res["tarif"], res["rapport"]
        st.divider()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Score Complexité", f"{trf['score']} / 100", f"{trf['pieces_retenues']} pièces retenues")
        m2.metric("Temps Consultant", f"{trf['heures_mois']} h / mois")
        m3.metric("Mise en Route (Unique)", f"{trf['frais_demarrage']:,.0f} F".replace(",", " "))
        m4.metric("Forfait Mensuel HT", f"{trf['forfait_mensuel']:,.0f} F".replace(",", " "), trf["pack"])

        st.markdown(rap)
        st.divider()
        b_pdf, b_cli = st.columns(2)
        with b_pdf:
            pdf_bytes = generer_pdf_ordonnance(inf, trf, rap)
            st.download_button(
                "📄 Télécharger l'Ordonnance Financière & Devis (PDF)",
                data=pdf_bytes,
                file_name=f"Ordonnance_AKSION_{inf['nom'].replace(' ', '_')}.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True
            )
        with b_cli:
            if st.button("✅ Le client accepte : Ouvrir sa Fiche Dossier", type="primary", use_container_width=True):
                cle_nv = f"{inf['nom'][:25]} (2026)"
                if "sauvegarder_session_dans_dossier" in ctx:
                    ctx["sauvegarder_session_dans_dossier"](st.session_state["dossier_actif_cle"])
                st.session_state["dossiers_clients"][cle_nv] = {
                    "raison_sociale": inf["nom"],
                    "secteur": inf["secteur"],
                    "pays": inf["pays"],
                    "identifiant_fiscal": "",
                    "rccm": "",
                    "adresse": f"Dirigeant : {inf['dirigeant']} | Tél : {inf['telephone']}",
                    "regime_depart": "Démarrage à zéro (Transition Informel -> Formel)" if "Informel" in inf["statut"] else "Reprise de comptabilité en cours d'exercice",
                    "exercice": "2026",
                    "honoraires_mensuels": trf["forfait_mensuel"],
                    "frais_demarrage": trf["frais_demarrage"],
                    "data": ctx["init_etat_dossier_vide"]()
                }
                st.session_state["dossier_actif_cle"] = cle_nv
                ctx["charger_dossier_dans_session"](cle_nv)
                dt_jour = datetime.now().strftime("%d/%m/%Y")
                tot_hon_m1 = float(trf["frais_demarrage"] + trf["forfait_mensuel"])
                if "enregistrer_operation_comptable" in ctx and "creer_titre_ouvert" in ctx:
                    ctx["enregistrer_operation_comptable"]([
                        {"Date": dt_jour, "Journal": "AC", "Piece": "HON-AKSION-01", "Compte": "632400", "Libelle": f"Honoraires AKSION FINEX ({trf['pack']} + Démarrage)", "Debit": tot_hon_m1, "Credit": 0.0},
                        {"Date": dt_jour, "Journal": "AC", "Piece": "HON-AKSION-01", "Compte": "401000", "Libelle": "Fournisseur Cabinet AKSION FINEX", "Debit": 0.0, "Credit": tot_hon_m1}
                    ], "Engagement Honoraires AKSION FINEX")
                    ctx["creer_titre_ouvert"]("Fournisseur (401)", "HON-AKSION-01", "Cabinet AKSION FINEX", dt_jour, 15, tot_hon_m1)
                ctx["sauvegarder_session_dans_dossier"](cle_nv)
                st.success(f"🎉 Dossier '{cle_nv}' créé, activé et honoraires de {tot_hon_m1:,.0f} F CFA enregistrés !".replace(",", " "))
                st.rerun()
