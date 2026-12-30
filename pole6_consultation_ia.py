import streamlit as st
import pandas as pd
from datetime import datetime
from fpdf import FPDF
import os

try:
    from google import genai
    from google.genai import types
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
        self.set_fill_color(15, 37, 55)  # Bleu Nuit #0F2537
        self.rect(0, 0, 210, 32, "F")
        if os.path.exists("logo_aksion_bleu.jpg"):
            self.image("logo_aksion_bleu.jpg", 10, 4, 24)
        self.set_xy(38, 7)
        self.set_font("Helvetica", "B", 15)
        self.set_text_color(212, 172, 13)  # Or Satiné #D4AC0D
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


def generer_pdf_ordonnance(infos_client, tarification, rapport_ia):
    pdf = OrdonnancePDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=18)

    # Bloc Identification Prospect
    pdf.set_fill_color(244, 246, 249)
    pdf.set_draw_color(15, 37, 55)
    pdf.rect(10, 38, 190, 28, "FD")
    pdf.set_xy(14, 41)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 6, nettoyer_texte_pdf(f"DOSSIER PROSPECT : {infos_client['nom'].upper()}"), ln=True)

    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(30, 30, 30)
    pdf.set_x(14)
    pdf.cell(95, 5.5, nettoyer_texte_pdf(f"Dirigeant : {infos_client['dirigeant']} ({infos_client['telephone']})"))
    pdf.cell(95, 5.5, nettoyer_texte_pdf(f"Pays / Zone : {infos_client['pays']} | Secteur : {infos_client['secteur']}"), ln=True)
    pdf.set_x(14)
    pdf.cell(95, 5.5, nettoyer_texte_pdf(f"Statut actuel : {infos_client['statut']}"))
    pdf.cell(95, 5.5, nettoyer_texte_pdf(f"Regime fiscal : {infos_client['regime']}"), ln=True)
    pdf.set_x(14)
    pdf.cell(0, 5.5, nettoyer_texte_pdf(f"Diagnostic : {infos_client['pieces']} pieces/mois | {infos_client['salaries']} salarie(s) | {infos_client['comptes']} compte(s) Banque/Mobile Money"), ln=True)

    pdf.ln(7)

    # Bloc Tarification & Forfait Recommandé
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "1. PROPOSITION D'HONORAIRES & ARCHITECTURE DE MISSION", ln=True)

    pdf.set_fill_color(15, 37, 55)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(115, 8, "Prestation / Niveau d'Accompagnement", border=1, fill=True)
    pdf.cell(35, 8, "Charge Estimee", border=1, align="C", fill=True)
    pdf.cell(40, 8, "Honoraires HT", border=1, align="R", fill=True, ln=True)

    pdf.set_text_color(20, 20, 20)
    pdf.set_font("Helvetica", "", 9.5)

    # Ligne 1 : Mise en route / Formalisation / Rattrapage
    if tarification["frais_demarrage"] > 0:
        pdf.cell(115, 8, nettoyer_texte_pdf(tarification["libelle_demarrage"]), border=1)
        pdf.cell(35, 8, "Forfait unique", border=1, align="C")
        pdf.cell(40, 8, f"{tarification['frais_demarrage']:,.0f} F CFA".replace(",", " "), border=1, align="R", ln=True)

    # Ligne 2 : Abonnement Mensuel
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(115, 8, nettoyer_texte_pdf(f"Abonnement Mensuel : {tarification['pack']} (Outil SYSCOHADA inclus)"), border=1)
    pdf.cell(35, 8, f"{tarification['heures_mois']} h / mois", border=1, align="C")
    pdf.cell(40, 8, f"{tarification['forfait_mensuel']:,.0f} F CFA".replace(",", " "), border=1, align="R", ln=True)

    # Ligne 3 : Total Premier Mois
    total_m1 = tarification["frais_demarrage"] + tarification["forfait_mensuel"]
    pdf.set_fill_color(250, 243, 214)
    pdf.cell(150, 8, "BUDGET TOTAL DE DEMARRAGE (1er Mois + Mise en conformite)", border=1, fill=True)
    pdf.cell(40, 8, f"{total_m1:,.0f} F CFA".replace(",", " "), border=1, align="R", fill=True, ln=True)

    pdf.ln(6)

    # Bloc Ordonnance & Feuille de route IA
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "2. ORDONNANCE FINANCIERE, RISQUES & FEUILLE DE ROUTE", ln=True)

    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(30, 30, 30)
    for ligne in rapport_ia.split("\n"):
        ligne_clean = nettoyer_texte_pdf(ligne.strip())
        if not ligne_clean:
            pdf.ln(3)
            continue
        if ligne_clean.startswith("###") or ligne_clean.startswith("##") or ligne_clean.startswith("**"):
            titre = ligne_clean.replace("#", "").replace("*", "").strip()
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(15, 37, 55)
            pdf.multi_cell(0, 5.5, titre)
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(30, 30, 30)
        else:
            texte_normal = ligne_clean.replace("**", "")
            pdf.multi_cell(0, 5, texte_normal)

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


