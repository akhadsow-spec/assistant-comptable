import streamlit as st
import pandas as pd
import io
import os
import re
from datetime import datetime
from fpdf import FPDF
import openpyxl
from openpyxl.styles import Font, PatternFill
from PIL import Image

try:
    import pytesseract
except Exception:
    pytesseract = None

PLAN_COMPTES_GUIDE = {
    "Achat (AC)": [
        "601000 - Achats de marchandises (Négoce / Gros & Demi-Gros)",
        "602000 - Achats de matières premières & matériaux (BTP, Ciment, Fer, Production)",
        "604000 - Achats stockés de matières & fournitures consommables",
        "605000 - Autres achats (Carburant, Eau, Électricité, Fournitures bureau)",
        "611000 - Transports sur achats & fret",
        "613000 - Transports pour le compte de tiers",
        "621000 - Sous-traitance générale (Chantiers / Travaux sous-traités)",
        "622000 - Locations et charges locatives (Loyer bureau, magasin, engins)",
        "624000 - Entretien, réparations et maintenance",
        "625000 - Primes d'assurance (Véhicules, locaux, responsabilité)",
        "626000 - Études, recherches et documentation",
        "627000 - Publicité, publications et relations publiques",
        "628000 - Frais de télécommunications (Internet, Téléphone)",
        "631000 - Frais bancaires et commissions",
        "632400 - Honoraires (Avocats, Notaires, Conseils, Audit)",
        "241000 - Matériel et outillage industriel et commercial",
        "244000 - Matériel et mobilier de bureau / Informatique",
        "245000 - Matériel de transport (Véhicules, Camions)"
    ],
    "Vente (VE)": [
        "701000 - Ventes de marchandises (Gros, Demi-Gros & Détail)",
        "702000 - Ventes de produits finis",
        "705000 - Travaux facturés (BTP, Génie civil, Installations)",
        "706000 - Services vendus (Prestations, Commissions courtage, Conseil)",
        "707000 - Produits accessoires (Ports facturés, Locations diverses)"
    ],
    "Banque (BQ)": [
        "52101 - BOA (Bank of Africa)",
        "52102 - CBAO / Attijariwafa",
        "52103 - Ecobank / SGBS",
        "52199 - Mobile Money (Wave / Orange Money)"
    ],
    "Caisse (CA)": [
        "57100 - Caisse Principale Espèces"
    ],
    "Opérations Diverses (OD)": [
        "603100 - Variations des stocks de marchandises (Inventaire)",
        "311000 - Stocks de marchandises (Bilan)",
        "661000 - Rémunérations directes versées au personnel",
        "664000 - Charges sociales patronales (IPRES / CSS / CNPS)",
        "641000 - Impôts et taxes directs (Patente, CEL, CFCE)",
        "681300 - Dotations aux amortissements des immobilisations",
        "101000 - Capital social / Apport exploitant",
        "471000 - Compte d'attente à régulariser"
    ]
}

def proposer_compte_auto(libelle, journal_defaut="AC"):
    txt = str(libelle or "").lower()
    if any(w in txt for w in ["vente", "facture client", "prestation", "travaux", "commission", "honoraire recu"]):
        if "travaux" in txt or "chantier" in txt:
            return "VE", "705000", "Ventes de travaux facturés"
        if "marchandise" in txt or "negoce" in txt or "gros" in txt:
            return "VE", "701000", "Ventes de marchandises"
        return "VE", "706000", "Prestations de services vendus"
    if any(w in txt for w in ["loyer", "bail", "location"]):
        return "AC", "622000", "Locations et charges locatives"
    if any(w in txt for w in ["senelec", "sde", "sen'eau", "carburant", "essence", "gasoil", "fourniture", "eau", "electricite"]):
        return "AC", "605000", "Autres achats (Eau, Élec, Carburant)"
    if any(w in txt for w in ["orange", "free", "expresso", "internet", "telecom", "telephone", "fibre"]):
        return "AC", "628000", "Frais de télécommunications"
    if any(w in txt for w in ["assurance", "axa", "nsia", "allianz", "sunu", "amsa", "prime"]):
        return "AC", "625000", "Primes d'assurance"
    if any(w in txt for w in ["transport", "fret", "transit", "douane", "livraison"]):
        return "AC", "611000", "Transports sur achats & fret"
    if any(w in txt for w in ["entretien", "reparation", "maintenance", "garage"]):
        return "AC", "624000", "Entretien, réparations et maintenance"
    if any(w in txt for w in ["honoraire", "notaire", "avocat", "conseil", "audit"]):
        return "AC", "632400", "Honoraires professionnels"
    if any(w in txt for w in ["frais bancaire", "agio", "commission bancaire", "tenue de compte", "tob"]):
        return "BQ", "631000", "Frais bancaires et commissions"
    if any(w in txt for w in ["ciment", "fer", "beton", "materiaux", "chantier"]):
        return "AC", "602000", "Achats de matières premières & matériaux"
    if any(w in txt for w in ["ordinateur", "pc ", "imprimante", "mobilier", "bureau"]):
        return "AC", "244000", "Matériel et mobilier de bureau"
    if any(w in txt for w in ["vehicule", "voiture", "camion", "moto"]):
        return "AC", "245000", "Matériel de transport"
    if journal_defaut == "VE":
        return "VE", "706000", "Prestations de services vendus"
    return "AC", "601000", "Achats de marchandises"

