import streamlit as st
import pandas as pd
import io
import os
import re
import json
from datetime import datetime
from fpdf import FPDF
from PIL import Image

try:
    import pytesseract
except Exception:
    pytesseract = None

try:
    from google import genai
    GENAI_DISPO = True
except ImportError:
    GENAI_DISPO = False

CENTRES_FISCAUX_COFI = {
    "A": "Dakar Plateau 1", "B": "Dakar Plateau 2", "C": "Grand Dakar",
    "D": "Pikine", "E": "Rufisque", "F": "Thiès",
    "G": "Centre des Grandes Entreprises (CGE)", "H": "Louga", "J": "Diourbel",
    "K": "Saint-Louis", "L": "Tambacounda", "M": "Kaolack",
    "N": "Fatick", "P": "Ziguinchor", "Q": "Kolda",
    "R": "Parcelles Assainies", "S": "Professions Libérales", "T": "Guédiawaye",
    "U": "Dakar-Médina", "V": "Dakar Liberté", "W": "Matam",
    "Z": "Centre des Moyennes Entreprises (CME)"
}

FORMES_JURIDIQUES_COFI = {
    "1": "Particulier / Entreprise Individuelle", "2": "SARL", "3": "SA",
    "4": "Société en Commandite Simple", "5": "Société Commandite par Actions",
    "6": "GIE", "7": "Société Civile", "8": "Société en Nom Collectif (SNC)",
    "9": "Association / Coopérative", "0": "Autres formes"
}

def decoder_cofi_senegal(identifiant_fiscal):
    s = re.sub(r'\s+', '', str(identifiant_fiscal or "").upper())
    m = re.search(r'([012][A-Z]\d)$', s)
    if not m:
        return {
            "valide": False, "cofi": "", "regime_code": "",
            "regime_lib": "COFI non renseigné ou incomplet",
            "centre_lib": "Non précisé", "forme_lib": "Non précisée",
            "regle_paiement": "INCONNU", "assujetti_tva": True
        }
    cofi = m.group(1)
    r_code, c_code, f_code = cofi[0], cofi[1], cofi[2]
    centre_lib = CENTRES_FISCAUX_COFI.get(c_code, f"Centre ({c_code})")
    forme_lib = FORMES_JURIDIQUES_COFI.get(f_code, f"Forme ({f_code})")

    if r_code == "2":
        if c_code in ("G", "Z"):
            regle = "TTC_SANS_PRECOMPTE"
            reg_lib = f"Réel Assujetti TVA ({cofi}) — Paiement TTC intégral sans précompte ({centre_lib})"
        else:
            regle = "PRECOMPTE_TVA_100"
            reg_lib = f"Réel Assujetti TVA ({cofi}) — Précompte TVA 100% obligatoire (Centre : {centre_lib})"
        assuj = True
    elif r_code == "1":
        regle = "CGU_NON_ASSUJETTI"
        reg_lib = f"Contribution Globale Unique CGU ({cofi}) — Non assujetti TVA (TVA non facturable / non déductible)"
        assuj = False
    else:
        regle = "REEL_NON_ASSUJETTI"
        reg_lib = f"Régime du Réel Non Assujetti TVA ({cofi}) — TVA non facturable / non déductible"
        assuj = False

    return {
        "valide": True, "cofi": cofi, "regime_code": r_code,
        "regime_lib": reg_lib, "centre_lib": centre_lib, "forme_lib": forme_lib,
        "regle_paiement": regle, "assujetti_tva": assuj
    }