def calculer_tarification_aksion(statut, pieces, salaries, comptes, retards, besoin_creation, besoin_bp):
    # Score de complexité (sur 100)
    score = 10
    score += min(35, int(pieces * 0.25))
    score += min(20, salaries * 3)
    score += min(15, comptes * 4)
    score += 15 if retards != "Aucun retard (à jour)" else 0
    score += 5 if "Informel" in statut else 0
    score = min(100, score)

    # Estimation temps consultant mensuel
    heures_mois = round(2.5 + (pieces * 0.035) + (salaries * 0.35) + (comptes * 0.6), 1)

    # Base tarifaire alignée sur la grille AKSION FINEX (Essentiel 50k / Croissance 100k / Pilotage DAF 200k)
    prix_calcule = 40000 + (pieces * 320) + (salaries * 4500) + (comptes * 6000)
    if retards != "Aucun retard (à jour)":
        prix_calcule += 15000

    # Arrondi au palier de 5 000 F CFA supérieur (anti-perte)
    forfait_mensuel = int(((prix_calcule + 4999) // 5000) * 5000)
    forfait_mensuel = max(50000, forfait_mensuel)

    if forfait_mensuel <= 65000:
        pack = "PACK ESSENTIEL (TPE / GIE / Démarrage)"
    elif forfait_mensuel <= 135000:
        pack = "PACK CROISSANCE (PME / Suivi Fiscal & Social)"
    else:
        pack = "PACK PILOTAGE DAF (Multi-flux / Trésorerie & Audit)"

    # Frais de démarrage / formalisation / rattrapage
    frais_demarrage = 0
    etapes_demarrage = []

    if besoin_creation or "Informel" in statut:
        frais_demarrage += 75000
        etapes_demarrage.append("Formalisation RCCM / NINEA / Bilan d'ouverture")
    if retards == "Retards fiscaux / sociaux (< 1 an)":
        frais_demarrage += 75000
        etapes_demarrage.append("Rattrapage comptable & régularisation fiscale")
    elif retards == "Comptabilité bloquée / Contrôle en cours (> 1 an)":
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
        "libelle_demarrage": libelle_demarrage
    }


def generer_diagnostic_secours(infos, tarif):
    est_sn = "SN" in infos["pays"] or "Sénégal" in infos["pays"]
    admin_fisc = "DGID (e-Tax)" if est_sn else "DGI (e-Impôts)"
    admin_soc = "IPRES / CSS / CFCE" if est_sn else "CNPS / FDFP"
    eco_annuelle = max(3600000, (350000 * 12)) - (tarif["forfait_mensuel"] * 12)

    return f"""### 1. DIAGNOSTIC CLINIQUE DES RISQUES (FISCAUX, SOCIAUX & TRÉSORERIE)
- **Vulnérabilité fiscale ({admin_fisc}) :** Avec un statut « {infos['statut']} » et une situation « {infos['retards']} », l'entreprise s'expose à une taxation d'office et à des pénalités de retard (jusqu'à 100 % des droits éludés). Les flux Wave, Orange Money et bancaires ({infos['comptes']} compte(s)) sont aujourd'hui traçables.
- **Risque social ({admin_soc}) :** Pour un effectif de {infos['salaries']} salarié(s), l'absence de bulletins conformes ou de télédéclarations DSN/CNPS entraîne des redressements rétroactifs et des blocages en cas d'inspection du travail.
- **Hémorragie de trésorerie :** Sans suivi comptable mensuel de vos {infos['pieces']} pièces/mois, il est impossible de distinguer le chiffre d'affaires encaissé du bénéfice réel, favorisant les fuites de caisse et les agios bancaires.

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
        demande = (
            f"Tu es l'associé fondateur d'AKSION FINEX (Dakar, espace OHADA). "
            f"Rédige en français clair une Ordonnance Financière structurée en 3 parties (1. Diagnostic des risques fiscaux/sociaux/trésorerie, "
            f"2. Argumentaire convaincant pour structurer et choisir AKSION FINEX, 3. Feuille de route création -> tenue comptable) pour : "
            f"{infos['nom']} ({infos['secteur']}, {infos['pays']}), statut {infos['statut']}, régime {infos['regime']}, "
            f"{infos['pieces']} pièces/mois, {infos['salaries']} salarié(s), {infos['comptes']} compte(s), situation : {infos['retards']}. "
            f"Forfait recommandé : {tarif['pack']} à {tarif['forfait_mensuel']} F CFA/mois + démarrage {tarif['frais_demarrage']} F CFA."
        )
        rep = client.models.generate_content(model="gemini-2.5-flash", contents=demande)
        return (rep.text.strip() if rep and rep.text else generer_diagnostic_secours(infos, tarif)), True
    except Exception:
        return generer_diagnostic_secours(infos, tarif), False
def afficher(ctx):
    st.subheader("🩺 Consultation Client & Diagnostic Financier Intelligent (AKSION FINEX)")
    st.caption("Évaluez la situation fiscale, sociale et comptable du prospect pour générer son Ordonnance Financière et son devis anti-perte.")

    with st.form("form_consult_p6"):
        c1, c2 = st.columns(2)
        with c1:
            nom_ent = st.text_input("Nom de l'entreprise ou projet :", placeholder="Ex: Société Teranga Négoce")
            dirigeant = st.text_input("Nom du dirigeant :", placeholder="Ex: M. Moussa Ndiaye")
            tel = st.text_input("Téléphone / WhatsApp :", placeholder="Ex: +221 77 000 00 00")
            pays = st.selectbox("Pays / Juridiction :", ["Sénégal (SN - OHADA / CGI / IPRES-CSS)", "Côte d'Ivoire (CI - OHADA / CGI / CNPS)", "Zone UEMOA / CEMAC"])
            secteur = st.selectbox("Secteur d'activité :", ["Commerce, Négoce & Prestations", "BTP, Immobilier & Industrie", "Courtage d'Assurance (Code CIMA)", "Cabinet de Conseil / Profession Libérale"])
        with c2:
            statut = st.selectbox("Statut actuel :", ["Informel (Sans NINEA ni RCCM)", "Entreprise Individuelle (SUARL / EI)", "Société (SARL / SA / SAS)", "GIE / Association"])
            regime = st.selectbox("Régime fiscal :", ["Non immatriculé / Informel", "CGU (Contribution Globale Unique)", "Régime Réel Normal / Simplifié"])
            pieces = st.number_input("Volume mensuel estimé (factures + reçus) :", min_value=5, max_value=2000, value=40, step=10)
            salaries = st.number_input("Nombre de salariés :", min_value=0, max_value=200, value=2, step=1)
            comptes = st.number_input("Comptes Banques + Wave / Orange Money :", min_value=1, max_value=20, value=2, step=1)

        retards = st.selectbox("Situation comptable et fiscale actuelle :", [
            "Aucun retard (à jour)",
            "Retards fiscaux / sociaux (< 1 an)",
            "Comptabilité bloquée / Contrôle en cours (> 1 an)"
        ])
        b1, b2 = st.columns(2)
        with b1:
            besoin_creation = st.checkbox("Inclure la formalisation (RCCM / NINEA)")
        with b2:
            besoin_bp = st.checkbox("Inclure un Business Plan / Dossier bancaire")

        objectif = st.text_input("Objectif prioritaire du dirigeant :", value="Sortir de l'informel, éviter les redressements et structurer la trésorerie")
        btn_diag = st.form_submit_button("🩺 Lancer le Diagnostic & Calculer les Honoraires", type="primary", use_container_width=True)

    if btn_diag:
        if not nom_ent.strip():
            st.warning("Veuillez renseigner le nom de l'entreprise ou du projet.")
        else:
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
                "objectif": objectif.strip()
            }
            tarif = calculer_tarification_aksion(statut, pieces, salaries, comptes, retards, besoin_creation, besoin_bp)
            with st.spinner("Rédaction de l'Ordonnance Financière AKSION FINEX en cours..."):
                rapport_ia, mode_gemini = generer_diagnostic_ia(infos, tarif)
            st.session_state["consult_p6_res"] = {
                "infos": infos,
                "tarif": tarif,
                "rapport": rapport_ia,
                "gemini": mode_gemini
            }

    if "consult_p6_res" in st.session_state:
        res = st.session_state["consult_p6_res"]
        inf, trf, rap = res["infos"], res["tarif"], res["rapport"]
        st.divider()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Score Complexité", f"{trf['score']} / 100")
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
                    "data": ctx["init_etat_dossier_vide"]()
                }
                st.session_state["dossier_actif_cle"] = cle_nv
                ctx["charger_dossier_dans_session"](cle_nv)
                st.success(f"🎉 Dossier '{cle_nv}' créé et activé !")
                st.rerun()