def extraire_infos_facture_texte(texte_brut):
    infos = {"date": datetime.today().strftime("%d/%m/%Y"), "piece": "FAC-AUTO", "tiers": "Fournisseur / Client", "ninea": "", "ht": 0.0, "tva": 0.0, "ttc": 0.0}
    if not texte_brut:
        return infos
    m_dt = re.search(r'(\d{2}[/-]\d{2}[/-]\d{4})', texte_brut)
    if m_dt:
        infos["date"] = m_dt.group(1).replace("-", "/")
    m_num = re.search(r'(?:Facture|Invoice|N°|No|Ref)\s*[:.#-]*\s*([A-Z0-9/-]{3,20})', texte_brut, re.IGNORECASE)
    if m_num:
        infos["piece"] = m_num.group(1).strip()
    m_nin = re.search(r'(?:NINEA|NCC|IFU)\s*[:.-]*\s*([A-Z0-9\s-]{6,20})', texte_brut, re.IGNORECASE)
    if m_nin:
        infos["ninea"] = m_nin.group(1).strip().split("\n")[0][:20]

    for l in [x.strip() for x in texte_brut.split("\n") if len(x.strip()) > 3][:12]:
        if re.search(r'\b(SARL|SUARL|SA|SAS|ETS|GIE|SOCIETE|CABINET|SENELEC|ORANGE|SONATEL)\b', l, re.IGNORECASE):
            infos["tiers"] = l[:45]
            break

    def _mnt(pat):
        m = re.search(pat, texte_brut, re.IGNORECASE)
        if m:
            s = re.sub(r'[^\d.,]', '', m.group(1)).replace(",", ".")
            if s.count(".") > 1:
                parts = s.split(".")
                s = "".join(parts[:-1]) + "." + parts[-1]
            try:
                return float(s)
            except Exception:
                return 0.0
        return 0.0

    infos["ht"] = _mnt(r'(?:Total\s*HT|Montant\s*HT|Net\s*HT)\s*[:.-]*\s*([\d\s.,]+)')
    infos["tva"] = _mnt(r'(?:TVA|T\.V\.A\.?)\s*(?:\d+\s*%)?\s*[:.-]*\s*([\d\s.,]+)')
    infos["ttc"] = _mnt(r'(?:Total\s*TTC|Net\s*a\s*payer|Montant\s*TTC)\s*[:.-]*\s*([\d\s.,]+)')

    if infos["ttc"] == 0 and infos["ht"] > 0:
        infos["ttc"] = infos["ht"] + infos["tva"]
    if infos["ht"] == 0 and infos["ttc"] > 0:
        infos["ht"] = round(infos["ttc"] / 1.18, 0) if infos["tva"] > 0 else infos["ttc"]
    return infos

