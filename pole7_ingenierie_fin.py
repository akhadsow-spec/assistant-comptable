import streamlit as st
import pandas as pd
import os
import math
from datetime import datetime
from fpdf import FPDF

try:
    from google import genai
    GENAI_DISPO = True
except ImportError:
    GENAI_DISPO = False

def fmt_fcfa(val):
    return f"{val:,.0f} F CFA".replace(",", " ")

def fmt_m_fcfa(val):
    if abs(val) >= 1_000_000:
        return f"{val / 1_000_000:,.2f} M F CFA".replace(",", " ").replace(".", ",")
    return fmt_fcfa(val)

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

def appeler_gemini_intelligent(prompt_texte):
    cle_api = st.secrets.get("GEMINI_API_KEY", "")
    if not GENAI_DISPO or not cle_api:
        return "", False, "Mode Expert Hors-Ligne"
    try:
        client = genai.Client(api_key=cle_api)
        modeles_cibles = ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.0-flash"]
        try:
            dispos = [
                m.name.replace("models/", "")
                for m in client.models.list()
                if "gemini" in m.name.lower() and "flash" in m.name.lower() or "pro" in m.name.lower()
            ]
            recents = sorted([m for m in dispos if any(v in m for v in ["2.5", "3.", "latest"])], reverse=True)
            modeles_cibles = list(dict.fromkeys(recents + modeles_cibles))
        except Exception:
            pass

        for mod in modeles_cibles:
            try:
                rep = client.models.generate_content(model=mod, contents=prompt_texte)
                if rep and rep.text and rep.text.strip():
                    return rep.text.strip(), True, mod
            except Exception:
                continue
    except Exception:
        pass
    return "", False, "Mode Expert Hors-Ligne"

class MemorandumPDF(FPDF):
    def header(self):
        self.set_fill_color(15, 37, 55)
        self.rect(0, 0, 210, 32, "F")
        if os.path.exists("logo_aksion_bleu.jpg"):
            self.image("logo_aksion_bleu.jpg", 10, 4, 24)
        self.set_xy(38, 7)
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(212, 172, 13)
        self.cell(0, 7, "AKSION FINEX - DIRECTION ADMINISTRATIVE & FINANCIERE", ln=True)
        self.set_x(38)
        self.set_font("Helvetica", "", 8.2)
        self.set_text_color(255, 255, 255)
        self.cell(0, 5, "PILOTAGE TRESORERIE & CROISSANCE  |  DOSSIER DE CREDIT BANQUE & MOBILE MONEY  |  UEMOA", ln=True)
        self.set_x(38)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(212, 172, 13)
        self.cell(0, 5, f"Memorandum Strategique & Bancaire - Edite le {datetime.now().strftime('%d/%m/%Y')}", ln=True)
        self.ln(8)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 110, 120)
        self.cell(0, 10, f"AKSION FINEX - DAF Externalisee & Ingenierie Financiere - Page {self.page_no()}/{{nb}}", align="C")

def extraire_donnees_reelles_dossier():
    jc = st.session_state.get("journal_central", pd.DataFrame())
    t_ouv = st.session_state.get("titres_ouverts", pd.DataFrame())

    solde_banques = 0.0
    solde_momo = 0.0
    solde_caisse = 0.0
    enc_banques = 0.0
    enc_momo = 0.0
    ca_reel = 0.0
    achats_reels = 0.0
    charges_fixes_reelles = 0.0
    nb_ecritures = 0

    if isinstance(jc, pd.DataFrame) and not jc.empty:
        nb_ecritures = len(jc)
        c_str = jc["Compte"].astype(str).str.strip()
        deb = jc["Debit"].fillna(0.0)
        cred = jc["Credit"].fillna(0.0)

        m_mm = c_str.str.startswith("52199")
        m_bq = c_str.str.startswith(("51", "52", "53", "54")) & (~m_mm)
        m_ca = c_str.str.startswith(("57", "58"))

        solde_momo = float(deb[m_mm].sum() - cred[m_mm].sum())
        solde_banques = float(deb[m_bq].sum() - cred[m_bq].sum())
        solde_caisse = float(deb[m_ca].sum() - cred[m_ca].sum())

        enc_momo = float(deb[m_mm].sum())
        enc_banques = float(deb[m_bq].sum())

        m_ca_cpt = c_str.str.startswith("70")
        ca_reel = float(cred[m_ca_cpt].sum() - deb[m_ca_cpt].sum())

        m_ach = c_str.str.startswith(("601", "602", "604", "605"))
        achats_reels = float(deb[m_ach].sum() - cred[m_ach].sum())

        m_cf = c_str.str.startswith(("61", "62", "63", "64", "65", "66"))
        charges_fixes_reelles = float(deb[m_cf].sum() - cred[m_cf].sum())

    creances_clients = 0.0
    dettes_fournisseurs = 0.0
    if isinstance(t_ouv, pd.DataFrame) and not t_ouv.empty:
        creances_clients = float(t_ouv[(t_ouv["Type"] == "Client (411)") & (t_ouv["Reste_A_Payer"] > 0)]["Reste_A_Payer"].sum())
        dettes_fournisseurs = float(t_ouv[(t_ouv["Type"] == "Fournisseur (401)") & (t_ouv["Reste_A_Payer"] > 0)]["Reste_A_Payer"].sum())

    treso_totale = solde_banques + solde_momo + solde_caisse
    benefice_estime = ca_reel - achats_reels - charges_fixes_reelles
    marge_nette_pct = round((benefice_estime / ca_reel) * 100.0, 1) if ca_reel > 0 else 18.0
    marge_nette_pct = max(2.0, min(65.0, marge_nette_pct))

    return {
        "nb_ecritures": nb_ecritures,
        "solde_banques": solde_banques,
        "solde_momo": solde_momo,
        "solde_caisse": solde_caisse,
        "treso_totale": treso_totale,
        "enc_banques": enc_banques,
        "enc_momo": enc_momo,
        "ca_reel": ca_reel,
        "achats_reels": achats_reels,
        "charges_fixes_reelles": charges_fixes_reelles,
        "benefice_estime": benefice_estime,
        "marge_nette_pct": marge_nette_pct,
        "creances_clients": creances_clients,
        "dettes_fournisseurs": dettes_fournisseurs
    }