PLAN_COMPTES_GUIDE = {
    "Achat (AC)": [
        "601000 - Achats de marchandises (Négoce / Gros & Demi-Gros)",
        "602000 - Achats de matières premières & matériaux (BTP, Ciment, Fer, Production)",
        "604000 - Achats stockés de matières & fournitures consommables",
        "605000 - Autres achats (Carburant, Eau, Électricité, Fournitures bureau)",
        "611000 - Transports sur achats & fret",
        "621000 - Sous-traitance générale (Chantiers / Travaux sous-traités)",
        "622000 - Locations et charges locatives (Loyer bureau, magasin, engins)",
        "624000 - Entretien, réparations et maintenance",
        "625000 - Primes d'assurance (Véhicules, locaux, responsabilité)",
        "628000 - Frais de télécommunications (Internet, Téléphone)",
        "631000 - Frais bancaires et commissions",
        "632400 - Honoraires (Avocats, Notaires, Conseils, Audit)",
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
    "Opérations Diverses (OD)": [
        "603100 - Variations des stocks de marchandises (Inventaire)",
        "311000 - Stocks de marchandises (Bilan)",
        "659300 - Charges pour dépréciations sur stocks (Casse / Péremption)",
        "391000 - Dépréciations des stocks de marchandises",
        "681300 - Dotations aux amortissements des immobilisations"
    ]
}

def proposer_compte_auto(libelle, journal_defaut="AC"):
    txt = str(libelle or "").lower()
    if any(w in txt for w in ["vente", "facture client", "prestation", "travaux", "commission"]):
        if "travaux" in txt or "chantier" in txt:
            return "VE", "705000", "Ventes de travaux facturés"
        if "marchandise" in txt or "negoce" in txt or "gros" in txt:
            return "VE", "701000", "Ventes de marchandises"
        return "VE", "706000", "Prestations de services vendus"
    if any(w in txt for w in ["loyer", "bail", "location"]):
        return "AC", "622000", "Locations et charges locatives"
    if any(w in txt for w in ["senelec", "sde", "sen'eau", "carburant", "gasoil", "fourniture", "eau", "electricite"]):
        return "AC", "605000", "Autres achats (Eau, Élec, Carburant)"
    if any(w in txt for w in ["orange", "free", "expresso", "internet", "telecom", "telephone", "fibre"]):
        return "AC", "628000", "Frais de télécommunications"
    if any(w in txt for w in ["assurance", "axa", "nsia", "allianz", "sunu", "amsa", "prime"]):
        return "AC", "625000", "Primes d'assurance"
    if any(w in txt for w in ["transport", "fret", "transit", "douane", "livraison"]):
        return "AC", "611000", "Transports sur achats & fret"
    if any(w in txt for w in ["honoraire", "notaire", "avocat", "conseil", "audit"]):
        return "AC", "632400", "Honoraires professionnels"
    if journal_defaut == "VE":
        return "VE", "701000", "Ventes de marchandises"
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
    m_nin = re.search(r'(?:NINEA|NCC|IFU)\s*[:.-]*\s*([0-9]{5,9}\s*[012][A-Z]\d)', texte_brut, re.IGNORECASE)
    if m_nin:
        infos["ninea"] = m_nin.group(1).strip().upper()[:20]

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

def analyser_documents_stocks_ia(liste_fichiers, ctx):
    if not liste_fichiers:
        return []
    textes_docs = []
    for f in liste_fichiers:
        nom = f.name
        txt = ""
        if nom.lower().endswith(".pdf"):
            import pdfplumber
            with pdfplumber.open(f) as p_doc:
                txt = "\n".join([pg.extract_text() or "" for pg in p_doc.pages])
        elif nom.lower().endswith((".png", ".jpg", ".jpeg")) and pytesseract is not None:
            txt = pytesseract.image_to_string(Image.open(f), lang="fra+eng")
        elif nom.lower().endswith((".xlsx", ".xls", ".csv")):
            df_t = ctx["lire_un_fichier"](f)
            txt = df_t.to_string() if not df_t.empty else ""
        else:
            txt = f.getvalue().decode("utf-8", errors="ignore")
        if txt.strip():
            textes_docs.append(f"=== DOCUMENT : {nom} ===\n{txt[:3500]}")

    if not textes_docs:
        return []

    bloc_concat = "\n\n".join(textes_docs)
    cle_api = st.secrets.get("GEMINI_API_KEY", "")
    if GENAI_DISPO and cle_api:
        try:
            client = genai.Client(api_key=cle_api)
            prompt_st = (
                "Tu es un expert en comptabilité matière SYSCOHADA. Analyse ces documents commerciaux (factures d'achat, factures de vente, bons de livraison) "
                "et extrais CHAQUE mouvement de marchandise sous forme d'un tableau JSON strict (sans texte autour, uniquement le JSON) avec les clés exactes : "
                '[{"Date": "JJ/MM/AAAA", "Piece": "N° doc", "Type_Mouvement": "ENTREE (Achat)" ou "SORTIE (Vente/Livraison)", '
                '"Code_Article": "ART-XXX", "Designation": "Nom précis du produit", "Quantite": 0, "Prix_Unitaire": 0, "Tiers": "Nom client ou fournisseur"}].\n'
                f"Documents :\n{bloc_concat}"
            )
            for mod in ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.0-flash"]:
                try:
                    rep = client.models.generate_content(model=mod, contents=prompt_st)
                    if rep and rep.text:
                        brut_j = re.sub(r'^```json|```$', '', rep.text.strip(), flags=re.MULTILINE).strip()
                        data_j = json.loads(brut_j)
                        if isinstance(data_j, list) and data_j:
                            return data_j
                except Exception:
                    continue
        except Exception:
            pass

    mouvements_secours = []
    for doc_txt in textes_docs:
        lignes = [l.strip() for l in doc_txt.split("\n") if l.strip()]
        nom_d = lignes[0].replace("=", "").replace("DOCUMENT :", "").strip() if lignes else "DOC"
        est_vente = any(w in doc_txt.lower() for w in ["facture client", "fv-", "bon de livraison", "bl-", "vente", "doit :"])
        type_m = "SORTIE (Vente/Livraison)" if est_vente else "ENTREE (Achat)"
        inf = extraire_infos_facture_texte(doc_txt)
        for idx_l, l in enumerate(lignes):
            m_art = re.search(r'^([A-Za-zÀ-ÿ0-9\s/-]{4,35})\s+(\d{1,5})\s+(\d{1,3}(?:[\s.,]\d{3})+|\d{3,7})', l)
            if m_art and not any(k in l.lower() for k in ["total", "tva", "date", "ninea", "rccm", "facture"]):
                des = m_art.group(1).strip()
                qte = float(m_art.group(2))
                pu = ctx["nettoyer_montant"](m_art.group(3))
                if qte > 0 and pu > 0:
                    mouvements_secours.append({
                        "Date": inf["date"], "Piece": inf["piece"], "Type_Mouvement": type_m,
                        "Code_Article": f"ART-{abs(hash(des.lower())) % 900 + 100}",
                        "Designation": des, "Quantite": qte, "Prix_Unitaire": pu, "Tiers": inf["tiers"]
                    })
        if not mouvements_secours and inf["ht"] > 0:
            mouvements_secours.append({
                "Date": inf["date"], "Piece": inf["piece"], "Type_Mouvement": type_m,
                "Code_Article": "ART-001", "Designation": f"Marchandises ({nom_d[:25]})",
                "Quantite": 1.0, "Prix_Unitaire": inf["ht"], "Tiers": inf["tiers"]
            })
    return mouvements_secours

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
    pdf.cell(0, 5, "Retenue a la source sur fournisseur assujetti hors CGE/CME (COFI ne commencant pas par 2G ou 2Z)", ln=True)
    pdf.ln(10)

    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "1. IDENTIFICATION DE L'ENTREPRISE COLLECTRICE (CLIENT)", ln=True)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(25, 25, 25)
    pdf.cell(0, 6, nettoyer_txt(f"Raison Sociale : {dos['raison_sociale']}"), ln=True)
    pdf.cell(0, 6, nettoyer_txt(f"NINEA / COFI : {dos.get('identifiant_fiscal') or 'Non renseigne'} | RCCM : {dos.get('rccm') or 'Non renseigne'}"), ln=True)
    pdf.cell(0, 6, nettoyer_txt(f"Adresse : {dos.get('adresse') or 'Dakar, Senegal'}"), ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "2. IDENTIFICATION DU FOURNISSEUR / PRESTATAIRE PRECOMPTE", ln=True)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(25, 25, 25)
    pdf.cell(0, 6, nettoyer_txt(f"Nom / Raison Sociale : {fournisseur}"), ln=True)
    pdf.cell(0, 6, nettoyer_txt(f"NINEA / COFI Fournisseur : {ninea_fourn}"), ln=True)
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

