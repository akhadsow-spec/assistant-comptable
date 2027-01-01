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
        self.cell(0, 5, "AUDIT  |  FINANCE  |  CONSEIL  |  DIRECTION ADMINISTRATIVE & FINANCIERE", ln=True)
        self.set_x(38)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(212, 172, 13)
        self.cell(0, 5, f"Cabinet AKSION FINEX - Dakar / Espace OHADA - Date : {datetime.now().strftime('%d/%m/%Y')}", ln=True)
        self.ln(8)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 110, 120)
        self.cell(0, 10, f"AKSION FINEX - Audit, Finance & Conseil SYSCOHADA - Page {self.page_no()}/{{nb}}", align="C")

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

    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(95, 6, "Bon pour accord - Le Client :", ln=False)
    pdf.cell(95, 6, "Le Cabinet AKSION FINEX :", ln=True)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(95, 12, "(Signature et cachet)", ln=False)
    pdf.cell(95, 12, "Direction Conseil & Audit", ln=True)

    return bytes(pdf.output())

def generer_contrat_mission_pdf(infos_client, tarification):
    pdf = OrdonnancePDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=18)

    pdf.set_fill_color(244, 246, 249)
    pdf.set_draw_color(15, 37, 55)
    pdf.rect(10, 38, 190, 22, "FD")
    pdf.set_xy(14, 41)
    pdf.set_font("Helvetica", "B", 11.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(182, 6, "CONTRAT-CADRE D'ASSISTANCE ADMINISTRATIVE, FINANCIERE & DE CONSEIL", ln=True)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(35, 35, 35)
    pdf.cell(182, 5.5, nettoyer_texte_pdf(f"Entre : Le Cabinet AKSION FINEX (Dakar, Senegal)  ET  Le Client : {infos_client['nom'].upper()} (Dirigeant : {infos_client['dirigeant']})"), ln=True)
    pdf.set_x(14)
    pdf.cell(182, 5.5, nettoyer_texte_pdf(f"Formule retenue : {tarification['pack']} | Honoraires mensuels HT : {tarification['forfait_mensuel']:,.0f} F CFA | Mise en route : {tarification['frais_demarrage']:,.0f} F CFA".replace(",", " ")), ln=True)

    pdf.ln(6)
    articles = [
        ("ARTICLE 1 - OBJET ET PERIMETRE DE LA MISSION",
         "Le Client confie au Cabinet AKSION FINEX, qui accepte, une mission d'assistance administrative, financiere, de tenue materielle des comptes selon le referentiel SYSCOHADA Revise, de gestion de tresorerie, de preparation des declarations fiscales/sociales et de conseil en pilotage d'entreprise. Les missions sont executees dans le strict respect des dispositions legales OHADA et nationales en vigueur."),
        ("ARTICLE 2 - OBLIGATIONS DU CLIENT & SINCERITE DES PIECES",
         "Le Client s'engage a transmettre au Cabinet l'integralite de ses pieces justificatives (factures, releves bancaires, releves Wave/Orange Money, contrats, etats de paie) au plus tard le 5 de chaque mois. Le Client demeure seul responsable de l'exactitude, de l'authenticite et de la sincerite des documents transmis. Le Cabinet est tenu a une obligation de moyens."),
        ("ARTICLE 3 - SECRET PROFESSIONNEL & PROPRIETE INTELLECTUELLE",
         "Les Parties s'engagent a observer le secret professionnel le plus absolu concernant l'ensemble des informations financieres, commerciales, fiscales et strategiques echangees pendant toute la duree du contrat et pendant cinq (5) ans apres son expiration. Les outils logiciels, matrices d'analyse et modeles deployes par AKSION FINEX demeurent sa propriete intellectuelle exclusive."),
        ("ARTICLE 4 - HONORAIRES & REGLEMENT AMIABLE GRADUE (SOUPLESSE & PROTECTION OHADA)",
         "Les frais de mise en route sont payables a la signature. Les honoraires mensuels sont payables d'avance le 1er jour de chaque mois. Conscient des realites economiques des entreprises, le Cabinet applique une procedure de recouvrement amiable graduee avant toute sanction :\n"
         "1) J+1 a J+5 de retard : Premier appel telephonique courtois de suivi (sans aucune penalite).\n"
         "2) J+6 a J+10 (espace de 5 jours) : Second appel telephonique de conciliation avec possibilite de convenir par ecrit d'un echeancier amiable adapte.\n"
         "3) J+11 a J+20 : Envoi d'une lettre de relance amiable accordant un delai de grace ultime de dix (10) jours.\n"
         "4) J+21 a J+30 : Suspension conservatoire des prestations et exercice du droit de retention legal sur les travaux en cours jusqu'a regularisation.\n"
         "5) Au-dela de J+30 sans accord : Application de plein droit d'interets moratoires calcules prorata temporis au taux directeur BCEAO majore de 5 points (plancher 12 % l'an : Montant TTC x Taux x Jours / 365), d'une indemnite forfaitaire de recouvrement de 15 % (minimum 50 000 F CFA) et recouvrement par voie d'Injonction de Payer conformement a l'Acte Uniforme OHADA (AUPSRVE)."),
        ("ARTICLE 5 - DUREE, RESILIATION & JURIDICTION COMPETENTE",
         "Le present contrat est conclu pour une duree d'un (1) an renouvelable par tacite reconduction, resiliation possible par chacune des Parties moyennant un preavis ecrit de trente (30) jours et le reglement integral des honoraires echus. Tout litige non resolu a l'amiable sera soumis aux Tribunaux competents de Dakar (Senegal).")
    ]

    for titre_art, corps_art in articles:
        pdf.set_x(10)
        pdf.set_font("Helvetica", "B", 9.8)
        pdf.set_text_color(15, 37, 55)
        pdf.multi_cell(190, 5.5, nettoyer_texte_pdf(titre_art))
        pdf.set_x(10)
        pdf.set_font("Helvetica", "", 8.8)
        pdf.set_text_color(30, 30, 30)
        pdf.multi_cell(190, 4.6, nettoyer_texte_pdf(corps_art))
        pdf.ln(2.2)

    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(95, 6, "Pour le Client (Lu et approuve - Bon pour accord) :", ln=False)
    pdf.cell(95, 6, "Pour le Cabinet AKSION FINEX :", ln=True)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(95, 14, "(Signature, nom et cachet commercial)", ln=False)
    pdf.cell(95, 14, "La Direction Generale", ln=True)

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

def generer_plaquette_cabinet_pdf():
    pdf = OrdonnancePDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=18)

    pdf.set_fill_color(244, 246, 249)
    pdf.set_draw_color(212, 172, 13)
    pdf.rect(10, 38, 190, 26, "FD")
    pdf.set_xy(14, 41)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(182, 6, "BROCHURE DE PRESENTATION & OFFRE DE SERVICES", ln=True)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(40, 40, 40)
    pdf.multi_cell(182, 5, nettoyer_texte_pdf(
        "AKSION FINEX accompagne les TPE, PME, GIE, commercants, grossistes et entrepreneurs au Senegal et dans l'espace OHADA pour securiser leur tresorerie, assurer leur conformite fiscale/sociale et piloter leur croissance."
    ))

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "1. QUI SOMMES-NOUS ? NOTRE MISSION AUPRES DES DIRIGEANTS", ln=True)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(30, 30, 30)
    pdf.multi_cell(190, 5.2, nettoyer_texte_pdf(
        "De nombreux entrepreneurs perdent de l'argent chaque mois faute de visibilite sur leurs stocks et marges reelles, subissent des redressements fiscaux (DGID / DGI) ou sociaux (IPRES / CSS / CNPS) ou voient leurs dossiers de credit refuses par les banques. "
        "AKSION FINEX vous offre une Direction Administrative et Financiere externalisee et une suite digitale SYSCOHADA pour 3 a 5 fois moins cher qu'un service interne."
    ))

    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "2. NOS 4 POLES D'EXPERTISE & D'ACCOMPAGNEMENT OPERATIONNEL", ln=True)

    poles_pres = [
        ("POLE A - Formalisation & Transition Informel -> Formel",
         "Creation juridique (SUARL, SARL, EI, GIE), immatriculation RCCM et NINEA, ouverture du bilan initial SYSCOHADA et separation claire entre les finances personnelles du dirigeant et la tresorerie de l'entreprise."),
        ("POLE B - Tenue Comptable SYSCOHADA & Gestion des Stocks (Gros / Demi-Gros)",
         "Collecte digitale de vos pieces (factures, releves bancaires, Wave, Orange Money), saisie chronologique normee, rapprochements bancaires, inventaire physique valorise au CMUP et etats financiers annuels."),
        ("POLE C - Gestion Sociale, Paie & Conformite Fiscale (e-Tax / DSN)",
         "Edition des bulletins de paie conformes, calcul des cotisations sociales (IPRES, CSS, CFCE / CNPS), preparation de vos teledeclarations mensuelles et annuelles (TVA, precomptes, BRS 5%, BNC)."),
        ("POLE D - Direction Administrative & Financiere (DAF) & Ingenierie Bancaire",
         "Gouvernance OHADA, pilotage de tresorerie, scoring credit alternatif (Banque + Mobile Money), montage de dossiers de financement bancaire et placement de la tresorerie excedentaire (UEMOA).")
    ]
    for titre_p, desc_p in poles_pres:
        pdf.set_x(10)
        pdf.set_font("Helvetica", "B", 9.8)
        pdf.set_text_color(15, 37, 55)
        pdf.multi_cell(190, 5.5, nettoyer_texte_pdf(titre_p))
        pdf.set_x(10)
        pdf.set_font("Helvetica", "", 9.2)
        pdf.set_text_color(35, 35, 35)
        pdf.multi_cell(190, 4.8, nettoyer_texte_pdf(desc_p))
        pdf.ln(2)

    pdf.add_page()
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "3. NOS FORMULES D'ACCOMPAGNEMENT MENSUEL (TARIFS INDICATIFS HT)", ln=True)
    pdf.ln(1)

    pdf.set_fill_color(15, 37, 55)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(38, 8, "Formule", border=1, fill=True)
    pdf.cell(48, 8, "Cible Ideale", border=1, fill=True)
    pdf.cell(68, 8, "Prestations Incluses", border=1, fill=True)
    pdf.cell(36, 8, "Tarif Mensuel HT", border=1, align="R", fill=True, ln=True)

    offres = [
        ("PACK ESSENTIEL", "TPE, GIE & Commercants\nen phase de demarrage", "Tenue mensuelle, suivi caisse &\nWave/OM, declarations de base", "Des 50 000 F CFA"),
        ("PACK CROISSANCE", "PME, Grossistes, Negoce\net Societes de services", "Compta SYSCOHADA, stocks CMUP,\nrapprochement, paie & e-Tax/DSN", "Des 100 000 F CFA"),
        ("PACK PILOTAGE DAF", "PME en forte croissance,\nBTP & Multi-comptes", "Direction Administrative & Fin.,\ndossiers credit & tresorerie", "Des 200 000 F CFA")
    ]
    pdf.set_text_color(25, 25, 25)
    for f_nom, f_cible, f_prest, f_prix in offres:
        y_deb = pdf.get_y()
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.rect(10, y_deb, 38, 12)
        pdf.set_xy(11, y_deb + 3.5)
        pdf.cell(36, 5, nettoyer_texte_pdf(f_nom))

        pdf.set_font("Helvetica", "", 8.2)
        pdf.rect(48, y_deb, 48, 12)
        pdf.set_xy(49, y_deb + 1.5)
        pdf.multi_cell(46, 4.3, nettoyer_texte_pdf(f_cible))

        pdf.rect(96, y_deb, 68, 12)
        pdf.set_xy(97, y_deb + 1.5)
        pdf.multi_cell(66, 4.3, nettoyer_texte_pdf(f_prest))

        pdf.set_font("Helvetica", "B", 8.5)
        pdf.rect(164, y_deb, 36, 12)
        pdf.set_xy(164, y_deb + 3.5)
        pdf.cell(35, 5, nettoyer_texte_pdf(f_prix), align="R")
        pdf.set_y(y_deb + 12)

    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "4. NOTRE METHODE EN 3 ETAPES & ENGAGEMENTS QUALITE", ln=True)
    etapes_m = [
        "- Etape 1 - Consultation & Ordonnance Financiere : Analyse de vos pieces reelles, identification des risques fiscaux/sociaux et remise d'un devis calibre sur votre volume reel.",
        "- Etape 2 - Mise en Route & Structuration : Formalisation (RCCM/NINEA) ou reprise de votre historique, ouverture de votre espace dedie et mise en place de la collecte digitale.",
        "- Etape 3 - Pilotage Mensuel & Serenite : Vous nous transmettez vos pieces (meme par photo ou PDF), nous produisons vos comptes, preparons vos declarations et vous livrons vos indicateurs cles.",
        "- Conformite & Deontologie : Nos missions d'assistance administrative, financiere, de tenue materielle et de conseil sont realisees dans le strict respect des dispositions legales OHADA et nationales en vigueur."
    ]
    pdf.set_font("Helvetica", "", 9.3)
    pdf.set_text_color(30, 30, 30)
    for et in etapes_m:
        pdf.set_x(10)
        pdf.multi_cell(190, 5, nettoyer_texte_pdf(et))
        pdf.ln(1.5)

    pdf.ln(5)
    pdf.set_fill_color(15, 37, 55)
    pdf.rect(10, pdf.get_y(), 190, 18, "F")
    pdf.set_xy(14, pdf.get_y() + 3)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(212, 172, 13)
    pdf.cell(182, 5.5, "CONTACTEZ AKSION FINEX - DEMANDEZ VOTRE DIAGNOSTIC FINANCIER", ln=True)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(182, 5.5, "Siege : Dakar, Senegal | Zone d'intervention : Senegal, Cote d'Ivoire & Espace OHADA", ln=True)

    return bytes(pdf.output())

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
        for mod in ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.0-flash"]:
            try:
                rep = client.models.generate_content(model=mod, contents=demande)
                if rep and rep.text and rep.text.strip():
                    return rep.text.strip(), True
            except Exception:
                continue
        return generer_diagnostic_secours(infos, tarif), False
    except Exception:
        return generer_diagnostic_secours(infos, tarif), False