def calculer_repartition_et_objectifs(treso_dispo, charges_fixes_mois, dettes_exigibles, ca_mois, achats_mois, benefice_cible, panier_moyen, secteur):
    sec_low = secteur.lower()
    if "btp" in sec_low or "industrie" in sec_low:
        part_reappro = 0.55
        mois_securite = 1.5
    elif "commerce" in sec_low or "négoce" in sec_low:
        part_reappro = 0.60
        mois_securite = 1.25
    else:
        part_reappro = 0.25
        mois_securite = 1.5

    benefice_actuel = ca_mois - achats_mois - charges_fixes_mois
    taux_marge_brute = max(0.10, (ca_mois - achats_mois) / ca_mois) if ca_mois > 0 else 0.35

    reserve_y = round((charges_fixes_mois * mois_securite) + dettes_exigibles, 0)
    excedent_apres_y = max(0.0, treso_dispo - reserve_y)

    plafond_perso_benef = max(0.0, benefice_actuel * 0.45)
    budget_z_perso = round(min(excedent_apres_y * 0.25, plafond_perso_benef), 0)

    reste_apres_z = max(0.0, excedent_apres_y - budget_z_perso)
    budget_x_marchandises = round(reste_apres_z * part_reappro, 0)
    budget_w_placement = max(0.0, reste_apres_z - budget_x_marchandises)

    seuil_rentabilite_ca = round(charges_fixes_mois / taux_marge_brute, 0)
    ca_objectif_requis = round((charges_fixes_mois + benefice_cible) / taux_marge_brute, 0)
    ca_manquant = max(0.0, ca_objectif_requis - ca_mois)
    ventes_supp_nb = int(math.ceil(ca_manquant / max(1.0, panier_moyen)))
    croissance_requise_pct = round((ca_manquant / max(1.0, ca_mois)) * 100.0, 1) if ca_mois > 0 else 100.0

    return {
        "benefice_actuel": benefice_actuel,
        "taux_marge_brute_pct": round(taux_marge_brute * 100, 1),
        "reserve_y": reserve_y,
        "budget_x": budget_x_marchandises,
        "budget_z": budget_z_perso,
        "budget_w": budget_w_placement,
        "deficit_securite": max(0.0, reserve_y - treso_dispo),
        "seuil_rentabilite_ca": seuil_rentabilite_ca,
        "ca_objectif_requis": ca_objectif_requis,
        "ca_manquant": ca_manquant,
        "ventes_supp_nb": ventes_supp_nb,
        "croissance_requise_pct": croissance_requise_pct
    }