def generer_facture_client_pdf(dos, client_nom, client_ninea, client_adr, num_fac, date_fac, lignes_df, tva_taux, mention_fiscale, nettoyer_txt):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(15, 37, 55)
    pdf.rect(0, 0, 210, 32, "F")
    if "aksion" in dos["raison_sociale"].lower() and os.path.exists("logo_aksion_bleu.jpg"):
        pdf.image("logo_aksion_bleu.jpg", 10, 4, 24)
        pdf.set_xy(38, 7)
    else:
        pdf.set_xy(12, 7)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(212, 172, 13)
    pdf.cell(0, 7, nettoyer_txt(dos["raison_sociale"].upper()), ln=True)
    pdf.set_x(38 if "aksion" in dos["raison_sociale"].lower() else 12)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 5, nettoyer_txt(f"NINEA / COFI : {dos.get('identifiant_fiscal') or 'En cours'} | RCCM : {dos.get('rccm') or 'En cours'}"), ln=True)
    pdf.set_x(38 if "aksion" in dos["raison_sociale"].lower() else 12)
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
    pdf.cell(90, 5.5, nettoyer_txt(f"NINEA / COFI Client : {client_ninea or 'Non precise'}"), ln=True)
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

    if mention_fiscale:
        pdf.ln(5)
        pdf.set_font("Helvetica", "I", 8.8)
        pdf.set_text_color(80, 80, 80)
        pdf.multi_cell(190, 5, nettoyer_txt(mention_fiscale))

    return bytes(pdf.output()), tot_ht, mnt_tva, tot_ttc