def generer_attestation_precompte_pdf(dos, fournisseur, ninea_fourn, num_facture, date_facture, mnt_ht, mnt_tva, nettoyer_txt):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(15, 37, 55)
    pdf.rect(0, 0, 210, 30, "F")
    if os.path.exists("logo_aksion_bleu.jpg"):
        pdf.image("logo_aksion_bleu.jpg", 10, 4, 22)
    pdf.set_xy(36, 7)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(212, 172, 13)
    pdf.cell(0, 7, "ATTESTATION DE PRECOMPTE DE TVA (CGI SENEGAL)", ln=True)
    pdf.set_x(36)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 5, "Retenue a la source sur prestataire / fournisseur releve du regime CGU ou non-assujetti", ln=True)
    pdf.ln(10)

    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "1. IDENTIFICATION DE L'ENTREPRISE COLLECTRICE (CLIENT)", ln=True)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(25, 25, 25)
    pdf.cell(0, 6, nettoyer_txt(f"Raison Sociale : {dos['raison_sociale']}"), ln=True)
    pdf.cell(0, 6, nettoyer_txt(f"NINEA : {dos.get('identifiant_fiscal') or 'Non renseigne'} | RCCM : {dos.get('rccm') or 'Non renseigne'}"), ln=True)
    pdf.cell(0, 6, nettoyer_txt(f"Adresse : {dos.get('adresse') or 'Dakar, Senegal'}"), ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "2. IDENTIFICATION DU FOURNISSEUR / PRESTATAIRE PRECOMPTE", ln=True)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(25, 25, 25)
    pdf.cell(0, 6, nettoyer_txt(f"Nom / Raison Sociale : {fournisseur}"), ln=True)
    pdf.cell(0, 6, nettoyer_txt(f"NINEA Fournisseur (terminaison 1 = Precompte obligatoire) : {ninea_fourn}"), ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "3. DETAIL DE LA FACTURE & DE LA TVA RETENUE A LA SOURCE", ln=True)
    pdf.set_fill_color(244, 246, 249)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(45, 8, "Facture N°", border=1, fill=True)
    pdf.cell(35, 8, "Date", border=1, fill=True)
    pdf.cell(55, 8, "Montant HT", border=1, align="R", fill=True)
    pdf.cell(55, 8, "TVA Precomptee (18%)", border=1, align="R", fill=True, ln=True)

    pdf.set_font("Helvetica", "", 9.5)
    pdf.cell(45, 8, nettoyer_txt(num_facture), border=1)
    pdf.cell(35, 8, nettoyer_txt(date_facture), border=1)
    pdf.cell(55, 8, f"{mnt_ht:,.0f} F CFA".replace(",", " "), border=1, align="R")
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(55, 8, f"{mnt_tva:,.0f} F CFA".replace(",", " "), border=1, align="R", ln=True)

    pdf.ln(8)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.multi_cell(190, 5.5, nettoyer_txt(
        f"La societe {dos['raison_sociale']} certifie avoir retenu la somme de {mnt_tva:,.0f} F CFA au titre du precompte de TVA sur la facture susmentionnee et s'engage a la reverser au Tresor Public (DGID) via e-Tax.".replace(",", " ")
    ))
    pdf.ln(10)
    pdf.cell(0, 6, f"Fait a Dakar, le {datetime.today().strftime('%d/%m/%Y')} - Cachet et Signature :", ln=True)
    return bytes(pdf.output())

def generer_facture_client_pdf(dos, client_nom, client_ninea, client_adr, num_fac, date_fac, lignes_df, tva_taux, nettoyer_txt):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(15, 37, 55)
    pdf.rect(0, 0, 210, 32, "F")
    if os.path.exists("logo_aksion_bleu.jpg"):
        pdf.image("logo_aksion_bleu.jpg", 10, 4, 24)
    pdf.set_xy(38, 7)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(212, 172, 13)
    pdf.cell(0, 7, nettoyer_txt(dos["raison_sociale"].upper()), ln=True)
    pdf.set_x(38)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 5, nettoyer_txt(f"NINEA : {dos.get('identifiant_fiscal') or 'En cours'} | RCCM : {dos.get('rccm') or 'En cours'}"), ln=True)
    pdf.set_x(38)
    pdf.cell(0, 5, nettoyer_txt(f"Adresse : {dos.get('adresse') or 'Dakar, Senegal'}"), ln=True)
    pdf.ln(10)

    pdf.set_fill_color(244, 246, 249)
    pdf.rect(10, 38, 190, 24, "FD")
    pdf.set_xy(14, 40)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(95, 6, nettoyer_txt(f"FACTURE N° : {num_fac}"))
    pdf.cell(90, 6, nettoyer_txt(f"CLIENT : {client_nom}"), ln=True)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(30, 30, 30)
    pdf.set_x(14)
    pdf.cell(95, 5.5, nettoyer_txt(f"Date d'emission : {date_fac}"))
    pdf.cell(90, 5.5, nettoyer_txt(f"NINEA Client : {client_ninea or 'Non precise'}"), ln=True)
    pdf.set_x(14)
    pdf.cell(95, 5.5, "Devise : Franc CFA (XOF)")
    pdf.cell(90, 5.5, nettoyer_txt(f"Adresse : {client_adr or 'Non precisee'}"), ln=True)
    pdf.ln(8)

    pdf.set_fill_color(15, 37, 55)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(95, 8, "Designation", border=1, fill=True)
    pdf.cell(25, 8, "Qte", border=1, align="C", fill=True)
    pdf.cell(35, 8, "Prix Unit. HT", border=1, align="R", fill=True)
    pdf.cell(35, 8, "Montant HT", border=1, align="R", fill=True, ln=True)

    pdf.set_text_color(20, 20, 20)
    pdf.set_font("Helvetica", "", 9)
    tot_ht = 0.0
    for _, r in lignes_df.iterrows():
        des = nettoyer_txt(r.get("Designation", ""))[:52]
        qte = float(r.get("Quantite", 0) or 0)
        pu = float(r.get("Prix_Unitaire_HT", 0) or 0)
        m_ht = qte * pu
        tot_ht += m_ht
        pdf.cell(95, 7.5, des, border=1)
        pdf.cell(25, 7.5, f"{qte:g}", border=1, align="C")
        pdf.cell(35, 7.5, f"{pu:,.0f}".replace(",", " "), border=1, align="R")
        pdf.cell(35, 7.5, f"{m_ht:,.0f}".replace(",", " "), border=1, align="R", ln=True)

    mnt_tva = round(tot_ht * (tva_taux / 100.0), 0)
    tot_ttc = tot_ht + mnt_tva
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(155, 7, "Total Hors Taxes (HT) :", align="R")
    pdf.cell(35, 7, f"{tot_ht:,.0f} F CFA".replace(",", " "), border=1, align="R", ln=True)
    pdf.cell(155, 7, f"TVA ({tva_taux:g} %) :", align="R")
    pdf.cell(35, 7, f"{mnt_tva:,.0f} F CFA".replace(",", " "), border=1, align="R", ln=True)
    pdf.set_fill_color(250, 243, 214)
    pdf.cell(155, 8, "NET A PAYER TTC :", align="R")
    pdf.cell(35, 8, f"{tot_ttc:,.0f} F CFA".replace(",", " "), border=1, align="R", fill=True, ln=True)

    return bytes(pdf.output()), tot_ht, mnt_tva, tot_ttc