def generer_conseil_booster_ia(dos, treso_dispo, ca_mois, benefice_cible, rep_obj):
    prompt = (
        f"Tu es l'associe directeur d'AKSION FINEX (Dakar, espace OHADA). "
        f"Redige en francais clair, percutant et chiffre un conseil d'accompagnement strategique pour le dirigeant de {dos['raison_sociale']} ({dos['secteur']}, {dos['pays']}) :\n"
        f"- Tresorerie reelle disponible aujourd'hui : {fmt_fcfa(treso_dispo)}\n"
        f"- Repartition securisee calculee : Reserve sacree Charges Fixes & Dettes (Y) = {fmt_fcfa(rep_obj['reserve_y'])} | "
        f"Budget Achats/Marchandises autorise (X) = {fmt_fcfa(rep_obj['budget_x'])} | "
        f"Prelevement Personnel Dirigeant autorise (Z) = {fmt_fcfa(rep_obj['budget_z'])} | "
        f"Tresorerie oisive a fructifier (W) = {fmt_fcfa(rep_obj['budget_w'])}\n"
        f"- Performance & Objectifs : CA mensuel actuel = {fmt_fcfa(ca_mois)} | Benefice mensuel actuel = {fmt_fcfa(rep_obj['benefice_actuel'])} | "
        f"Seuil de rentabilite (Point mort) = {fmt_fcfa(rep_obj['seuil_rentabilite_ca'])} | "
        f"Objectif de benefice mensuel souhaite = {fmt_fcfa(benefice_cible)} -> Il faut atteindre {fmt_fcfa(rep_obj['ca_objectif_requis'])} de CA "
        f"(soit +{fmt_fcfa(rep_obj['ca_manquant'])} ou +{rep_obj['ventes_supp_nb']} ventes/clients supplementaires).\n"
        f"Structure ta reponse en 3 blocs courts avec des chiffres exacts : 1. Verdict sur l'argent disponible (ce qu'il peut depenser sans danger), "
        f"2. Plan d'attaque chiffre pour atteindre son objectif de benefice (ventes, prix, clients), 3. Fructification de l'argent qui dort."
    )
    txt_ia, ok_ia, mod_utilise = appeler_gemini_intelligent(prompt)
    if ok_ia:
        return txt_ia, mod_utilise

    secours = (
        f"### 1. VERDICT TRESORERIE : CE QUE VOUS POUVEZ DEPENSER SANS DANGER\n"
        f"- **Reserve intouchable (Y) = {fmt_fcfa(rep_obj['reserve_y'])} :** Bloquez imperativement cette somme pour payer vos salaires, loyers et fournisseurs exigibles sans tension.\n"
        f"- **Budget Marchandises / Production (X) = {fmt_fcfa(rep_obj['budget_x'])} :** Vous pouvez engager ce montant des cette semaine pour reconstituer vos stocks ou lancer vos chantiers.\n"
        f"- **Prelevement Personnel Dirigeant (Z) = {fmt_fcfa(rep_obj['budget_z'])} :** C'est votre remuneration securisee du mois, adossee a votre benefice reel ({fmt_fcfa(rep_obj['benefice_actuel'])}).\n"
        f"- **Argent qui dort a fructifier (W) = {fmt_fcfa(rep_obj['budget_w'])} :** Cet excedent ne doit pas rester improductif sur un compte courant.\n\n"
        f"### 2. PLAN BOOSTER POUR ATTEINDRE VOTRE OBJECTIF DE {fmt_fcfa(benefice_cible)} / MOIS\n"
        f"- **Votre Point Mort (Seuil de Rentabilite) :** Vous devez realiser au minimum **{fmt_fcfa(rep_obj['seuil_rentabilite_ca'])}** de ventes par mois juste pour couvrir vos charges fixes.\n"
        f"- **Cap vers votre objectif :** Avec une marge brute de **{rep_obj['taux_marge_brute_pct']} %**, il faut porter votre chiffre d'affaires mensuel a **{fmt_fcfa(rep_obj['ca_objectif_requis'])}**, soit **+{fmt_fcfa(rep_obj['ca_manquant'])}** (+{rep_obj['croissance_requise_pct']} %).\n"
        f"- **Action commerciale concrete :** Cela represente exactement **{rep_obj['ventes_supp_nb']} vente(s) ou client(s) supplementaire(s)** ce mois-ci (ou l'augmentation du panier moyen par des offres groupees et la relance de vos clients dormants).\n\n"
        f"### 3. FRUCTIFICATION & ACCES AU FINANCEMENT\n"
        f"- En placant votre excedent **W ({fmt_fcfa(rep_obj['budget_w'])})** en DAT bancaire ou Titres Publics UMOA-Titres (6,5 % a 7,5 % net), vous generez des revenus financiers complementaires tout en renforcant votre dossier aupres de votre banque."
    )
    return secours, "Moteur Expert AKSION FINEX (Hors-Ligne)"

def calculer_scoring_bancaire_momo(flux_momo_mois, flux_banque_mois, marge_nette_pct, anciennete_mois, incidents_paiement, dettes_existantes):
    ca_mensuel_tot = flux_momo_mois + flux_banque_mois
    ca_annuel = ca_mensuel_tot * 12.0
    ebe_estime_mois = ca_mensuel_tot * (marge_nette_pct / 100.0)

    pts_volume = min(25, int((ca_mensuel_tot / 15_000_000) * 25))
    pts_marge = min(25, int((marge_nette_pct / 25.0) * 25))
    pts_anciennete = min(20, int((anciennete_mois / 36.0) * 20))
    ratio_momo = (flux_momo_mois / max(1.0, ca_mensuel_tot)) * 100.0
    pts_digital = 15 if 20 <= ratio_momo <= 85 else 10
    penalite_inc = min(25, incidents_paiement * 8)

    score_global = max(15, min(98, 15 + pts_volume + pts_marge + pts_anciennete + pts_digital - penalite_inc))

    if score_global >= 85:
        notation = "AAA / AA (Prime Bancable)"
        taux_estime = 8.5
    elif score_global >= 70:
        notation = "A / BBB (Bancable Standard)"
        taux_estime = 10.5
    elif score_global >= 55:
        notation = "BB (Bancable avec Garantie / Nantissement Flux)"
        taux_estime = 12.5
    else:
        notation = "B / C (Structuration Prealable Requise)"
        taux_estime = 14.5

    capacite_remb_mensuelle = max(0.0, (ebe_estime_mois * 0.45) - (dettes_existantes / 12.0))
    enveloppe_credit_24m = round(capacite_remb_mensuelle * 20.5, -4)
    ligne_tresorerie_ct = round(ca_mensuel_tot * 0.35, -4)

    return {
        "score": score_global,
        "notation": notation,
        "ca_annuel": ca_annuel,
        "ebe_mois": ebe_estime_mois,
        "taux_estime": taux_estime,
        "capacite_mensuelle": capacite_remb_mensuelle,
        "enveloppe_24m": max(0.0, enveloppe_credit_24m),
        "ligne_ct": max(0.0, ligne_tresorerie_ct),
        "ratio_momo": ratio_momo
    }