def generer_courrier_relance_amiable_pdf(client_nom, montant_du, jours_retard, palier_txt):
    pdf = OrdonnancePDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, nettoyer_texte_pdf(f"OBJET : RAPPEL DE REGLEMENT AMIABLE ({palier_txt})"), ln=True)
    pdf.ln(3)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(30, 30, 30)
    corps = (
        f"A l'attention de la Direction Generale de {client_nom},\n\n"
        f"Nous vous remercions pour la confiance accordee au Cabinet AKSION FINEX dans le cadre de l'accompagnement administratif et financier de votre entreprise.\n\n"
        f"Sauf erreur ou omission de notre part, notre comptabilite fait apparaitre a ce jour un solde d'honoraires echus de {montant_du:,.0f} F CFA presentant un retard de {jours_retard} jour(s).\n\n"
        f"Conscients des contraintes de tresorerie que peuvent rencontrer les entreprises, et conformement a notre protocole d'accompagnement amiable (Article 4 de notre Contrat-Cadre), nous vous invitons a regulariser ce montant sous dix (10) jours ou a prendre attache avec notre direction afin de convenir d'un echeancier adapte.\n\n"
        f"A defaut de regularisation ou d'accord ecrit dans ce delai, nos prestations seront temporairement suspendues et les clauses contractuelles de recouvrement OHADA s'appliqueront de plein droit.\n\n"
        f"Veuillez agreer, Madame, Monsieur, l'expression de nos salutations distinguees.\n\n"
        f"La Direction Generale - AKSION FINEX"
    ).replace(",", " ")
    pdf.multi_cell(190, 5.5, nettoyer_texte_pdf(corps))
    return bytes(pdf.output())