def afficher(ctx):
    dos = ctx["dos"]
    enregistrer_operation_comptable = ctx["enregistrer_operation_comptable"]
    creer_titre_ouvert = ctx["creer_titre_ouvert"]
    nettoyer_montant = ctx["nettoyer_montant"]
    convertir_date_propre = ctx["convertir_date_propre"]
    nettoyer_txt = ctx["nettoyer_texte_pdf"]

    sp2_1, sp2_2, sp2_3, sp2_4, sp2_5 = st.tabs([
        "📥 2.1 Import & Comptabilisation Auto",
        "🧾 2.2 Facturation Client Officielle",
        "🏗️ 2.3 Immobilisations & Amortissements",
        "🔍 2.4 Rapprochement Comptes Tiers",
        "📦 2.5 Stocks, CMUP & Inventaire Gros"
    ])

    with sp2_1:
        st.subheader(f"📥 Importation Multi-Pièces & Comptabilisation Automatique — {dos['raison_sociale']}")
        st.caption("Chargez vos factures d'achats, ventes, relevés ou reçus (PDF, Excel, CSV, JPG/PNG) : le moteur SYSCOHADA détecte les montants, la TVA, les retenues (Précompte TVA / BRS 5%) et passe les écritures.")

        fichiers_p2 = st.file_uploader(
            "Glissez une ou plusieurs pièces comptables :",
            type=["pdf", "xlsx", "xls", "csv", "jpg", "jpeg", "png", "txt"],
            accept_multiple_files=True,
            key="up_pieces_p2"
        )

        if fichiers_p2:
            if len(fichiers_p2) == 1:
                f_un = fichiers_p2[0]
                txt_ext = ""
                if f_un.name.lower().endswith(".pdf"):
                    import pdfplumber
                    with pdfplumber.open(f_un) as p_doc:
                        txt_ext = "\n".join([pg.extract_text() or "" for pg in p_doc.pages])
                elif f_un.name.lower().endswith((".png", ".jpg", ".jpeg")) and pytesseract is not None:
                    txt_ext = pytesseract.image_to_string(Image.open(f_un), lang="fra+eng")
                elif f_un.name.lower().endswith(".txt"):
                    txt_ext = f_un.getvalue().decode("utf-8", errors="ignore")

                inf_f = extraire_infos_facture_texte(txt_ext)
                with st.form("form_piece_unique_p2"):
                    c1, c2, c3 = st.columns(3)
                    with c1:
                        type_op = st.selectbox("Nature de l'opération :", ["Achat / Charge (AC)", "Vente / Prestation (VE)"])
                        dt_op = st.text_input("Date pièce (JJ/MM/AAAA) :", value=inf_f["date"])
                        num_p = st.text_input("Numéro de pièce :", value=inf_f["piece"])
                    with c2:
                        tiers_op = st.text_input("Fournisseur / Client :", value=inf_f["tiers"])
                        ninea_op = st.text_input("NINEA / NCC du tiers (finissant par 1 = Précompte TVA) :", value=inf_f["ninea"])
                        lib_op = st.text_input("Libellé comptable :", value=f"{inf_f['tiers']} - Facture {inf_f['piece']}")
                    with c3:
                        j_def = "VE" if "Vente" in type_op else "AC"
                        _, cpt_sugg, _ = proposer_compte_auto(lib_op, j_def)
                        liste_cpts = PLAN_COMPTES_GUIDE["Vente (VE)"] if j_def == "VE" else PLAN_COMPTES_GUIDE["Achat (AC)"]
                        idx_c = next((i for i, x in enumerate(liste_cpts) if x.startswith(cpt_sugg)), 0)
                        cpt_choisi = st.selectbox("Compte de charge / produit :", liste_cpts, index=idx_c)
                        mnt_ht_in = st.number_input("Montant HT (F CFA) :", min_value=0.0, value=float(inf_f["ht"]), step=1000.0)
                        tva_in = st.number_input("Montant TVA (F CFA) :", min_value=0.0, value=float(inf_f["tva"]), step=500.0)

                    retenue_spec = st.selectbox("Régime fiscal spécifique :", [
                        "Standard (TVA déductible / collectée normale)",
                        "Précompte TVA 100% (Fournisseur CGU / NINEA finissant par 1)",
                        "Retenue BRS 5% (Prestataire individuel sans NINEA)",
                        "Exonéré / Non assujetti TVA"
                    ])
                    delai_reg = st.number_input("Délai d'échéance (jours, 0 = comptant) :", min_value=0, max_value=180, value=30, step=15)
                    btn_val_p2 = st.form_submit_button("✅ Comptabiliser la Pièce dans le Journal Central", type="primary", use_container_width=True)

                if btn_val_p2 and mnt_ht_in > 0:
                    code_cpt = cpt_choisi.split("-")[0].strip()
                    ttc_tot = mnt_ht_in + tva_in
                    if "Vente" in type_op:
                        ecritures = [
                            {"Date": dt_op, "Journal": "VE", "Piece": num_p, "Compte": "411000", "Libelle": f"Client {tiers_op} - {num_p}", "Debit": ttc_tot, "Credit": 0.0},
                            {"Date": dt_op, "Journal": "VE", "Piece": num_p, "Compte": code_cpt, "Libelle": lib_op, "Debit": 0.0, "Credit": mnt_ht_in}
                        ]
                        if tva_in > 0:
                            ecritures.append({"Date": dt_op, "Journal": "VE", "Piece": num_p, "Compte": "443100", "Libelle": f"TVA collectée / {num_p}", "Debit": 0.0, "Credit": tva_in})
                        enregistrer_operation_comptable(ecritures, "Crédit Client (411)")
                        creer_titre_ouvert("Client (411)", num_p, tiers_op, dt_op, delai_reg, ttc_tot)
                        st.success(f"✅ Facture de vente {num_p} comptabilisée ({ttc_tot:,.0f} F CFA TTC) !".replace(",", " "))
                    else:
                        est_precompte = ("Précompte" in retenue_spec) or (ninea_op.strip().endswith("1") and tva_in > 0)
                        est_brs = ("BRS" in retenue_spec)
                        ecritures = [{"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": code_cpt, "Libelle": lib_op, "Debit": mnt_ht_in, "Credit": 0.0}]
                        net_fournisseur = ttc_tot
                        if est_precompte and tva_in > 0:
                            ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "445200", "Libelle": f"TVA récupérable précomptée / {num_p}", "Debit": tva_in, "Credit": 0.0})
                            ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "444100", "Libelle": f"TVA précomptée à reverser DGID / {num_p}", "Debit": 0.0, "Credit": tva_in})
                            net_fournisseur = mnt_ht_in
                            st.session_state["derniere_attestation_precompte"] = {
                                "fournisseur": tiers_op, "ninea": ninea_op or "Terminaison 1", "piece": num_p, "date": dt_op, "ht": mnt_ht_in, "tva": tva_in
                            }
                        elif tva_in > 0 and "Exonéré" not in retenue_spec:
                            ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "445200", "Libelle": f"TVA déductible / {num_p}", "Debit": tva_in, "Credit": 0.0})
                        if est_brs:
                            mnt_brs = round(mnt_ht_in * 0.05, 0)
                            ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "447800", "Libelle": f"Retenue BRS 5% à reverser DGID / {num_p}", "Debit": 0.0, "Credit": mnt_brs})
                            net_fournisseur -= mnt_brs
                        ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "401000", "Libelle": f"Fournisseur {tiers_op} - {num_p}", "Debit": 0.0, "Credit": net_fournisseur})
                        enregistrer_operation_comptable(ecritures, "Crédit Fournisseur (401)")
                        creer_titre_ouvert("Fournisseur (401)", num_p, tiers_op, dt_op, delai_reg, net_fournisseur)
                        st.success(f"✅ Pièce d'achat {num_p} comptabilisée (Net fournisseur : {net_fournisseur:,.0f} F CFA) !".replace(",", " "))

                if "derniere_attestation_precompte" in st.session_state:
                    att = st.session_state["derniere_attestation_precompte"]
                    pdf_att = generer_attestation_precompte_pdf(dos, att["fournisseur"], att["ninea"], att["piece"], att["date"], att["ht"], att["tva"], nettoyer_txt)
                    st.download_button(
                        "📜 Télécharger l'Attestation de Précompte TVA (PDF Officiel DGID)",
                        data=pdf_att,
                        file_name=f"Attestation_Precompte_TVA_{att['piece']}.pdf",
                        mime="application/pdf",
                        type="primary"
                    )
            else:
                df_lot = ctx["lire_plusieurs_fichiers"](fichiers_p2)
                if not df_lot.empty:
                    st.dataframe(df_lot.head(20), use_container_width=True)
                    if st.button("⚡ Comptabiliser tout le lot en Achats (601 / 401)", type="primary"):
                        c_mnt = next((c for c in df_lot.columns if any(k in str(c).lower() for k in ["ttc", "montant", "debit", "credit", "somme"])), df_lot.columns[-1])
                        nb_ok = 0
                        for idx, r in df_lot.iterrows():
                            v = abs(nettoyer_montant(r[c_mnt]))
                            if v > 0:
                                lib_l = str(r.get("Libelle", f"Pièce importée #{idx+1}"))[:55]
                                j_c, cpt_c, _ = proposer_compte_auto(lib_l, "AC")
                                dt_l = convertir_date_propre(r.get("Date", datetime.today().strftime("%d/%m/%Y")))
                                p_l = str(r.get("Piece", f"LOT-{idx+1}"))
                                enregistrer_operation_comptable([
                                    {"Date": dt_l, "Journal": j_c, "Piece": p_l, "Compte": cpt_c, "Libelle": lib_l, "Debit": v, "Credit": 0.0},
                                    {"Date": dt_l, "Journal": j_c, "Piece": p_l, "Compte": "401000" if j_c == "AC" else "411000", "Libelle": f"Tiers / {lib_l}", "Debit": 0.0, "Credit": v}
                                ], "Import Lot Pièces")
                                nb_ok += 1
                        st.success(f"✅ {nb_ok} opérations comptabilisées automatiquement !")

    with sp2_2:
        st.subheader(f"🧾 Édition de Facture Client Officielle & Comptabilisation — {dos['raison_sociale']}")
        fc1, fc2 = st.columns(2)
        with fc1:
            cli_nom = st.text_input("Nom / Raison sociale du client :", placeholder="Ex: Société Générale de Distribution", key="fac_cli_nom")
            cli_ninea = st.text_input("NINEA / NCC du client :", placeholder="Ex: 004589214 2G3", key="fac_cli_nin")
            cli_adr = st.text_input("Adresse du client :", value="Dakar, Sénégal", key="fac_cli_adr")
        with fc2:
            num_fac_v = st.text_input("Numéro de facture :", value=f"FV-2027-{datetime.today().strftime('%m%d')}", key="fac_num_v")
            dt_fac_v = st.text_input("Date d'émission :", value=datetime.today().strftime("%d/%m/%Y"), key="fac_dt_v")
            tva_fac_v = st.selectbox("Taux TVA :", [18.0, 0.0], index=0, key="fac_tva_v")

        df_lignes_fac = st.data_editor(
            pd.DataFrame([
                {"Designation": "Vente de marchandises / Prestations", "Quantite": 1, "Prix_Unitaire_HT": 500000.0},
            ]),
            num_rows="dynamic",
            use_container_width=True,
            key="ed_lignes_fac"
        )
        if cli_nom.strip():
            pdf_fac_bytes, ht_f, tva_f, ttc_f = generer_facture_client_pdf(dos, cli_nom, cli_ninea, cli_adr, num_fac_v, dt_fac_v, df_lignes_fac, tva_fac_v, nettoyer_txt)
            bf1, bf2 = st.columns(2)
            with bf1:
                st.download_button(
                    "📄 Télécharger la Facture Client (PDF Officiel)",
                    data=pdf_fac_bytes,
                    file_name=f"Facture_{num_fac_v}_{cli_nom.replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True
                )
            with bf2:
                if st.button("✅ Comptabiliser cette Facture (701/706 + 411)", type="primary", use_container_width=True, key="btn_compta_fac_v"):
                    cpt_v = "701000" if "Commerce" in dos["secteur"] else "706000"
                    ecr_v = [
                        {"Date": dt_fac_v, "Journal": "VE", "Piece": num_fac_v, "Compte": "411000", "Libelle": f"Client {cli_nom} - {num_fac_v}", "Debit": ttc_f, "Credit": 0.0},
                        {"Date": dt_fac_v, "Journal": "VE", "Piece": num_fac_v, "Compte": cpt_v, "Libelle": f"Vente / Facture {num_fac_v}", "Debit": 0.0, "Credit": ht_f}
                    ]
                    if tva_f > 0:
                        ecr_v.append({"Date": dt_fac_v, "Journal": "VE", "Piece": num_fac_v, "Compte": "443100", "Libelle": f"TVA collectée / {num_fac_v}", "Debit": 0.0, "Credit": tva_f})
                    enregistrer_operation_comptable(ecr_v, "Facturation Client")
                    creer_titre_ouvert("Client (411)", num_fac_v, cli_nom, dt_fac_v, 30, ttc_f)
                    st.success(f"✅ Facture {num_fac_v} comptabilisée ({ttc_f:,.0f} F CFA TTC) !".replace(",", " "))

    with sp2_3:
        st.subheader(f"🏗️ Immobilisations & Dotations aux Amortissements — {dos['raison_sociale']}")
        if "immobilisations_liste" not in st.session_state:
            st.session_state["immobilisations_liste"] = [
                {"Bien": "Matériel Informatique & Serveur", "Compte_Immo": "244000", "Compte_Amort": "284400", "Valeur_Origine": 1800000.0, "Duree_Ans": 3},
                {"Bien": "Véhicule Utilitaire Livraison", "Compte_Immo": "245000", "Compte_Amort": "284500", "Valeur_Origine": 12000000.0, "Duree_Ans": 5},
            ]
        df_immo = st.data_editor(pd.DataFrame(st.session_state["immobilisations_liste"]), num_rows="dynamic", use_container_width=True, key="ed_immo_p2")
        st.session_state["immobilisations_liste"] = df_immo.to_dict(orient="records")
        tot_dot = 0.0
        for _, r in df_immo.iterrows():
            vo = float(r.get("Valeur_Origine") or 0)
            du = float(r.get("Duree_Ans") or 1)
            if vo > 0 and du > 0:
                tot_dot += round(vo / du, 0)
        st.metric("Dotation Annuelle aux Amortissements (6813)", f"{tot_dot:,.0f} F CFA".replace(",", " "))
        if st.button("✅ Passer l'OD d'Amortissement Annuel (6813 / 28xx)", type="primary", key="btn_od_amort"):
            dt_cl = f"31/12/{dos['exercice']}"
            ecr_am = []
            for _, r in df_immo.iterrows():
                vo = float(r.get("Valeur_Origine") or 0)
                du = float(r.get("Duree_Ans") or 1)
                dot = round(vo / du, 0) if (vo > 0 and du > 0) else 0.0
                if dot > 0:
                    ecr_am.append({"Date": dt_cl, "Journal": "OD", "Piece": "AMORT-2027", "Compte": "681300", "Libelle": f"Dotation amort. {r.get('Bien', '')}", "Debit": dot, "Credit": 0.0})
                    ecr_am.append({"Date": dt_cl, "Journal": "OD", "Piece": "AMORT-2027", "Compte": str(r.get("Compte_Amort", "284000")), "Libelle": f"Amort. {r.get('Bien', '')}", "Debit": 0.0, "Credit": dot})
            if ecr_am:
                enregistrer_operation_comptable(ecr_am, "Amortissements SYSCOHADA")
                st.success("✅ Écriture d'amortissement enregistrée !")
    with sp2_4:
        st.subheader(f"🔍 Rapprochement & Lettrage des Comptes Tiers — {dos['raison_sociale']}")
        t_ouv = st.session_state.get("titres_ouverts", pd.DataFrame())
        if isinstance(t_ouv, pd.DataFrame) and not t_ouv.empty:
            st.dataframe(t_ouv, use_container_width=True)
        else:
            st.info("Aucun titre ouvert client (411) ou fournisseur (401) enregistré pour le moment.")

    with sp2_5:
        st.subheader(f"📦 Gestion des Stocks, Valorisation CMUP & Inventaire SYSCOHADA — {dos['raison_sociale']}")
        st.caption("Pilotage dédié aux commerçants de gros, demi-gros et distributeurs : calcul du Coût Moyen Unitaire Pondéré (CMUP), détection des écarts d'inventaire (vol/casse) et écritures de variation de stocks.")

        if "stocks_articles" not in st.session_state:
            st.session_state["stocks_articles"] = [
                {"Code": "ART-001", "Désignation": "Riz Parfumé Sac 50kg (Gros)", "Stock_Initial_Qte": 200, "Cout_Unit_Initial": 18500.0, "Entrees_Qte": 500, "Cout_Unit_Entree": 19000.0, "Sorties_Ventes_Qte": 580, "Stock_Physique_Reel": 115},
                {"Code": "ART-002", "Désignation": "Huile Végétale Bidon 20L", "Stock_Initial_Qte": 150, "Cout_Unit_Initial": 16000.0, "Entrees_Qte": 300, "Cout_Unit_Entree": 16500.0, "Sorties_Ventes_Qte": 360, "Stock_Physique_Reel": 90},
                {"Code": "ART-003", "Désignation": "Sucre Cristallisé Sac 50kg", "Stock_Initial_Qte": 100, "Cout_Unit_Initial": 26000.0, "Entrees_Qte": 250, "Cout_Unit_Entree": 26200.0, "Sorties_Ventes_Qte": 290, "Stock_Physique_Reel": 58},
            ]

        st.markdown("**1️⃣ Fiche de Mouvements & Comptage Physique (Modifiable en direct) :**")
        df_st_edit = st.data_editor(
            pd.DataFrame(st.session_state["stocks_articles"]),
            num_rows="dynamic",
            use_container_width=True,
            key="ed_stocks_p2"
        )
        st.session_state["stocks_articles"] = df_st_edit.to_dict(orient="records")

        if not df_st_edit.empty:
            lignes_calc = []
            tot_val_si = 0.0
            tot_val_sf_reel = 0.0
            tot_perte_ecart = 0.0

            for _, r in df_st_edit.iterrows():
                si_q = float(r.get("Stock_Initial_Qte") or 0)
                si_cu = float(r.get("Cout_Unit_Initial") or 0)
                en_q = float(r.get("Entrees_Qte") or 0)
                en_cu = float(r.get("Cout_Unit_Entree") or 0)
                so_q = float(r.get("Sorties_Ventes_Qte") or 0)
                ph_q = float(r.get("Stock_Physique_Reel") or 0)

                val_si = si_q * si_cu
                val_en = en_q * en_cu
                qte_dispo = si_q + en_q
                cmup = round((val_si + val_en) / qte_dispo, 2) if qte_dispo > 0 else si_cu

                stock_theo_q = max(0.0, qte_dispo - so_q)
                ecart_q = ph_q - stock_theo_q
                ecart_val = round(ecart_q * cmup, 0)
                val_sf_reel = round(ph_q * cmup, 0)

                tot_val_si += val_si
                tot_val_sf_reel += val_sf_reel
                if ecart_val < 0:
                    tot_perte_ecart += abs(ecart_val)

                lignes_calc.append({
                    "Code": r.get("Code", ""),
                    "Article": r.get("Désignation", ""),
                    "CMUP (F CFA)": cmup,
                    "Stock Théorique": stock_theo_q,
                    "Stock Physique": ph_q,
                    "Écart (Qté)": ecart_q,
                    "Écart Valeur (F CFA)": ecart_val,
                    "Valeur Stock Final Réel": val_sf_reel
                })

            df_valorise = pd.DataFrame(lignes_calc)
            variation_stock_sys = tot_val_si - tot_val_sf_reel

            st.markdown("**2️⃣ Valorisation CMUP & Audit Anti-Démarque (Vol / Casse / Péremption) :**")
            sk1, sk2, sk3, sk4 = st.columns(4)
            sk1.metric("Stock Initial Valorisé", f"{tot_val_si:,.0f} F".replace(",", " "))
            sk2.metric("Stock Final Physique (CMUP)", f"{tot_val_sf_reel:,.0f} F".replace(",", " "))
            sk3.metric("Manquants / Démarque Détectée", f"{tot_perte_ecart:,.0f} F".replace(",", " "), "Alerte contrôle magasin" if tot_perte_ecart > 0 else "Aucun manquant")
            sk4.metric("Variation Stock (6031)", f"{variation_stock_sys:,.0f} F".replace(",", " "), "Déstockage net" if variation_stock_sys > 0 else "Stockage net")

            st.dataframe(df_valorise, use_container_width=True)

            st.divider()
            c_st1, c_st2 = st.columns(2)
            with c_st1:
                dt_inv = st.text_input("Date d'arrêté d'inventaire :", value=datetime.now().strftime("%d/%m/%Y"), key="dt_inv_p2")
            with c_st2:
                if st.button("✅ Comptabiliser la Variation de Stock SYSCOHADA (6031 / 311)", type="primary", use_container_width=True, key="btn_od_stock"):
                    ecritures_st = []
                    if tot_val_si > 0:
                        ecritures_st.append({"Date": dt_inv, "Journal": "OD", "Piece": "INV-STOCK", "Compte": "603100", "Libelle": "Annulation stock initial marchandises", "Debit": tot_val_si, "Credit": 0.0})
                        ecritures_st.append({"Date": dt_inv, "Journal": "OD", "Piece": "INV-STOCK", "Compte": "311000", "Libelle": "Solde stock initial marchandises", "Debit": 0.0, "Credit": tot_val_si})
                    if tot_val_sf_reel > 0:
                        ecritures_st.append({"Date": dt_inv, "Journal": "OD", "Piece": "INV-STOCK", "Compte": "311000", "Libelle": "Constatation stock final physique (CMUP)", "Debit": tot_val_sf_reel, "Credit": 0.0})
                        ecritures_st.append({"Date": dt_inv, "Journal": "OD", "Piece": "INV-STOCK", "Compte": "603100", "Libelle": "Variation stock final marchandises", "Debit": 0.0, "Credit": tot_val_sf_reel})
                    if ecritures_st:
                        enregistrer_operation_comptable(ecritures_st, "Inventaire Physique CMUP")
                        st.success("✅ Écritures SYSCOHADA d'inventaire (311 / 6031) enregistrées dans le Journal Central !")