def generer_fiche_stock_pdf(dos, article_nom, df_fiche, nettoyer_txt):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(15, 37, 55)
    pdf.rect(0, 0, 210, 28, "F")
    pdf.set_xy(12, 6)
    pdf.set_font("Helvetica", "B", 13.5)
    pdf.set_text_color(212, 172, 13)
    pdf.cell(0, 7, nettoyer_txt(f"FICHE DE STOCK SYSCOHADA (CMUP) - {dos['raison_sociale'].upper()}"), ln=True)
    pdf.set_x(12)
    pdf.set_font("Helvetica", "", 8.8)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 5, nettoyer_txt(f"Article : {article_nom} | Edite le : {datetime.today().strftime('%d/%m/%Y')}"), ln=True)
    pdf.ln(8)

    pdf.set_fill_color(15, 37, 55)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.cell(22, 7.5, "Date", border=1, fill=True)
    pdf.cell(26, 7.5, "Piece", border=1, fill=True)
    pdf.cell(42, 7.5, "Mouvement / Tiers", border=1, fill=True)
    pdf.cell(22, 7.5, "Entree Qte", border=1, align="R", fill=True)
    pdf.cell(22, 7.5, "Sortie Qte", border=1, align="R", fill=True)
    pdf.cell(26, 7.5, "CMUP (F)", border=1, align="R", fill=True)
    pdf.cell(30, 7.5, "Stock Val. (F)", border=1, align="R", fill=True, ln=True)

    pdf.set_text_color(20, 20, 20)
    pdf.set_font("Helvetica", "", 8)
    for _, r in df_fiche.iterrows():
        pdf.cell(22, 6.5, nettoyer_txt(str(r.get("Date", "")))[:10], border=1)
        pdf.cell(26, 6.5, nettoyer_txt(str(r.get("Piece", "")))[:14], border=1)
        pdf.cell(42, 6.5, nettoyer_txt(str(r.get("Tiers", "")))[:23], border=1)
        pdf.cell(22, 6.5, f"{float(r.get('Entree_Qte', 0)):g}", border=1, align="R")
        pdf.cell(22, 6.5, f"{float(r.get('Sortie_Qte', 0)):g}", border=1, align="R")
        pdf.cell(26, 6.5, f"{float(r.get('CMUP', 0)):,.0f}".replace(",", " "), border=1, align="R")
        pdf.cell(30, 6.5, f"{float(r.get('Valeur_Stock', 0)):,.0f}".replace(",", " "), border=1, align="R", ln=True)

    return bytes(pdf.output())