def afficher(ctx):
    tab_consult, tab_portefeuille = st.tabs([
        "🩺 6.1 Consultation Prospect, Ordonnance & Contrat",
        "📊 6.2 Portefeuille Cabinet & Suivi Rappels Clients"
    ])

    with tab_consult:
        st.subheader("🩺 Consultation Client, Ordonnance IA & Contrat-Cadre (AKSION FINEX)")
        st.caption("Importez les pièces réelles du prospect (Balance, Relevés Banque/Wave/OM, Factures) pour pré-remplir automatiquement la fiche, puis générez l'Ordonnance Financière et le Contrat-Cadre.")

        st.markdown("**📎 1. Importer les documents réels du prospect (Auto-remplissage instantané) :**")
        up_c1, up_c2 = st.columns(2)
        with up_c1:
            f_bal_p6 = st.file_uploader("Entreprise formelle : Balance / Grand Livre (Excel, CSV, PDF)", type=["xlsx", "xls", "csv", "pdf"], accept_multiple_files=True, key="p6_up_bal")
        with up_c2:
            f_flx_p6 = st.file_uploader("Informel / Grossiste / PME : Relevés Banque, Wave, OM ou Factures", type=["pdf", "xlsx", "xls", "csv", "jpg", "jpeg", "png", "txt"], accept_multiple_files=True, key="p6_up_flx")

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
            btn_diag = st.form_submit_button("🩺 Valider & Générer l'Ordonnance Financière + Contrat", type="primary", use_container_width=True)

        if btn_diag:
            if not nom_ent.strip():
                st.warning("Veuillez renseigner le nom de l'entreprise ou du projet.")
            else:
                with st.spinner("Génération de l'Ordonnance Financière & du Contrat-Cadre AKSION FINEX..."):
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
            b_pdf, b_ctr, b_cli = st.columns(3)
            with b_pdf:
                pdf_bytes = generer_pdf_ordonnance(inf, trf, rap)
                st.download_button(
                    "📄 Télécharger l'Ordonnance & Devis (PDF)",
                    data=pdf_bytes,
                    file_name=f"Ordonnance_AKSION_{inf['nom'].replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True
                )
            with b_ctr:
                ctr_bytes = generer_contrat_mission_pdf(inf, trf)
                st.download_button(
                    "⚖️ Télécharger le Contrat-Cadre Blindé (PDF)",
                    data=ctr_bytes,
                    file_name=f"Contrat_Cadre_AKSION_{inf['nom'].replace(' ', '_')}.pdf",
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

    with tab_portefeuille:
        st.subheader("📊 Tableau de Bord Portefeuille Cabinet & Alertes Recouvrement Gradué")
        plaq_bytes = generer_plaquette_cabinet_pdf()
        st.download_button(
            "📘 Télécharger la Brochure Officielle de Présentation AKSION FINEX (PDF 2 Pages)",
            data=plaq_bytes,
            file_name="Brochure_Presentation_AKSION_FINEX.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True
        )
        st.divider()

        dossiers = st.session_state.get("dossiers_clients", {})
        lignes_pf = []
        for cle_d, d_info in dossiers.items():
            jc_d = d_info.get("data", {}).get("journal_central", pd.DataFrame())
            nb_ecritures = len(jc_d) if isinstance(jc_d, pd.DataFrame) else 0
            hon_m = float(d_info.get("honoraires_mensuels", 0.0))
            frais_d = float(d_info.get("frais_demarrage", 0.0))
            lignes_pf.append({
                "Dossier": cle_d,
                "Raison Sociale": d_info.get("raison_sociale", ""),
                "Secteur": d_info.get("secteur", ""),
                "Juridiction": d_info.get("pays", "").split("(")[0].strip(),
                "Contact / Adresse": d_info.get("adresse", ""),
                "Démarrage (F CFA)": frais_d,
                "Forfait Mensuel (F CFA)": hon_m,
                "CA Annuel Projeté (F CFA)": hon_m * 12,
                "Écritures Saisies": nb_ecritures
            })

        df_pf = pd.DataFrame(lignes_pf)
        nb_clients = len(df_pf)
        mrr_tot = float(df_pf["Forfait Mensuel (F CFA)"].sum()) if not df_pf.empty else 0.0
        arr_tot = mrr_tot * 12
        dem_tot = float(df_pf["Démarrage (F CFA)"].sum()) if not df_pf.empty else 0.0

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Portefeuille Clients Actifs", f"{nb_clients} dossier(s)")
        k2.metric("Revenu Mensuel Récurrent (MRR)", f"{mrr_tot:,.0f} F".replace(",", " "))
        k3.metric("CA Annuel Projeté (ARR)", f"{arr_tot:,.0f} F".replace(",", " "))
        k4.metric("Honoraires Démarrage Cumulés", f"{dem_tot:,.0f} F".replace(",", " "))

        st.dataframe(df_pf, use_container_width=True)

        st.divider()
        st.markdown("### 🔔 Automate de Suivi des Honoraires & Escalade Amiable Graduée (Protocole J+5 / J+10 / OHADA)")
        st.caption("Suivez l'avancement des relances courtoises pour chaque client en retard et générez le courrier amiable dès que 2 appels espacés de 5 jours ont été passés.")
        col_r1, col_r2, col_r3 = st.columns(3)
        with col_r1:
            cli_rel = st.selectbox("Sélectionner le client à suivre :", list(dossiers.keys()), key="sel_cli_rel6")
            hon_du_rel = st.number_input("Montant d'honoraires impayés (F CFA) :", min_value=0.0, value=float(dossiers[cli_rel].get("honoraires_mensuels", 100000.0)) or 100000.0, step=10000.0, key="mnt_rel6")
        with col_r2:
            j_ret_rel = st.number_input("Nombre de jours de retard :", min_value=0, max_value=180, value=6, step=1, key="jret_rel6")
            nb_appels_rel = st.selectbox("Appels téléphoniques courtois déjà passés :", [0, 1, 2], index=1, key="app_rel6")
        with col_r3:
            if j_ret_rel == 0:
                st.success("✅ **À jour :** Aucune relance nécessaire.")
                palier_actuel = "A jour"
            elif j_ret_rel <= 5 and nb_appels_rel == 0:
                st.info("📞 **Action Recommandée (Palier 1 — J+1 à J+5) :** Passer le **1er appel téléphonique courtois** (aucune pénalité).")
                palier_actuel = "Palier 1 - 1er Appel Courtois"
            elif j_ret_rel <= 10 and nb_appels_rel == 1:
                st.warning("📞 **Action Recommandée (Palier 2 — Espacé de 5 jours) :** Passer le **2e appel téléphonique** et proposer un échéancier amiable.")
                palier_actuel = "Palier 2 - 2e Appel & Echeancier"
            elif nb_appels_rel >= 2 or (11 <= j_ret_rel <= 20):
                st.warning("✉️ **Action Recommandée (Palier 3) :** Générer et envoyer la **Lettre de Relance Amiable** (délai de grâce 10 jours).")
                palier_actuel = "Palier 3 - Relance Ecrite Amiable"
            elif j_ret_rel <= 30:
                st.error("⏸️ **Action Recommandée (Palier 4) :** Suspension conservatoire des livrables jusqu'à régularisation.")
                palier_actuel = "Palier 4 - Suspension Conservatoire"
            else:
                interets_mor = round(hon_du_rel * 0.12 * (j_ret_rel / 365.0), 0)
                indem_forf = max(50000.0, round(hon_du_rel * 0.15, 0))
                st.error(f"⚖️ **Palier 5 (OHADA > 30j) :** Intérêts moratoires (12%/an prorata) = **{interets_mor:,.0f} F** + Indemnité 15% = **{indem_forf:,.0f} F**.".replace(",", " "))
                palier_actuel = "Palier 5 - Mise en Demeure OHADA"

        if j_ret_rel > 0:
            pdf_rel = generer_courrier_relance_amiable_pdf(dossiers[cli_rel].get("raison_sociale", cli_rel), hon_du_rel, j_ret_rel, palier_actuel)
            st.download_button(
                "✉️ Télécharger le Courrier de Relance Amiable (PDF)",
                data=pdf_rel,
                file_name=f"Relance_Amiable_{dossiers[cli_rel].get('raison_sociale', 'Client').replace(' ', '_')}.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True
            )