def generer_memorandum_bancaire_pdf(dos, scoring, allocation_treso, rep_obj, score_gouvernance):
    pdf = MemorandumPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=18)

    pdf.set_fill_color(244, 246, 249)
    pdf.set_draw_color(15, 37, 55)
    pdf.rect(10, 38, 190, 26, "FD")
    pdf.set_xy(14, 41)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(182, 6, nettoyer_texte_pdf(f"MEMORANDUM STRATEGIQUE & DOSSIER BANQUE : {dos['raison_sociale'].upper()}")[:88], ln=True)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(35, 35, 35)
    pdf.cell(182, 5.5, nettoyer_texte_pdf(f"Secteur : {dos['secteur']} | Juridiction : {dos['pays'].split('(')[0].strip()} | Exercice : {dos['exercice']}"), ln=True)
    pdf.set_x(14)
    pdf.cell(182, 5.5, nettoyer_texte_pdf(f"NINEA : {dos.get('identifiant_fiscal') or 'En cours'} | RCCM : {dos.get('rccm') or 'En cours'} | Indice Gouvernance DAF : {score_gouvernance} %"), ln=True)

    pdf.ln(7)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "1. ALLOCATION SECURISEE DE TRESORERIE & PLAN D'OBJECTIFS", ln=True)
    lignes_rep = [
        ("Reserve Intouchable Charges Fixes & Dettes (Y)", fmt_fcfa(rep_obj["reserve_y"])),
        ("Budget Achats / Marchandises Autorise (X)", fmt_fcfa(rep_obj["budget_x"])),
        ("Prelevement Personnel Dirigeant Securise (Z)", fmt_fcfa(rep_obj["budget_z"])),
        ("Tresorerie Excedentaire a Fructifier (W)", fmt_fcfa(rep_obj["budget_w"])),
        ("Seuil de Rentabilite Mensuel (Point Mort)", fmt_fcfa(rep_obj["seuil_rentabilite_ca"])),
        ("CA Cible pour Objectif Benefice (+Ventes requises)", f"{fmt_fcfa(rep_obj['ca_objectif_requis'])} (+{rep_obj['ventes_supp_nb']} ventes)")
    ]
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(20, 20, 20)
    for k_r, v_r in lignes_rep:
        pdf.cell(105, 6, nettoyer_texte_pdf(k_r), border=1)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(85, 6, nettoyer_texte_pdf(v_r), border=1, align="R", ln=True)
        pdf.set_font("Helvetica", "", 9)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "2. NOTATION CREDIT BANCAIRE & MOBILE MONEY (WAVE / ORANGE MONEY)", ln=True)
    lignes_sc = [
        ("Score de Solvabilite & Notation", f"{scoring['score']} / 100 - {scoring['notation']}"),
        ("Chiffre d'Affaires Annuel Reconstitue", fmt_fcfa(scoring["ca_annuel"])),
        ("Part des Flux Digitaux (Wave / Orange Money)", f"{scoring['ratio_momo']:.1f} % du volume total"),
        ("Capacite Mensuelle de Remboursement", fmt_fcfa(scoring["capacite_mensuelle"])),
        ("Enveloppe Moyen Terme (24 mois) Eligible", f"{fmt_fcfa(scoring['enveloppe_24m'])} (Taux indicatif {scoring['taux_estime']} %)"),
        ("Ligne de Tresorerie / Decouvert Autorise", fmt_fcfa(scoring["ligne_ct"]))
    ]
    for k_s, v_s in lignes_sc:
        pdf.cell(105, 6, nettoyer_texte_pdf(k_s), border=1)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(85, 6, nettoyer_texte_pdf(v_s), border=1, align="R", ln=True)
        pdf.set_font("Helvetica", "", 9)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "3. STRATEGIE DE PLACEMENT DE LA TRESORERIE EXCEDENTAIRE (UEMOA)", ln=True)
    pdf.set_font("Helvetica", "", 9.2)
    pdf.set_text_color(25, 25, 25)
    pdf.multi_cell(190, 5.2, nettoyer_texte_pdf(
        f"Tresorerie investissable (hors matelas de securite) : {fmt_fcfa(allocation_treso['capital_investi'])} | "
        f"Rendement annuel moyen pondere : {allocation_treso['rendement_moyen']:.2f} % | "
        f"Gains financiers nets estimes sur 12 mois : +{fmt_fcfa(allocation_treso['gain_12m'])}."
    ))

    return bytes(pdf.output())