def afficher(ctx):
    dos = ctx["dos"]
    enregistrer_operation_comptable = ctx["enregistrer_operation_comptable"]
    creer_titre_ouvert = ctx["creer_titre_ouvert"]
    nettoyer_montant = ctx["nettoyer_montant"]
    convertir_date_propre = ctx["convertir_date_propre"]
    nettoyer_txt = ctx["nettoyer_texte_pdf"]

    cofi_dossier = decoder_cofi_senegal(dos.get("identifiant_fiscal", ""))

    sp2_1, sp2_2, sp2_3, sp2_4, sp2_5 = st.tabs([
        "📥 2.1 Import & Comptabilisation Auto (COFI)",
        "🧾 2.2 Facturation Cabinet & Clients",
        "🏗️ 2.3 Immobilisations & Amortissements",
        "🔍 2.4 Rapprochement Comptes Tiers",
        "📦 2.5 Comptabilité Matière, IA & Stocks CMUP"
    ])

    with sp2_1:
        st.subheader(f"📥 Importation Multi-Pièces & Décodeur Fiscal COFI DGID — {dos['raison_sociale']}")
        if cofi_dossier["valide"]:
            st.caption(f"🆔 **Régime fiscal du dossier actif :** {cofi_dossier['regime_lib']}")

        fichiers_p2 = st.file_uploader(
            "Glissez une ou plusieurs pièces comptables (Factures, Reçus, Relevés) :",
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
                        ninea_op = st.text_input("NINEA + COFI du tiers (ex: 0001462 2G3) :", value=inf_f["ninea"])
                        lib_op = st.text_input("Libellé comptable :", value=f"{inf_f['tiers']} - Facture {inf_f['piece']}")
                    with c3:
                        j_def = "VE" if "Vente" in type_op else "AC"
                        _, cpt_sugg, _ = proposer_compte_auto(lib_op, j_def)
                        liste_cpts = PLAN_COMPTES_GUIDE["Vente (VE)"] if j_def == "VE" else PLAN_COMPTES_GUIDE["Achat (AC)"]
                        idx_c = next((i for i, x in enumerate(liste_cpts) if x.startswith(cpt_sugg)), 0)
                        cpt_choisi = st.selectbox("Compte de charge / produit :", liste_cpts, index=idx_c)
                        mnt_ht_in = st.number_input("Montant HT (F CFA) :", min_value=0.0, value=float(inf_f["ht"]), step=1000.0)
                        tva_in = st.number_input("Montant TVA (F CFA) :", min_value=0.0, value=float(inf_f["tva"]), step=500.0)

                    cofi_tiers = decoder_cofi_senegal(ninea_op)
                    if ninea_op.strip():
                        if cofi_tiers["regle_paiement"] == "TTC_SANS_PRECOMPTE":
                            st.success(f"✅ **COFI {cofi_tiers['cofi']} ({cofi_tiers['centre_lib']}) :** Fournisseur CGE/CME — Paiement **TTC intégral sans précompte**.")
                        elif cofi_tiers["regle_paiement"] == "PRECOMPTE_TVA_100":
                            st.warning(f"⚠️ **COFI {cofi_tiers['cofi']} ({cofi_tiers['centre_lib']}) :** Assujetti hors G/Z — **Précompte TVA 100% obligatoire** (Paiement HT au fournisseur + reversement TVA DGID).")
                        elif cofi_tiers["regle_paiement"] in ("CGU_NON_ASSUJETTI", "REEL_NON_ASSUJETTI"):
                            st.error(f"🚫 **COFI {cofi_tiers['cofi']} :** {cofi_tiers['regime_lib']}.")

                    retenue_spec = st.selectbox("Règle fiscale appliquée :", [
                        "Automatique selon COFI DGID (2G/2Z = TTC sans précompte | Autre 2 = Précompte 100% | 0/1 = Sans TVA)",
                        "Forcer Paiement TTC Intégral (Fournisseur 2G ou 2Z)",
                        "Forcer Précompte TVA 100% (Fournisseur assujetti hors 2G/2Z)",
                        "Retenue BRS 5% (Prestataire individuel sans NINEA)",
                        "Exonéré / Non assujetti TVA (COFI 0 ou 1)"
                    ])
                    delai_reg = st.number_input("Délai d'échéance (jours, 0 = comptant) :", min_value=0, max_value=180, value=30, step=15)
                    btn_val_p2 = st.form_submit_button("✅ Comptabiliser la Pièce selon Règle DGID", type="primary", use_container_width=True)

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
                        est_ttc_direct = ("Forcer Paiement TTC" in retenue_spec) or ("Automatique" in retenue_spec and cofi_tiers["regle_paiement"] == "TTC_SANS_PRECOMPTE")
                        est_precompte = ("Forcer Précompte" in retenue_spec) or ("Automatique" in retenue_spec and cofi_tiers["regle_paiement"] == "PRECOMPTE_TVA_100" and tva_in > 0)
                        est_non_assuj = ("Exonéré" in retenue_spec) or ("Automatique" in retenue_spec and cofi_tiers["regle_paiement"] in ("CGU_NON_ASSUJETTI", "REEL_NON_ASSUJETTI"))
                        est_brs = ("BRS" in retenue_spec)

                        ecritures = [{"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": code_cpt, "Libelle": lib_op, "Debit": mnt_ht_in, "Credit": 0.0}]
                        net_fournisseur = ttc_tot
                        if est_non_assuj:
                            net_fournisseur = mnt_ht_in
                        elif est_precompte and tva_in > 0:
                            ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "445200", "Libelle": f"TVA récupérable précomptée / {num_p}", "Debit": tva_in, "Credit": 0.0})
                            ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "444100", "Libelle": f"TVA précomptée à reverser DGID / {num_p}", "Debit": 0.0, "Credit": tva_in})
                            net_fournisseur = mnt_ht_in
                            st.session_state["derniere_attestation_precompte"] = {
                                "fournisseur": tiers_op, "ninea": ninea_op or cofi_tiers["cofi"], "piece": num_p, "date": dt_op, "ht": mnt_ht_in, "tva": tva_in
                            }
                        elif tva_in > 0:
                            ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "445200", "Libelle": f"TVA déductible ({cofi_tiers['cofi'] or '2G/2Z'}) / {num_p}", "Debit": tva_in, "Credit": 0.0})

                        if est_brs:
                            mnt_brs = round(mnt_ht_in * 0.05, 0)
                            ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "447800", "Libelle": f"Retenue BRS 5% à reverser DGID / {num_p}", "Debit": 0.0, "Credit": mnt_brs})
                            net_fournisseur -= mnt_brs

                        ecritures.append({"Date": dt_op, "Journal": "AC", "Piece": num_p, "Compte": "401000", "Libelle": f"Fournisseur {tiers_op} - {num_p}", "Debit": 0.0, "Credit": net_fournisseur})
                        enregistrer_operation_comptable(ecritures, "Crédit Fournisseur (401)")
                        creer_titre_ouvert("Fournisseur (401)", num_p, tiers_op, dt_op, delai_reg, net_fournisseur)
                        st.success(f"✅ Pièce {num_p} comptabilisée (Net fournisseur : {net_fournisseur:,.0f} F CFA) !".replace(",", " "))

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
        st.subheader(f"🧾 Facturation Officielle au nom de : {dos['raison_sociale']}")
        if "aksion" in dos["raison_sociale"].lower():
            st.info("🏛️ **Mode Cabinet AKSION FINEX actif :** Vous émettez actuellement vos propres factures d'honoraires/conseil au nom d'AKSION FINEX. Pour facturer au nom d'un client, sélectionnez son dossier dans la barre latérale.")
        else:
            st.info(f"🏢 **Mode Mandataire Client actif :** Cette facture sera émise officiellement au nom, NINEA/COFI et adresse de **{dos['raison_sociale']}** pour ses propres clients.")

        mention_auto = ""
        taux_tva_defaut = 0
        if cofi_dossier["valide"] and not cofi_dossier["assujetti_tva"]:
            taux_tva_defaut = 1
            mention_auto = f"Entreprise soumise au regime {cofi_dossier['regime_lib']} - TVA non applicable (CGI Senegal)."
            st.warning(f"⚖️ **Règle COFI {cofi_dossier['cofi']} détectée :** Ce dossier n'est pas assujetti à la TVA — facturation verrouillée à **0 %** avec mention légale obligatoire.")

        fc1, fc2 = st.columns(2)
        with fc1:
            cli_nom = st.text_input("Nom / Raison sociale du client facturé :", placeholder="Ex: Société Générale de Distribution", key="fac_cli_nom")
            cli_ninea = st.text_input("NINEA / COFI du client facturé :", placeholder="Ex: 004589214 2G3", key="fac_cli_nin")
            cli_adr = st.text_input("Adresse du client facturé :", value="Dakar, Sénégal", key="fac_cli_adr")
        with fc2:
            num_fac_v = st.text_input("Numéro de facture :", value=f"FV-2027-{datetime.today().strftime('%m%d')}", key="fac_num_v")
            dt_fac_v = st.text_input("Date d'émission :", value=datetime.today().strftime("%d/%m/%Y"), key="fac_dt_v")
            tva_fac_v = st.selectbox("Taux TVA applicable :", [18.0, 0.0], index=taux_tva_defaut, key="fac_tva_v")

        df_lignes_fac = st.data_editor(
            pd.DataFrame([
                {"Designation": "Honoraires d'assistance / Prestations de conseil" if "aksion" in dos["raison_sociale"].lower() else "Vente de marchandises / Prestations", "Quantite": 1, "Prix_Unitaire_HT": 500000.0},
            ]),
            num_rows="dynamic",
            use_container_width=True,
            key="ed_lignes_fac"
        )
        if cli_nom.strip():
            pdf_fac_bytes, ht_f, tva_f, ttc_f = generer_facture_client_pdf(dos, cli_nom, cli_ninea, cli_adr, num_fac_v, dt_fac_v, df_lignes_fac, tva_fac_v, mention_auto, nettoyer_txt)
            bf1, bf2 = st.columns(2)
            with bf1:
                st.download_button(
                    f"📄 Télécharger la Facture ({dos['raison_sociale'][:22]}) (PDF)",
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
                        {"Date": dt_fac_v, "Journal": "VE", "Piece": num_fac_v, "Compte": cpt_v, "Libelle": f"Facture {num_fac_v} - {cli_nom}", "Debit": 0.0, "Credit": ht_f}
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
        st.subheader(f"📦 Comptabilité Matière IA, Fiches de Stock CMUP & Inventaire — {dos['raison_sociale']}")
        st.caption("Importez en lot des factures d'achats, factures de ventes et bons de livraison (PDF, Excel, CSV, Photos) : l'IA classe chaque mouvement sur la fiche de stock du produit, recalcule le CMUP et croise le solde théorique avec l'inventaire physique.")

        if "mouvements_stocks_p2" not in st.session_state:
            st.session_state["mouvements_stocks_p2"] = [
                {"Date": "02/01/2027", "Piece": "SI-2027", "Type_Mouvement": "ENTREE (Achat)", "Code_Article": "ART-001", "Designation": "Riz Parfumé Sac 50kg (Gros)", "Quantite": 200.0, "Prix_Unitaire": 18500.0, "Tiers": "Stock Initial"},
                {"Date": "10/01/2027", "Piece": "FA-2027-014", "Type_Mouvement": "ENTREE (Achat)", "Code_Article": "ART-001", "Designation": "Riz Parfumé Sac 50kg (Gros)", "Quantite": 300.0, "Prix_Unitaire": 19000.0, "Tiers": "Importateur Dakar Négoce"},
                {"Date": "18/01/2027", "Piece": "FV-2027-088", "Type_Mouvement": "SORTIE (Vente/Livraison)", "Code_Article": "ART-001", "Designation": "Riz Parfumé Sac 50kg (Gros)", "Quantite": 380.0, "Prix_Unitaire": 20500.0, "Tiers": "Client Demi-Gros Petersen"},
                {"Date": "02/01/2027", "Piece": "SI-2027", "Type_Mouvement": "ENTREE (Achat)", "Code_Article": "ART-002", "Designation": "Huile Végétale Bidon 20L", "Quantite": 150.0, "Prix_Unitaire": 16000.0, "Tiers": "Stock Initial"},
                {"Date": "22/01/2027", "Piece": "FV-2027-095", "Type_Mouvement": "SORTIE (Vente/Livraison)", "Code_Article": "ART-002", "Designation": "Huile Végétale Bidon 20L", "Quantite": 95.0, "Prix_Unitaire": 17800.0, "Tiers": "Alimentation Plateau"},
            ]

        st.markdown("**1️⃣ Collecte & Reconnaissance IA Multi-Documents (Factures Achat, Vente, Bons de Livraison) :**")
        docs_stocks = st.file_uploader(
            "Importez plusieurs factures ou bons de livraison à la fois (PDF, Excel, CSV, JPG/PNG) :",
            type=["pdf", "xlsx", "xls", "csv", "jpg", "jpeg", "png", "txt"],
            accept_multiple_files=True,
            key="up_docs_stocks_p2"
        )
        if docs_stocks:
            if st.button("🤖 Extraire & Classer les Marchandises par Produit via IA", type="primary", key="btn_ia_stocks"):
                with st.spinner("Analyse des factures et ventilation sur les fiches de stock..."):
                    nv_mvts = analyser_documents_stocks_ia(docs_stocks, ctx)
                    if nv_mvts:
                        st.session_state["mouvements_stocks_p2"].extend(nv_mvts)
                        st.success(f"✅ {len(nv_mvts)} ligne(s) de marchandises extraite(s) et ventilée(s) automatiquement sur les fiches de stock !")
                    else:
                        st.warning("Aucune ligne d'article structurée détectée. Vous pouvez ajouter ou ajuster les mouvements directement dans le registre ci-dessous.")

        st.markdown("**2️⃣ Registre Général des Mouvements de Stock (Zéro mouvement sans pièce justificative) :**")
        df_mvts_edit = st.data_editor(
            pd.DataFrame(st.session_state["mouvements_stocks_p2"]),
            num_rows="dynamic",
            use_container_width=True,
            key="ed_mvts_stocks_p2"
        )
        st.session_state["mouvements_stocks_p2"] = df_mvts_edit.to_dict(orient="records")

        if not df_mvts_edit.empty:
            produits_uniques = sorted(df_mvts_edit["Designation"].dropna().astype(str).unique().tolist())
            synthese_articles = []
            fiches_par_produit = {}

            for prod in produits_uniques:
                sub = df_mvts_edit[df_mvts_edit["Designation"].astype(str) == prod]
                qte_stock = 0.0
                val_stock = 0.0
                cmup_courant = 0.0
                tot_entrees_val = 0.0
                tot_ventes_ca = 0.0
                cout_ventes_cmup = 0.0
                lignes_fiche = []

                for _, r in sub.iterrows():
                    t_m = str(r.get("Type_Mouvement", ""))
                    q = float(r.get("Quantite") or 0)
                    pu = float(r.get("Prix_Unitaire") or 0)
                    e_q, s_q = 0.0, 0.0

                    if "ENTREE" in t_m.upper():
                        e_q = q
                        val_entree = q * pu
                        tot_entrees_val += val_entree
                        qte_stock += q
                        val_stock += val_entree
                        cmup_courant = round(val_stock / qte_stock, 2) if qte_stock > 0 else pu
                    else:
                        s_q = q
                        tot_ventes_ca += (q * pu)
                        cout_sortie = round(q * cmup_courant, 0)
                        cout_ventes_cmup += cout_sortie
                        qte_stock = max(0.0, qte_stock - q)
                        val_stock = round(qte_stock * cmup_courant, 0)

                    lignes_fiche.append({
                        "Date": r.get("Date", ""),
                        "Piece": r.get("Piece", ""),
                        "Type": t_m,
                        "Tiers": r.get("Tiers", ""),
                        "Entree_Qte": e_q,
                        "Sortie_Qte": s_q,
                        "CMUP": cmup_courant,
                        "Stock_Qte": qte_stock,
                        "Valeur_Stock": val_stock
                    })

                fiches_par_produit[prod] = pd.DataFrame(lignes_fiche)
                synthese_articles.append({
                    "Article": prod,
                    "CMUP Actuel (F CFA)": cmup_courant,
                    "Solde Théorique (Qté)": qte_stock,
                    "Valeur Stock Théorique": val_stock,
                    "Marge Brute Réalisée (F CFA)": round(tot_ventes_ca - cout_ventes_cmup, 0)
                })

            st.divider()
            st.markdown("**3️⃣ Consultation de la Fiche de Stock Individuelle par Produit :**")
            prod_sel = st.selectbox("Choisir un article pour afficher sa fiche chronologique CMUP :", produits_uniques, key="sel_prod_fiche")
            df_f_sel = fiches_par_produit[prod_sel]
            st.dataframe(df_f_sel, use_container_width=True)
            pdf_fiche_bytes = generer_fiche_stock_pdf(dos, prod_sel, df_f_sel, nettoyer_txt)
            st.download_button(
                f"📄 Télécharger la Fiche de Stock Officielle PDF ({prod_sel[:30]})",
                data=pdf_fiche_bytes,
                file_name=f"Fiche_Stock_{prod_sel.replace(' ', '_')[:25]}.pdf",
                mime="application/pdf"
            )

            st.divider()
            st.markdown("**4️⃣ Contrôle Périodique d'Inventaire : Croisement Solde Théorique vs Comptage Physique Réel :**")
            col_inv1, col_inv2 = st.columns(2)
            with col_inv1:
                periodicite_inv = st.selectbox("Périodicité d'inventaire convenue avec le client :", [
                    "Inventaire Tournant Hebdomadaire (Produits sensibles / forte rotation)",
                    "Inventaire Bimensuel (Tous les 15 jours)",
                    "Inventaire Mensuel de Clôture",
                    "Inventaire Annuel Légal SYSCOHADA (31/12)"
                ], key="per_inv_p2")
            with col_inv2:
                dt_inv_p2 = st.text_input("Date du contrôle physique :", value=datetime.today().strftime("%d/%m/%Y"), key="dt_ctrl_inv_p2")

            df_croisement = pd.DataFrame(synthese_articles)
            if "comptage_physique_map" not in st.session_state:
                st.session_state["comptage_physique_map"] = {}
            df_croisement["Comptage_Physique_Reel"] = df_croisement.apply(
                lambda r: st.session_state["comptage_physique_map"].get(r["Article"], r["Solde Théorique (Qté)"]), axis=1
            )
            df_croisement_edit = st.data_editor(
                df_croisement,
                disabled=["Article", "CMUP Actuel (F CFA)", "Solde Théorique (Qté)", "Valeur Stock Théorique", "Marge Brute Réalisée (F CFA)"],
                use_container_width=True,
                key="ed_croisement_inv"
            )
            for _, r in df_croisement_edit.iterrows():
                st.session_state["comptage_physique_map"][r["Article"]] = float(r["Comptage_Physique_Reel"] or 0)

            tot_stock_reel_val = 0.0
            tot_manquants_val = 0.0
            for _, r in df_croisement_edit.iterrows():
                q_theo = float(r["Solde Théorique (Qté)"])
                q_phys = float(r["Comptage_Physique_Reel"] or 0)
                cu = float(r["CMUP Actuel (F CFA)"])
                tot_stock_reel_val += round(q_phys * cu, 0)
                if q_phys < q_theo:
                    tot_manquants_val += round((q_theo - q_phys) * cu, 0)

            ik1, ik2, ik3 = st.columns(3)
            ik1.metric("Valeur Stock Physique Réel (CMUP)", f"{tot_stock_reel_val:,.0f} F CFA".replace(",", " "))
            ik2.metric("Écart / Manquants Détectés (Vol / Casse)", f"{tot_manquants_val:,.0f} F CFA".replace(",", " "), "Alerte magasin" if tot_manquants_val > 0 else "Stock 100% conforme")
            ik3.metric("Marge Brute Cumulée Articles", f"{df_croisement_edit['Marge Brute Réalisée (F CFA)'].sum():,.0f} F CFA".replace(",", " "))

            if st.button("✅ Comptabiliser l'Inventaire Physique en Comptabilité SYSCOHADA (311 / 6031)", type="primary", use_container_width=True, key="btn_val_inv_cmup"):
                if tot_stock_reel_val > 0:
                    enregistrer_operation_comptable([
                        {"Date": dt_inv_p2, "Journal": "OD", "Piece": "INV-CMUP", "Compte": "311000", "Libelle": f"Constatation stock physique ({periodicite_inv[:25]})", "Debit": tot_stock_reel_val, "Credit": 0.0},
                        {"Date": dt_inv_p2, "Journal": "OD", "Piece": "INV-CMUP", "Compte": "603100", "Libelle": "Variation de stock marchandises (CMUP)", "Debit": 0.0, "Credit": tot_stock_reel_val}
                    ], "Inventaire Comptabilité Matière")
                    st.success(f"✅ Stock physique de {tot_stock_reel_val:,.0f} F CFA comptabilisé en 311000 / 603100 !".replace(",", " "))