def afficher(ctx):
    dos = ctx["dos"]
    donnees_reelles = extraire_donnees_reelles_dossier()

    st.subheader(f"🏦 Direction Administrative & Financière (DAF) & Ingénierie — {dos['raison_sociale']}")
    if donnees_reelles["nb_ecritures"] > 0:
        st.success(
            f"🔗 **Connexion Temps Réel Pôle 3 & Comptabilité :** {donnees_reelles['nb_ecritures']} écritures analysées | "
            f"Trésorerie Réelle = **{fmt_fcfa(donnees_reelles['treso_totale'])}** "
            f"(Banques : {fmt_fcfa(donnees_reelles['solde_banques'])} | Wave/OM : {fmt_fcfa(donnees_reelles['solde_momo'])} | Caisse : {fmt_fcfa(donnees_reelles['solde_caisse'])})"
        )
    else:
        st.info("💡 **Mode Simulation / Démarrage :** Aucune écriture encore saisie dans ce dossier — les montants sont pré-remplis avec des valeurs types modifiables et se synchroniseront automatiquement dès vos premières saisies en Pôle 2 ou Pôle 3.")

    sp7_1, sp7_2, sp7_3, sp7_4 = st.tabs([
        "🏛️ 7.1 Direction Administrative & Gouvernance DAF",
        "🚀 7.2 Trésorerie Réelle (X/Y/Z) & Booster Objectifs IA",
        "💳 7.3 Scoring Crédit (Banque & Mobile Money)",
        "📈 7.4 Placements UEMOA & Dossier Banque PDF"
    ])

    with sp7_1:
        st.subheader("🏛️ Secrétariat Général, Gouvernance OHADA & ROI de la DAF Externalisée")
        if "gouvernance_daf" not in st.session_state:
            st.session_state["gouvernance_daf"] = {
                "1. Tenue à jour des registres légaux (RCCM, NINEA, Statuts, Registre du personnel)": True,
                "2. Contrôle et archivage des contrats clés (Baux commerciaux, Fournisseurs, Clients)": True,
                "3. Couverture Assurances obligatoires (RC Pro, Multirisque locaux, Flotte auto)": False,
                "4. Séparation stricte des pouvoirs (Double validation paiements & caisse)": True,
                "5. Arrêté annuel des comptes & convocation AGO d'approbation (< 6 mois après clôture)": False,
                "6. Tableau de bord mensuel Direction (Trésorerie, Marges, DSO Clients, Fiscalité)": True
            }

        c_gov1, c_gov2 = st.columns([3, 2])
        with c_gov1:
            st.markdown("**📋 Audit de Conformité Administrative & Gouvernance (Acte Uniforme OHADA) :**")
            nb_gov_ok = 0
            for item_g, val_g in st.session_state["gouvernance_daf"].items():
                st.session_state["gouvernance_daf"][item_g] = st.checkbox(item_g, value=val_g, key=f"gov_{item_g[:3]}")
                if st.session_state["gouvernance_daf"][item_g]:
                    nb_gov_ok += 1
            score_gov = int((nb_gov_ok / len(st.session_state["gouvernance_daf"])) * 100)
            st.session_state["score_gouvernance_p7"] = score_gov
            st.progress(score_gov / 100.0)
            st.metric("Indice de Maturité Administrative & Gouvernance", f"{score_gov} %", f"{nb_gov_ok} / {len(st.session_state['gouvernance_daf'])} piliers conformes")

        with c_gov2:
            st.markdown("**💰 Simulateur ROI : DAF Salarié vs DAF Externalisée AKSION FINEX**")
            salaire_daf_interne = st.number_input("Coût mensuel d'un DAF salarié (Brut + Charges) :", min_value=500000.0, value=1500000.0, step=100000.0, key="sal_daf7")
            forfait_aksion_daf = float(dos.get("honoraires_mensuels", 250000.0)) or 250000.0
            forfait_aksion_daf = st.number_input("Forfait mensuel DAF Externalisée AKSION FINEX :", min_value=50000.0, value=forfait_aksion_daf, step=25000.0, key="hon_daf7")
            eco_annuelle_daf = max(0.0, (salaire_daf_interne - forfait_aksion_daf) * 12)
            st.metric("Économie Annuelle Nette pour l'Entreprise", fmt_fcfa(eco_annuelle_daf), f"-{((salaire_daf_interne - forfait_aksion_daf)/salaire_daf_interne*100):.0f} % de coûts fixes")

        st.divider()
        st.markdown("**📅 Échéancier Administratif & Contractuel (Baux, Assurances, Agréments, AGO) :**")
        if "echeancier_admin_p7" not in st.session_state:
            st.session_state["echeancier_admin_p7"] = [
                {"Catégorie": "Juridique OHADA", "Document / Obligation": "Assemblée Générale Ordinaire d'approbation des comptes", "Échéance": "30/06/2027", "Statut": "🟡 À préparer"},
                {"Catégorie": "Assurance", "Document / Obligation": "Renouvellement Police Multirisque & RC Professionnelle", "Échéance": "31/03/2027", "Statut": "🟢 Actif"},
                {"Catégorie": "Immobilier", "Document / Obligation": "Révision / Renouvellement Bail Commercial Siège", "Échéance": "31/12/2027", "Statut": "🟢 Actif"},
            ]
        st.session_state["echeancier_admin_p7"] = st.data_editor(
            pd.DataFrame(st.session_state["echeancier_admin_p7"]),
            num_rows="dynamic",
            use_container_width=True,
            key="ed_admin_p7"
        ).to_dict(orient="records")

    with sp7_2:
        st.subheader("🚀 Copilote Trésorerie Réelle (Répartition X / Y / Z / W) & Booster d'Objectifs IA")
        st.caption(f"Analyse basée sur les flux réels enregistrés dans le dossier **{dos['raison_sociale']}** ({dos['secteur']}) pour conseiller le dirigeant sans jamais mettre son activité en danger.")

        r1, r2, r3 = st.columns(3)
        with r1:
            treso_reelle_in = st.number_input(
                "💰 Trésorerie Réelle Disponible (Pôle 3) :",
                value=float(donnees_reelles["treso_totale"]) if donnees_reelles["nb_ecritures"] > 0 else 18500000.0,
                step=250000.0,
                key="p7_treso_reel"
            )
            dettes_exig_in = st.number_input(
                "📤 Dettes Fournisseurs & Impôts Exigibles (401/44) :",
                min_value=0.0,
                value=float(donnees_reelles["dettes_fournisseurs"]),
                step=100000.0,
                key="p7_dettes_ex"
            )
        with r2:
            ca_mois_in = st.number_input(
                "📈 Ventes / Chiffre d'Affaires Mensuel (70x) :",
                min_value=0.0,
                value=float(donnees_reelles["ca_reel"]) if donnees_reelles["ca_reel"] > 0 else 12000000.0,
                step=250000.0,
                key="p7_ca_mois"
            )
            achats_mois_in = st.number_input(
                "📦 Achats Marchandises / Matières Mensuels (60x) :",
                min_value=0.0,
                value=float(donnees_reelles["achats_reels"]) if donnees_reelles["achats_reels"] > 0 else 7200000.0,
                step=250000.0,
                key="p7_ach_mois"
            )
        with r3:
            cf_mois_in = st.number_input(
                "🏢 Charges Fixes Mensuelles (Salaires, Loyers, Eau/Élec) :",
                min_value=0.0,
                value=float(donnees_reelles["charges_fixes_reelles"]) if donnees_reelles["charges_fixes_reelles"] > 0 else 2800000.0,
                step=100000.0,
                key="p7_cf_mois"
            )
            benef_cible_in = st.number_input(
                "🎯 Objectif de Bénéfice Net Mensuel Souhaité :",
                min_value=0.0,
                value=max(3000000.0, round(ca_mois_in * 0.25, -5)),
                step=250000.0,
                key="p7_ben_cible"
            )

        panier_moy_in = st.number_input("🛒 Panier Moyen par Client / Vente (pour calculer le nombre de clients à conquérir) :", min_value=1000.0, value=250000.0, step=25000.0, key="p7_panier")

        rep_obj = calculer_repartition_et_objectifs(
            treso_reelle_in, cf_mois_in, dettes_exig_in, ca_mois_in, achats_mois_in, benef_cible_in, panier_moy_in, dos["secteur"]
        )
        st.session_state["rep_obj_p7"] = rep_obj

        st.markdown("### 🧭 1. Répartition Intelligente de l'Argent Disponible (Zéro Danger)")
        if rep_obj["deficit_securite"] > 0:
            st.error(f"🚨 **ALERTE SÉCURITÉ :** Il manque **{fmt_fcfa(rep_obj['deficit_securite'])}** pour couvrir la réserve sacrée des charges fixes et dettes. **Bloquez tout prélèvement personnel (Z = 0 F CFA)** et accélérez l'encaissement des **{fmt_fcfa(donnees_reelles['creances_clients'])}** de créances clients !")
        else:
            st.success("✅ **Trésorerie Saine :** Vos charges fixes et dettes sont 100 % couvertes. Voici exactement comment répartir le reste sans mettre l'activité en danger :")

        e1, e2, e3, e4 = st.columns(4)
        e1.metric("🔒 Y : Réserve Charges Fixes & Dettes", fmt_fcfa(rep_obj["reserve_y"]), "Intouchable (Sécurité)")
        e2.metric("📦 X : Budget Marchandises / Activité", fmt_fcfa(rep_obj["budget_x"]), "Autorisé réapprovisionnement")
        e3.metric("👤 Z : Besoins Personnels Dirigeant", fmt_fcfa(rep_obj["budget_z"]), "Plafonné sur bénéfice réel")
        e4.metric("💎 W : Argent qui dort à Fructifier", fmt_fcfa(rep_obj["budget_w"]), "À placer (Onglet 7.4)")

        st.markdown("### 🎯 2. Booster d'Atteinte d'Objectifs (Feuille de Route Chiffrée)")
        o1, o2, o3, o4 = st.columns(4)
        o1.metric("Point Mort (Seuil Rentabilité)", fmt_fcfa(rep_obj["seuil_rentabilite_ca"]), f"Marge brute : {rep_obj['taux_marge_brute_pct']} %")
        o2.metric("Bénéfice Actuel Estimé", fmt_fcfa(rep_obj["benefice_actuel"]), f"Cible : {fmt_fcfa(benef_cible_in)}")
        o3.metric("CA Supplémentaire Requis", f"+ {fmt_fcfa(rep_obj['ca_manquant'])}", f"Croissance : +{rep_obj['croissance_requise_pct']} %")
        o4.metric("Nouveaux Clients / Ventes à Faire", f"+ {rep_obj['ventes_supp_nb']} vente(s)", f"Panier moyen : {fmt_fcfa(panier_moy_in)}")

        if st.button("🤖 Vérifier & Générer le Conseil Stratégique IA Personnalisé (Gemini Auto-Évolutif)", type="primary", use_container_width=True, key="btn_ia_booster7"):
            with st.spinner("Analyse approfondie par l'IA financière AKSION FINEX..."):
                txt_conseil, mod_nom = generer_conseil_booster_ia(dos, treso_reelle_in, ca_mois_in, benef_cible_in, rep_obj)
                st.session_state["conseil_booster_txt"] = txt_conseil
                st.session_state["conseil_booster_mod"] = mod_nom

        if "conseil_booster_txt" in st.session_state:
            st.caption(f"🧠 Moteur d'analyse actif : **{st.session_state.get('conseil_booster_mod', 'AKSION FINEX')}**")
            st.markdown(st.session_state["conseil_booster_txt"])

    with sp7_3:
        st.subheader("💳 Scoring Crédit Alternatif (Banque + Mobile Money Wave / Orange Money)")
        st.caption("Valorisation des encaissements Mobile Money et bancaires réels pour monter un dossier de crédit solide auprès des banques (BOA, CBAO, Ecobank, SGBS) et institutions de microfinance (CMS, PAMECAS, ACEP).")

        sc1, sc2, sc3 = st.columns(3)
        with sc1:
            flux_momo = st.number_input(
                "Encaissements mensuels Wave / Orange Money :",
                min_value=0.0,
                value=float(donnees_reelles["enc_momo"]) if donnees_reelles["enc_momo"] > 0 else 6500000.0,
                step=250000.0,
                key="sc_mm7"
            )
            flux_bq = st.number_input(
                "Encaissements mensuels Comptes Bancaires :",
                min_value=0.0,
                value=float(donnees_reelles["enc_banques"]) if donnees_reelles["enc_banques"] > 0 else 4500000.0,
                step=250000.0,
                key="sc_bq7"
            )
        with sc2:
            marge_nette_sc = st.slider("Marge nette d'exploitation (%) :", 2, 50, int(donnees_reelles["marge_nette_pct"]), key="sc_mg7")
            anciennete_m = st.number_input("Ancienneté d'activité vérifiée (mois) :", min_value=1, max_value=240, value=24, step=3, key="sc_anc7")
        with sc3:
            incidents_p = st.number_input("Incidents de paiement / Chèques rejetés (12m) :", min_value=0, max_value=10, value=0, step=1, key="sc_inc7")
            dettes_exist = st.number_input("Échéances annuelles crédits en cours (F CFA) :", min_value=0.0, value=0.0, step=100000.0, key="sc_det7")

        res_sc = calculer_scoring_bancaire_momo(flux_momo, flux_bq, marge_nette_sc, anciennete_m, incidents_p, dettes_exist)
        st.session_state["scoring_p7"] = res_sc

        sm1, sm2, sm3, sm4 = st.columns(4)
        sm1.metric("Notation Crédit AKSION", f"{res_sc['score']} / 100", res_sc["notation"])
        sm2.metric("Capacité Remboursement / Mois", fmt_fcfa(res_sc["capacite_mensuelle"]))
        sm3.metric("Crédit Moyen Terme (24 mois)", fmt_m_fcfa(res_sc["enveloppe_24m"]), f"Taux estimé : {res_sc['taux_estime']} %")
        sm4.metric("Ligne Trésorerie Court Terme", fmt_m_fcfa(res_sc["ligne_ct"]), f"Part Mobile Money : {res_sc['ratio_momo']:.0f} %")

        st.divider()
        st.markdown("**📅 Simulateur d'Échéancier & Tableau d'Amortissement Bancaire (Pour présentation Comité de Crédit) :**")
        am1, am2, am3 = st.columns(3)
        with am1:
            mnt_emprunt = st.number_input("Montant du crédit sollicité (F CFA) :", min_value=500000.0, value=max(1000000.0, float(res_sc["enveloppe_24m"])), step=500000.0, key="emp_mnt7")
        with am2:
            taux_annuel_emp = st.number_input("Taux d'intérêt annuel HT (%) :", min_value=1.0, max_value=25.0, value=float(res_sc["taux_estime"]), step=0.5, key="emp_tx7")
        with am3:
            duree_mois_emp = st.selectbox("Durée de remboursement (mois) :", [12, 18, 24, 36, 48, 60], index=2, key="emp_dur7")

        t_m = (taux_annuel_emp / 100.0) / 12.0
        mensualite = round(mnt_emprunt * (t_m / (1 - (1 + t_m) ** (-duree_mois_emp))), 0) if t_m > 0 else round(mnt_emprunt / duree_mois_emp, 0)
        cout_interets_tot = (mensualite * duree_mois_emp) - mnt_emprunt

        ek1, ek2, ek3 = st.columns(3)
        ek1.metric("Mensualité Constante à Payer", fmt_fcfa(mensualite))
        ek2.metric("Coût Total des Intérêts", fmt_fcfa(max(0.0, cout_interets_tot)))
        ek3.metric("Couverture par Capacité Remb.", "✅ Compatible" if mensualite <= res_sc["capacite_mensuelle"] else "⚠️ Mensualité élevée")

        lignes_amort = []
        cap_rest = mnt_emprunt
        for m_i in range(1, min(duree_mois_emp + 1, 61)):
            int_m = round(cap_rest * t_m, 0)
            amort_m = min(cap_rest, mensualite - int_m)
            cap_rest = max(0.0, cap_rest - amort_m)
            lignes_amort.append({
                "Échéance": f"Mois {m_i}",
                "Mensualité (F CFA)": mensualite,
                "Intérêts (F CFA)": int_m,
                "Amortissement Capital (F CFA)": amort_m,
                "Capital Restant Dû (F CFA)": cap_rest
            })
        st.dataframe(pd.DataFrame(lignes_amort), use_container_width=True, height=220)

    with sp7_4:
        st.subheader("📈 Conseil d'Investissement UEMOA (Argent qui dort) & Dossier Banque PDF")
        st.caption("Faites fructifier la trésorerie excédentaire (Enveloppe W calculée en 7.2) sur des placements sécurisés adaptés au Sénégal et à l'espace UEMOA.")

        t1, t2 = st.columns(2)
        with t1:
            capital_investi = st.number_input(
                "💎 Trésorerie Excédentaire à Fructifier (Enveloppe W issue de 7.2) :",
                min_value=0.0,
                value=float(rep_obj["budget_w"]),
                step=250000.0,
                key="tr_inv7"
            )
            st.info("💡 **Règle d'or DAF :** Cet excédent est déjà net de la réserve charges fixes (Y), du budget stock (X) et du prélèvement dirigeant (Z).")

        with t2:
            pct_dat = st.slider("% Dépôts à Terme Bancaires (DAT — ~5,5 % net) :", 0, 100, 40, key="p_dat7")
            pct_umoa = st.slider("% Bons & Obligations du Trésor (UMOA-Titres — ~7,2 % net sans IRVM) :", 0, 100 - pct_dat, 45, key="p_umoa7")
            pct_brvm = max(0, 100 - pct_dat - pct_umoa)
            st.caption(f"Allocation : **{pct_dat} % DAT** | **{pct_umoa} % Titres Publics UMOA** | **{pct_brvm} % OPCVM / BRVM (~9,5 %)**")

        rend_moyen = (pct_dat * 5.5 + pct_umoa * 7.2 + pct_brvm * 9.5) / 100.0
        gain_3m = round(capital_investi * (rend_moyen / 100.0) * (3 / 12), 0)
        gain_12m = round(capital_investi * (rend_moyen / 100.0), 0)
        gain_36m = round(capital_investi * ((1 + rend_moyen / 100.0) ** 3 - 1), 0)

        al_cur = {
            "capital_investi": capital_investi,
            "rendement_moyen": rend_moyen,
            "gain_12m": gain_12m
        }

        pm1, pm2, pm3, pm4 = st.columns(4)
        pm1.metric("Rendement Annuel Pondéré", f"{rend_moyen:.2f} % / an")
        pm2.metric("Intérêts Nets à 3 Mois", f"+ {fmt_fcfa(gain_3m)}")
        pm3.metric("Intérêts Nets à 12 Mois", f"+ {fmt_fcfa(gain_12m)}")
        pm4.metric("Intérêts Composés à 36 Mois", f"+ {fmt_fcfa(gain_36m)}")

        df_alloc = pd.DataFrame([
            {"Instrument Financier UEMOA": "Dépôts à Terme (DAT) — Banques Sénégal / UEMOA", "Part (%)": pct_dat, "Montant Alloué (F CFA)": capital_investi * pct_dat / 100, "Taux Net Est.": "5,50 %", "Gain 12 Mois": capital_investi * (pct_dat / 100) * 0.055},
            {"Instrument Financier UEMOA": "Bons & Obligations du Trésor (UMOA-Titres — Exonéré IRVM)", "Part (%)": pct_umoa, "Montant Alloué (F CFA)": capital_investi * pct_umoa / 100, "Taux Net Est.": "7,20 %", "Gain 12 Mois": capital_investi * (pct_umoa / 100) * 0.072},
            {"Instrument Financier UEMOA": "OPCVM Obligataires & Valeurs Dividende BRVM", "Part (%)": pct_brvm, "Montant Alloué (F CFA)": capital_investi * pct_brvm / 100, "Taux Net Est.": "9,50 %", "Gain 12 Mois": capital_investi * (pct_brvm / 100) * 0.095},
        ])
        st.dataframe(df_alloc, use_container_width=True)

        st.divider()
        sc_cur = st.session_state.get("scoring_p7", res_sc)
        gov_cur = st.session_state.get("score_gouvernance_p7", 67)

        memo_bytes = generer_memorandum_bancaire_pdf(dos, sc_cur, al_cur, rep_obj, gov_cur)
        st.download_button(
            "🏛️ Télécharger le Mémorandum Stratégique, Gouvernance & Dossier Banque (PDF)",
            data=memo_bytes,
            file_name=f"Memorandum_DAF_Banque_{dos['raison_sociale'].replace(' ', '_')}.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True
        )
