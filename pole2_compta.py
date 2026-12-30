import streamlit as st
import pandas as pd
import io
import os
import re
import pdfplumber
from datetime import datetime
from fpdf import FPDF
from openpyxl.styles import Font, PatternFill
from PIL import Image

try:
    import pytesseract
except Exception:
    pytesseract = None

PLAN_COMPTES_GUIDE = {
    "Achat (AC)": [
        "601000 - Achats de marchandises (Négoce / Revente en l'état)",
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
        "628000 - Frais de télécommunications (Orange, Free, Internet)",
        "631000 - Frais bancaires et commissions",
        "632000 - Rémunérations d'intermédiaires & honoraires (Vérifier BRS 5% / BNC 7,5%)",
        "635000 - Cotisations professionnelles & chambre de commerce",
        "637000 - Rémunérations de personnel extérieur / Intérim",
        "641000 - Impôts et taxes directs (Patente, Contribution foncière)",
        "646000 - Droits d'enregistrement et timbres fiscaux",
        "658000 - Charges diverses de gestion courante",
        "241000 - Immobilisation : Matériel et outillage (Valeur > 500 000 FCFA)",
        "244000 - Immobilisation : Matériel de transport / Véhicule"
    ],
    "Vente (VE)": [
        "701000 - Ventes de marchandises (Négoce / Commerce)",
        "702000 - Ventes de produits finis",
        "704000 - Travaux facturés (BTP, Génie civil, Chantiers)",
        "705000 - Études facturées",
        "706000 - Services vendus (Prestations, Conseil, Maintenance)",
        "707000 - Produits accessoires (Refacturation port, frais divers)"
    ]
}

def fmt_fcfa(val):
    return f"{val:,.0f} FCFA".replace(",", " ")

def deduire_compte_intelligent(texte_low, est_vente):
    if est_vente:
        if any(k in texte_low for k in ["travaux", "chantier", "vrd", "terrassement", "batiment", "bâtiment", "maconnerie"]):
            return "704000"
        if any(k in texte_low for k in ["marchandise", "vente gros", "quincaillerie", "carton", "article"]):
            return "701000"
        return "706000"
    else:
        if any(k in texte_low for k in ["ciment", "fer a beton", "fer à béton", "granulat", "sable", "gravier", "plomberie", "tuyauterie", "materiaux", "matériaux", "sococim", "dangote"]):
            return "602000"
        if any(k in texte_low for k in ["carburant", "gasoil", "essence", "senelec", "sde", "sen'eau", "papeterie", "fourniture de bureau", "cartouche"]):
            return "605000"
        if any(k in texte_low for k in ["sous-traitance", "sous traitance"]):
            return "621000"
        if any(k in texte_low for k in ["loyer", "location", "bail"]):
            return "622000"
        if any(k in texte_low for k in ["reparation", "réparation", "maintenance", "entretien", "vidange"]):
            return "624000"
        if any(k in texte_low for k in ["assurance", "axa", "allianz", "sunu", "nsia"]):
            return "625000"
        if any(k in texte_low for k in ["orange", "sonatel", "internet", "telephone", "téléphone", "free"]):
            return "628000"
        if any(k in texte_low for k in ["honoraire", "consultation", "avocat", "notaire", "expert", "audit", "prestation"]):
            return "632000"
        return "601000"

def generer_pdf_attestation_precompte(dos, tiers_nom, ninea_tiers, num_piece, dt_piece, mnt_ht, mnt_tva, chrono_classement, nettoyer_texte_pdf):
    pdf_pr = FPDF()
    pdf_pr.add_page()
    pdf_pr.set_fill_color(15, 37, 55)
    pdf_pr.rect(10, 10, 190, 24, "F")
    if os.path.exists("logo_aksion_bleu.jpg"):
        pdf_pr.image("logo_aksion_bleu.jpg", x=175, y=11.5, w=20)
    pdf_pr.set_xy(14, 13)
    pdf_pr.set_font("Helvetica", "B", 11.5)
    pdf_pr.set_text_color(255, 255, 255)
    pdf_pr.cell(158, 6, nettoyer_texte_pdf(f"ATTESTATION DE PRECOMPTE DE TVA (CGI SENEGAL)"), ln=True)
    pdf_pr.set_x(14)
    pdf_pr.set_font("Helvetica", "", 8.5)
    pdf_pr.set_text_color(212, 172, 13)
    pdf_pr.cell(158, 5, nettoyer_texte_pdf(f"Cabinet AKSION FINEX | Ref. Classement CAC : {chrono_classement}"), ln=True)
    pdf_pr.ln(10)
    pdf_pr.set_text_color(20, 20, 20)
    pdf_pr.set_font("Helvetica", "", 10.5)
    corps_pr = (
        f"Entreprise retenante (Client) : {dos['raison_sociale']}\n"
        f"NINEA / NCC Retenant : {dos.get('identifiant_fiscal') or 'En cours'} | Adresse : {dos.get('adresse') or 'Dakar, Senegal'}\n\n"
        f"Fournisseur assujetti au regime CGU : {tiers_nom}\n"
        f"NINEA du Fournisseur (Code fiscal 1) : {ninea_tiers}\n\n"
        f"Reference Facture : {num_piece} du {dt_piece}\n"
        f"Reference Classement Comptable (Chrono CAC) : {chrono_classement}\n\n"
        f"Montant Hors Taxes (HT) paye au fournisseur : {fmt_fcfa(mnt_ht)}\n"
        f"Montant TVA (18 %) precomptee et reversee au Tresor Public (Compte 444100) : {fmt_fcfa(mnt_tva)}\n\n"
        f"Fait pour servir et valoir ce que de droit conformement au Code General des Impots (CGI) du Senegal.\n"
        f"Cachet & Signature de la Direction Financiere — Edite le {datetime.now().strftime('%d/%m/%Y')}"
    )
    pdf_pr.multi_cell(0, 7, nettoyer_texte_pdf(corps_pr))
    return bytes(pdf_pr.output())
def analyser_document_comptable_ia(fichier, nom_societe_courante, nettoyer_montant):
    nom = fichier.name
    nom_low = nom.lower()
    texte = ""
    if nom_low.endswith(".pdf"):
        try:
            with pdfplumber.open(fichier) as pdf_f:
                for p_f in pdf_f.pages:
                    t = p_f.extract_text()
                    if t:
                        texte += t + "\n"
        except Exception:
            texte = ""
    elif nom_low.endswith((".jpg", ".jpeg", ".png")) and pytesseract is not None:
        try:
            img_ocr = Image.open(fichier)
            texte = pytesseract.image_to_string(img_ocr, lang="fra+eng")
        except Exception:
            texte = ""
    elif nom_low.endswith((".csv", ".txt")):
        texte = fichier.getvalue().decode("utf-8", errors="ignore")
    elif nom_low.endswith((".xlsx", ".xls")):
        try:
            df_x = pd.read_excel(fichier)
            texte = df_x.to_string()
        except Exception:
            texte = ""

    est_vente = False
    if nom_societe_courante and len(nom_societe_courante) >= 4:
        prem_lignes = "\n".join(texte.split("\n")[:6]).lower()
        if nom_societe_courante.lower()[:12] in prem_lignes:
            est_vente = True
    if any(k in nom_low for k in ["vente", "client", "fact_emise", "devis"]):
        est_vente = True

    m_dt = re.search(r'(\d{2}[/-]\d{2}[/-]\d{4})', texte)
    dt_val = m_dt.group(1).replace("-", "/") if m_dt else datetime.now().strftime("%d/%m/%Y")

    m_num = re.search(r'\b(?:Facture\s*N[°o]?|FACT|FA|Re[çc]u\s*N[°o]?|Pi[èe]ce\s*N[°o]?)\s*[:.-]*\s*([A-Z0-9][A-Z0-9/-]{3,22})', texte, re.IGNORECASE)
    num_val = m_num.group(1).strip() if m_num else nom.split(".")[0][:18].upper()

    m_ninea = re.search(r'\b(?:NINEA|NCC|IFU)\s*[:.-]*\s*([0-9A-Z][0-9A-Z\s-]{5,20})', texte, re.IGNORECASE)
    ninea_val = m_ninea.group(1).split("\n")[0].strip() if m_ninea else ""

    tiers_val = "Tiers Extrait OCR"
    for l in [x.strip() for x in texte.split("\n") if len(x.strip()) >= 3][:14]:
        if re.search(r'\b(SARL|SUARL|SA|SAS|ETS|ETABLISSEMENTS|SOCIETE|GROUPE|INDUSTRIES|QUINCAILLERIE|AGEROUTE)\b', l, re.IGNORECASE):
            if not nom_societe_courante or nom_societe_courante.lower()[:10] not in l.lower():
                tiers_val = re.sub(r'^(doit|client|fournisseur|raison sociale|emetteur)\s*[:.-]*\s*', '', l, flags=re.IGNORECASE).strip()[:45]
                break

    m_ht = re.search(r'(?:Total\s*HT|Montant\s*HT|Hors\s*Taxes|Net\s*HT)\s*[:.-]*\s*([\d\s\xa0.,]+)', texte, re.IGNORECASE)
    m_tva = re.search(r'(?:TVA\s*(?:18\s*%)?|Taxe)\s*[:.-]*\s*([\d\s\xa0.,]+)', texte, re.IGNORECASE)
    m_ttc = re.search(r'(?:Total\s*TTC|Net\s*[àa]\s*Payer|Montant\s*TTC|Total\s*G[ée]n[ée]ral)\s*[:.-]*\s*([\d\s\xa0.,]+)', texte, re.IGNORECASE)

    ht_v = nettoyer_montant(m_ht.group(1)) if m_ht else 0.0
    tva_v = nettoyer_montant(m_tva.group(1)) if m_tva else 0.0
    ttc_v = nettoyer_montant(m_ttc.group(1)) if m_ttc else 0.0

    if ht_v == 0 and ttc_v == 0:
        nums = [nettoyer_montant(x) for x in re.findall(r'\b\d{1,3}(?:[\s\xa0]\d{3})+(?:[.,]\d{2})?\b', texte)]
        nums = [n for n in nums if n >= 500]
        if nums:
            ttc_v = max(nums)

    if ht_v > 0 and tva_v == 0 and ttc_v == 0:
        tva_v = round(ht_v * 0.18, 0)
        ttc_v = ht_v + tva_v
    elif ttc_v > 0 and ht_v == 0:
        ht_v = round(ttc_v / 1.18, 0)
        tva_v = ttc_v - ht_v
    elif ht_v > 0 and ttc_v > 0 and tva_v == 0:
        tva_v = max(0.0, ttc_v - ht_v)

    cpt_auto = deduire_compte_intelligent(texte.lower(), est_vente)
    ninea_clean = re.sub(r'\s+', '', ninea_val)
    precompte_flag = (not est_vente) and ninea_clean.endswith("1") and tva_v > 0

    return {
        "Fichier": nom,
        "Type": "Vente (VE)" if est_vente else "Achat (AC)",
        "Date": dt_val,
        "Piece": num_val,
        "Tiers": tiers_val,
        "NINEA": ninea_val,
        "Precompte_TVA": precompte_flag,
        "Compte_Imput": cpt_auto,
        "HT": ht_v,
        "TVA": tva_v,
        "TTC": ttc_v,
        "Texte_Brut": texte
    }

def comptabiliser_lot_pieces(df_lot, enregistrer_operation_comptable, creer_titre_ouvert):
    nb_ok = 0
    chronos_crees = {}
    for idx_r, r in df_lot.iterrows():
        ht_v = float(r.get("HT") or 0)
        tva_v = float(r.get("TVA") or 0)
        ttc_v = float(r.get("TTC") or (ht_v + tva_v))
        if ht_v <= 0 and ttc_v <= 0:
            continue
        dt_p = str(r.get("Date") or datetime.now().strftime("%d/%m/%Y"))
        num_p = str(r.get("Piece") or "PIECE-IA")
        tiers = str(r.get("Tiers") or "Tiers")
        ninea_clean = re.sub(r'\s+', '', str(r.get("NINEA") or ""))
        cpt_imp = str(r.get("Compte_Imput") or "601000").split(" - ")[0].strip()
        typ = str(r.get("Type") or "Achat (AC)")

        if "Achat" in typ:
            est_prec = bool(r.get("Precompte_TVA")) or (ninea_clean.endswith("1") and tva_v > 0)
            ec = [{"Date": dt_p, "Journal": "AC", "Piece": num_p, "Compte": cpt_imp, "Libelle": f"Achat {tiers} ({num_p})", "Debit": ht_v, "Credit": 0.0}]
            if tva_v > 0:
                ec.append({"Date": dt_p, "Journal": "AC", "Piece": num_p, "Compte": "445200", "Libelle": f"TVA déductible {tiers}", "Debit": tva_v, "Credit": 0.0})
            if est_prec:
                ec.append({"Date": dt_p, "Journal": "AC", "Piece": num_p, "Compte": "401000", "Libelle": f"Fournisseur {tiers} (Net HT - Précompte TVA)", "Debit": 0.0, "Credit": ht_v})
                ec.append({"Date": dt_p, "Journal": "AC", "Piece": num_p, "Compte": "444100", "Libelle": f"TVA précomptée à reverser DGID ({tiers})", "Debit": 0.0, "Credit": tva_v})
                creer_titre_ouvert("Fournisseur (401)", num_p, tiers, dt_p, 30, ht_v)
            else:
                ec.append({"Date": dt_p, "Journal": "AC", "Piece": num_p, "Compte": "401000", "Libelle": f"Fournisseur {tiers} (TTC)", "Debit": 0.0, "Credit": ttc_v})
                creer_titre_ouvert("Fournisseur (401)", num_p, tiers, dt_p, 30, ttc_v)
            ch = enregistrer_operation_comptable(ec, f"Import Auto ({r.get('Fichier', num_p)})")
        else:
            ec = [
                {"Date": dt_p, "Journal": "VE", "Piece": num_p, "Compte": "411000", "Libelle": f"Client {tiers} ({num_p})", "Debit": ttc_v, "Credit": 0.0},
                {"Date": dt_p, "Journal": "VE", "Piece": num_p, "Compte": cpt_imp, "Libelle": f"Vente / Prestation {tiers}", "Debit": 0.0, "Credit": ht_v},
            ]
            if tva_v > 0:
                ec.append({"Date": dt_p, "Journal": "VE", "Piece": num_p, "Compte": "443100", "Libelle": f"TVA facturée {tiers}", "Debit": 0.0, "Credit": tva_v})
            ch = enregistrer_operation_comptable(ec, f"Import Auto ({r.get('Fichier', num_p)})")
            creer_titre_ouvert("Client (411)", num_p, tiers, dt_p, 30, ttc_v)
        chronos_crees[num_p] = ch
        nb_ok += 1
    return nb_ok, chronos_crees

def afficher(ctx):
    dos = ctx["dos"]
    lire_plusieurs_fichiers = ctx["lire_plusieurs_fichiers"]
    trouver_index_colonne = ctx["trouver_index_colonne"]
    nettoyer_montant = ctx["nettoyer_montant"]
    extraire_solde_automatique = ctx["extraire_solde_automatique"]
    convertir_date_propre = ctx["convertir_date_propre"]
    nettoyer_texte_pdf = ctx["nettoyer_texte_pdf"]
    enregistrer_operation_comptable = ctx["enregistrer_operation_comptable"]
    creer_titre_ouvert = ctx["creer_titre_ouvert"]
    detecter_identite_document = ctx.get("detecter_identite_document")

    if "fichiers_auto_comptabilises" not in st.session_state:
        st.session_state["fichiers_auto_comptabilises"] = {}

    sp2_1, sp2_2, sp2_3, sp2_4 = st.tabs([
        "⚡ 2.1 Import Multi-Pièces & Saisie Guidée",
        "📄 2.2 Facturation Client & PDF",
        "🏗️ 2.3 Immobilisations & Dotations",
        "🤝 2.4 Rapprochement Tiers (Modèle DAF)"
    ])

    with sp2_1:
        st.subheader("⚡ Import Multi-Documents Justificatifs, Chronos CAC & Précompte TVA Automatique")
        st.info("🧠 **Assistant Senior & Classement CAC :** Chaque document importé reçoit automatiquement un **Chrono de Classement** (`AC-10/001`, `VE-20/001`...) et déclenche instantanément l'**Attestation de Précompte TVA** si le fournisseur a un NINEA finissant par `1`.")

        mode_auto_inst = st.checkbox(
            "⚡ Comptabiliser automatiquement et instantanément dès le chargement des fichiers",
            value=True,
            key="chk_auto_inst2"
        )

        fichiers_lot = st.file_uploader(
            "Glissez-déposez un ou plusieurs documents justificatifs (PDF, Photos JPG/PNG, Excel, CSV) :",
            type=["pdf", "jpg", "jpeg", "png", "xlsx", "xls", "csv"],
            accept_multiple_files=True,
            key="up_lot_pieces2"
        )

        if fichiers_lot:
            resultats_lot = []
            nouveaux_a_compta = []
            for f_item in fichiers_lot:
                res_doc = analyser_document_comptable_ia(f_item, dos.get("raison_sociale", ""), nettoyer_montant)
                if res_doc["Texte_Brut"] and callable(detecter_identite_document):
                    detecter_identite_document(res_doc["Texte_Brut"], f_item.name)

                cle_f = f"{dos['raison_sociale']}_{f_item.name}_{f_item.size}"
                if cle_f not in st.session_state["fichiers_auto_comptabilises"]:
                    nouveaux_a_compta.append((cle_f, res_doc))

                vue_item = {k: v for k, v in res_doc.items() if k != "Texte_Brut"}
                vue_item["Chrono_Classement"] = st.session_state["fichiers_auto_comptabilises"].get(cle_f, "En attente")
                resultats_lot.append(vue_item)

            if mode_auto_inst and nouveaux_a_compta:
                df_nouv = pd.DataFrame([x[1] for x in nouveaux_a_compta])
                nb_inj, map_chronos = comptabiliser_lot_pieces(df_nouv, enregistrer_operation_comptable, creer_titre_ouvert)
                for cle_f, r_d in nouveaux_a_compta:
                    ch_attr = map_chronos.get(r_d["Piece"], "OK")
                    st.session_state["fichiers_auto_comptabilises"][cle_f] = ch_attr
                    for v_it in resultats_lot:
                        if v_it["Fichier"] == r_d["Fichier"]:
                            v_it["Chrono_Classement"] = ch_attr
                if nb_inj > 0:
                    st.success(f"🎉 **{nb_inj} document(s) comptabilisé(s) instantanément avec attribution automatique des Chronos de classement !**")

            df_lot_vue = pd.DataFrame(resultats_lot)

            attestations_generees = [r_a for _, r_a in df_lot_vue.iterrows() if r_a.get("Precompte_TVA")]
            if attestations_generees:
                st.warning("📄 **Précompte TVA (NINEA finissant par 1 — Régime CGU) détecté automatiquement ! Voulez-vous télécharger l'Attestation de Précompte TVA ?**")
                for idx_at, r_at in enumerate(attestations_generees):
                    pdf_at_bytes = generer_pdf_attestation_precompte(
                        dos, r_at["Tiers"], r_at["NINEA"], r_at["Piece"], r_at["Date"],
                        float(r_at["HT"]), float(r_at["TVA"]), str(r_at.get("Chrono_Classement", "AC-10/001")),
                        nettoyer_texte_pdf
                    )
                    st.download_button(
                        label=f"⬇️ Oui, télécharger l'Attestation de Précompte TVA — {r_at['Tiers']} ({fmt_fcfa(float(r_at['TVA']))})",
                        data=pdf_at_bytes,
                        file_name=f"Attestation_Precompte_TVA_{r_at['Tiers'].replace(' ', '_')}_{idx_at+1}.pdf",
                        mime="application/pdf",
                        type="primary",
                        key=f"dl_auto_prec_{idx_at}_{r_at['Piece']}"
                    )

            st.markdown("**📋 Récapitulatif des documents importés & Chronos attribués (Modifiable si besoin) :**")
            df_lot_edit = st.data_editor(df_lot_vue, num_rows="dynamic", use_container_width=True, key="ed_lot_p2")

            if not mode_auto_inst:
                if st.button("✅ Comptabiliser tout le lot dans le Journal Central", type="primary", key="btn_compta_lot2"):
                    nb_man, _ = comptabiliser_lot_pieces(df_lot_edit, enregistrer_operation_comptable, creer_titre_ouvert)
                    st.success(f"✅ {nb_man} pièce(s) comptabilisée(s) dans le Journal Central !")

        if not st.session_state["journal_central"].empty:
            with st.expander("📒 Aperçu en direct des dernières écritures & Chronos générés dans le Journal Central", expanded=True):
                st.dataframe(st.session_state["journal_central"].tail(12), use_container_width=True)

        st.divider()
        with st.expander("✍️ Saisie Guidée en Français Clair (Zéro numéro à retenir) & Précompte TVA", expanded=not bool(fichiers_lot)):
            nature_op = st.radio("Type de pièce comptable :", [
                "📥 Facture d'Achat / Frais Fournisseur (Journal AC)",
                "📤 Facture de Vente / Prestation Client (Journal VE)"
            ], horizontal=True)

            type_cle = "Achat (AC)" if "Achat" in nature_op else "Vente (VE)"

            s1, s2 = st.columns(2)
            with s1:
                dt_piece = st.text_input("Date de la pièce :", value=datetime.now().strftime("%d/%m/%Y"), key="dt_p2")
                num_piece = st.text_input("N° Facture / Référence :", value="FA-2026-001", key="num_p2")
                tiers_nom = st.text_input("Nom du Fournisseur ou Client :", value="Fournisseur Local", key="tiers_p2")
                ninea_tiers = st.text_input("NINEA / NCC du Tiers (ex: ...3 ou ...1) :", value="", key="ninea_p2")
            with s2:
                mnt_ht = st.number_input("Montant Hors Taxes (HT) :", min_value=0.0, value=100000.0, step=5000.0, key="ht_p2")
                taux_tva = st.selectbox("Taux TVA applicable :", [18.0, 0.0, 10.0], key="tva_p2")
                lib_compte_choisi = st.selectbox(
                    "Nature de l'opération (Compte SYSCOHADA choisi automatiquement) :",
                    PLAN_COMPTES_GUIDE[type_cle],
                    key="sel_cpt_guide2"
                )
                cpt_charge_prod = lib_compte_choisi.split(" - ")[0].strip()
                echeance_j = st.number_input("Délai de règlement (jours) :", min_value=0, max_value=180, value=30, key="ech_p2")

            if cpt_charge_prod == "632000":
                st.info("⚖️ **Rappel Fiscal Sénégal (BRS 5 % / BNC 7,5 %) :** Si ce prestataire n'est pas immatriculé au régime du réel (ou est un consultant indépendant), appliquez une retenue à la source (BRS 5 % si prestataire local sans NINEA réel, ou BNC 7,5 % en Côte d'Ivoire) lors du règlement.")

            mnt_tva = round(mnt_ht * (taux_tva / 100.0), 0)
            mnt_ttc = mnt_ht + mnt_tva
            ninea_saisi_clean = re.sub(r'\s+', '', ninea_tiers)
            est_precompte = "Achat" in nature_op and ninea_saisi_clean.endswith("1") and mnt_tva > 0

            if est_precompte:
                st.warning(f"⚠️ **PRÉCOMPTE TVA DÉTECTÉ (NINEA finissant par 1 — Régime CGU) :** Le fournisseur doit être payé strictement en HT (**{fmt_fcfa(mnt_ht)}**) et la TVA (**{fmt_fcfa(mnt_tva)}**) est retenue au crédit du compte **444100** pour reversement sur e-Tax.")

            k_s1, k_s2, k_s3 = st.columns(3)
            k_s1.metric("Montant HT", fmt_fcfa(mnt_ht))
            k_s2.metric("TVA Calculée", fmt_fcfa(mnt_tva))
            k_s3.metric("Net à Payer Tiers", fmt_fcfa(mnt_ht if est_precompte else mnt_ttc))

            if st.button("✅ Comptabiliser la Pièce dans le Journal Central", type="primary", key="btn_val_p2"):
                df_unitaire = pd.DataFrame([{
                    "Fichier": num_piece,
                    "Type": type_cle,
                    "Date": dt_piece, "Piece": num_piece, "Tiers": tiers_nom,
                    "NINEA": ninea_tiers, "Precompte_TVA": est_precompte,
                    "Compte_Imput": cpt_charge_prod,
                    "HT": mnt_ht, "TVA": mnt_tva, "TTC": mnt_ttc
                }])
                _, ch_u = comptabiliser_lot_pieces(df_unitaire, enregistrer_operation_comptable, creer_titre_ouvert)
                chrono_u = ch_u.get(num_piece, "OK")
                st.session_state["dernier_chrono_saisi"] = chrono_u
                st.success(f"✅ Écriture {num_piece} ({lib_compte_choisi}) comptabilisée sous le Chrono de Classement `{chrono_u}` !")

            if est_precompte:
                ch_prec_man = st.session_state.get("dernier_chrono_saisi", "AC-10/MAN")
                st.info("📄 **Précompte TVA actif : Voulez-vous télécharger l'Attestation de Précompte TVA ?**")
                pdf_pr_bytes = generer_pdf_attestation_precompte(
                    dos, tiers_nom, ninea_tiers, num_piece, dt_piece,
                    mnt_ht, mnt_tva, ch_prec_man, nettoyer_texte_pdf
                )
                st.download_button(
                    "⬇️ Oui, télécharger l'Attestation de Précompte TVA (PDF)",
                    data=pdf_pr_bytes,
                    file_name=f"Attestation_Precompte_{tiers_nom.replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    type="primary",
                    key="dl_prec_pdf2"
                )

    with sp2_2:
        st.subheader("📄 Édition de Facture Client Officielle (Comptabilisation + PDF)")
        fc1, fc2 = st.columns(2)
        with fc1:
            em_nom = st.text_input("Émetteur :", value=dos["raison_sociale"], key="em_nom2")
            em_fisc = st.text_input("Identifiants Émetteur :", value=f"NINEA: {dos.get('identifiant_fiscal') or 'En cours'} | RCCM: {dos.get('rccm') or 'En cours'}", key="em_fisc2")
            num_fact_em = st.text_input("Numéro de Facture :", value=f"FACT-{datetime.now().strftime('%Y%m')}-01", key="num_fem2")
        with fc2:
            cl_nom = st.text_input("Client facturé :", value="Client Entreprise SA", key="cl_nom2")
            date_fact_em = st.text_input("Date d'émission :", value=datetime.now().strftime("%d/%m/%Y"), key="dt_fem2")
            ech_fact_em = st.number_input("Échéance (jours) :", min_value=0, max_value=120, value=30, key="ech_fem2")

        df_lignes_init = pd.DataFrame([
            {"Désignation": "Prestation de conseil & audit financier", "Quantité": 1.0, "Prix Unitaire HT": 500000.0},
            {"Désignation": "Frais de dossier & déplacements", "Quantité": 1.0, "Prix Unitaire HT": 50000.0},
        ])
        df_lignes_edit = st.data_editor(df_lignes_init, num_rows="dynamic", use_container_width=True, key="ed_fact2")

        total_ht_em = float((df_lignes_edit["Quantité"].fillna(0) * df_lignes_edit["Prix Unitaire HT"].fillna(0)).sum())
        total_tva_em = round(total_ht_em * 0.18, 0)
        total_ttc_em = total_ht_em + total_tva_em

        fm1, fm2, fm3 = st.columns(3)
        fm1.metric("Total HT", fmt_fcfa(total_ht_em))
        fm2.metric("TVA (18 %)", fmt_fcfa(total_tva_em))
        fm3.metric("Net à Payer TTC", fmt_fcfa(total_ttc_em))

        b_f1, b_f2 = st.columns(2)
        with b_f1:
            if st.button("✅ Comptabiliser la Facture (Journal VE + Suivi Client)", type="primary", key="btn_compta_fem2"):
                if total_ttc_em > 0:
                    ec_f = [
                        {"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "411000", "Libelle": f"Facture client {cl_nom} ({num_fact_em})", "Debit": total_ttc_em, "Credit": 0.0},
                        {"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "706000", "Libelle": f"Prestations facturées {cl_nom}", "Debit": 0.0, "Credit": total_ht_em},
                        {"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "443100", "Libelle": f"TVA collectée {num_fact_em}", "Debit": 0.0, "Credit": total_tva_em},
                    ]
                    ch_f = enregistrer_operation_comptable(ec_f, "Journal Ventes")
                    creer_titre_ouvert("Client (411)", num_fact_em, cl_nom, date_fact_em, ech_fact_em, total_ttc_em)
                    st.success(f"✅ Facture {num_fact_em} comptabilisée sous Chrono `{ch_f}` et envoyée au recouvrement !")
        with b_f2:
            pdf_fa = FPDF()
            pdf_fa.add_page()
            pdf_fa.set_fill_color(15, 37, 55)
            pdf_fa.rect(10, 10, 190, 24, "F")
            if os.path.exists("logo_aksion_bleu.jpg"):
                pdf_fa.image("logo_aksion_bleu.jpg", x=175, y=11.5, w=20)
            pdf_fa.set_xy(14, 13)
            pdf_fa.set_font("Helvetica", "B", 13)
            pdf_fa.set_text_color(255, 255, 255)
            pdf_fa.cell(158, 6, nettoyer_texte_pdf(f"FACTURE N.o {num_fact_em}"), ln=True)
            pdf_fa.set_x(14)
            pdf_fa.set_font("Helvetica", "", 8.5)
            pdf_fa.set_text_color(212, 172, 13)
            pdf_fa.cell(158, 5, nettoyer_texte_pdf(f"AKSION FINEX | Edition Facture Client Officielle"), ln=True)
            pdf_fa.ln(10)
            pdf_fa.set_text_color(20, 20, 20)
            pdf_fa.set_font("Helvetica", "B", 10)
            pdf_fa.cell(95, 6, nettoyer_texte_pdf(f"Emetteur : {em_nom}"), border=1)
            pdf_fa.cell(95, 6, nettoyer_texte_pdf(f"Client : {cl_nom}"), border=1, ln=True)
            pdf_fa.set_font("Helvetica", "", 9.5)
            pdf_fa.cell(95, 6, nettoyer_texte_pdf(em_fisc), border=1)
            pdf_fa.cell(95, 6, nettoyer_texte_pdf(f"Date : {date_fact_em} | Echeance : {ech_fact_em} j"), border=1, ln=True)
            pdf_fa.ln(6)
            pdf_fa.set_font("Helvetica", "B", 9.5)
            pdf_fa.cell(100, 6, "Designation", border=1)
            pdf_fa.cell(25, 6, "Qte", border=1, align="R")
            pdf_fa.cell(32, 6, "PU HT", border=1, align="R")
            pdf_fa.cell(33, 6, "Total HT", border=1, align="R", ln=True)
            pdf_fa.set_font("Helvetica", "", 9.5)
            for _, r_l in df_lignes_edit.iterrows():
                des_l = str(r_l.get("Désignation", ""))
                qte_l = float(r_l.get("Quantité") or 0)
                pu_l = float(r_l.get("Prix Unitaire HT") or 0)
                pdf_fa.cell(100, 6, nettoyer_texte_pdf(des_l[:50]), border=1)
                pdf_fa.cell(25, 6, f"{qte_l:,.0f}", border=1, align="R")
                pdf_fa.cell(32, 6, f"{pu_l:,.0f}".replace(",", " "), border=1, align="R")
                pdf_fa.cell(33, 6, f"{qte_l * pu_l:,.0f}".replace(",", " "), border=1, align="R", ln=True)
            pdf_fa.ln(4)
            pdf_fa.set_font("Helvetica", "B", 10)
            pdf_fa.cell(157, 6, "Total Hors Taxes (HT) :", align="R")
            pdf_fa.cell(33, 6, f"{total_ht_em:,.0f}".replace(",", " "), border=1, align="R", ln=True)
            pdf_fa.cell(157, 6, "TVA (18 %) :", align="R")
            pdf_fa.cell(33, 6, f"{total_tva_em:,.0f}".replace(",", " "), border=1, align="R", ln=True)
            pdf_fa.cell(157, 6, "NET A PAYER TTC (FCFA) :", align="R")
            pdf_fa.cell(33, 6, f"{total_ttc_em:,.0f}".replace(",", " "), border=1, align="R", ln=True)

            st.download_button(
                "📄 Télécharger la Facture Officielle (PDF)",
                data=bytes(pdf_fa.output()),
                file_name=f"Facture_{num_fact_em.replace('/', '-')}_{cl_nom.replace(' ', '_')}.pdf",
                mime="application/pdf",
                type="primary",
                key="dl_fact_pdf2"
            )

    with sp2_3:
        st.subheader("🏗️ Registre des Immobilisations & Calcul des Dotations aux Amortissements")
        im1, im2, im3 = st.columns(3)
        with im1:
            lib_immo = st.text_input("Désignation du bien :", value="Véhicule utilitaire / Serveur", key="lib_im2")
            cpt_immo = st.selectbox("Compte Immobilisation :", ["244000 - Matériel de transport", "241000 - Matériel & outillage", "231000 - Bâtiments"], key="cpt_im2")
        with im2:
            val_acq = st.number_input("Valeur d'acquisition HT (FCFA) :", min_value=0.0, value=6000000.0, step=100000.0, key="val_im2")
            duree_ans = st.number_input("Durée d'amortissement (ans) :", min_value=1, max_value=30, value=5, key="dur_im2")
        with im3:
            dt_dot = st.text_input("Date d'écriture de dotation :", value=datetime.now().strftime("%d/%m/%Y"), key="dt_im2")
            dot_annuelle = round(val_acq / duree_ans, 0)
            st.metric("Dotation Annuelle Linéaire", fmt_fcfa(dot_annuelle))

        if st.button("✅ Comptabiliser la Dotation Annuelle (6813 / 28xx)", type="primary", key="btn_dot2"):
            num_im = cpt_immo.split(" - ")[0]
            cpt_am = f"28{num_im[1:]}"
            ch_dot = enregistrer_operation_comptable([
                {"Date": dt_dot, "Journal": "OD", "Piece": "DOT-AMORT", "Compte": "681300", "Libelle": f"Dotation amortissement {lib_immo}", "Debit": dot_annuelle, "Credit": 0.0},
                {"Date": dt_dot, "Journal": "OD", "Piece": "DOT-AMORT", "Compte": cpt_am, "Libelle": f"Amortissement {lib_immo}", "Debit": 0.0, "Credit": dot_annuelle},
            ], "OD Amortissements")
            st.success(f"✅ Dotation de {fmt_fcfa(dot_annuelle)} enregistrée sous Chrono `{ch_dot}` !")

    with sp2_4:
        st.subheader("🤝 État de Rapprochement des Comptes Tiers (Modèle DAF & Formules Excel)")
        t1, t2, t3 = st.columns(3)
        with t1:
            soc_t = st.text_input("Société :", value=dos["raison_sociale"], key="soc_t2")
            nom_tiers_r = st.text_input("Nom du Client ou Fournisseur :", value="Tiers Partenaire SARL", key="nom_t2")
        with t2:
            cpt_tiers_r = st.text_input("Compte Tiers SYSCOHADA :", value="411000", key="cpt_t2")
            dt_arr_t = st.text_input("Date d'arrêté :", value=datetime.now().strftime("%Y-%m-%d"), key="dt_t2")
        with t3:
            s_cp_t_man = st.number_input("Solde Comptabilité (0 = auto) :", value=0.0, step=1000.0, key="scp_t2")
            s_ex_t_man = st.number_input("Solde Relevé Tiers (0 = auto) :", value=0.0, step=1000.0, key="sex_t2")

        up_t1, up_t2 = st.columns(2)
        with up_t1:
            f_cp_t = st.file_uploader("A. Grand Livre Tiers Comptabilité (Excel/CSV/PDF)", type=["xlsx", "xls", "csv", "pdf"], accept_multiple_files=True, key="f_cpt2")
        with up_t2:
            f_ex_t = st.file_uploader("B. Extrait de Compte envoyé par le Tiers (Excel/CSV/PDF)", type=["xlsx", "xls", "csv", "pdf"], accept_multiple_files=True, key="f_ext2")

        if f_cp_t and f_ex_t:
            df_ct = lire_plusieurs_fichiers(f_cp_t)
            df_et = lire_plusieurs_fichiers(f_ex_t)
            if not df_ct.empty and not df_et.empty:
                m_c1, m_c2 = st.columns(2)
                with m_c1:
                    cc_cols = list(df_ct.columns)
                    c_dt_t = st.selectbox("Date (Compta) :", cc_cols, index=trouver_index_colonne(cc_cols, ["date"], 0), key="cdt_t2")
                    c_dc_t = st.selectbox("Pièce (Compta) :", cc_cols, index=trouver_index_colonne(cc_cols, ["piece", "doc", "ref"], 1), key="cdc_t2")
                    c_lb_t = st.selectbox("Libellé (Compta) :", cc_cols, index=trouver_index_colonne(cc_cols, ["libelle", "description"], 2), key="clb_t2")
                    c_db_t = st.selectbox("Débit (Compta) :", cc_cols, index=trouver_index_colonne(cc_cols, ["debit"], 3), key="cdb_t2")
                    c_cr_t = st.selectbox("Crédit (Compta) :", cc_cols, index=trouver_index_colonne(cc_cols, ["credit"], 4), key="ccr_t2")
                with m_c2:
                    ec_cols = list(df_et.columns)
                    e_dt_t = st.selectbox("Date (Tiers) :", ec_cols, index=trouver_index_colonne(ec_cols, ["date"], 0), key="edt_t2")
                    e_lb_t = st.selectbox("Libellé (Tiers) :", ec_cols, index=trouver_index_colonne(ec_cols, ["libelle", "description"], 1), key="elb_t2")
                    e_db_t = st.selectbox("Débit (Tiers) :", ec_cols, index=trouver_index_colonne(ec_cols, ["debit"], 2), key="edb_t2")
                    e_cr_t = st.selectbox("Crédit (Tiers) :", ec_cols, index=trouver_index_colonne(ec_cols, ["credit"], 3), key="ecr_t2")

                if st.button("🚀 Générer Rapprochement Tiers Excel (Modèle DAF)", type="primary", key="btn_rap_t2"):
                    s_cp_v = s_cp_t_man if s_cp_t_man != 0 else extraire_solde_automatique(df_ct, c_db_t, c_cr_t)[0]
                    s_ex_v = s_ex_t_man if s_ex_t_man != 0 else -extraire_solde_automatique(df_et, e_db_t, e_cr_t)[0]

                    cp_n = pd.DataFrame({"Date": df_ct[c_dt_t].apply(convertir_date_propre), "Doc": df_ct[c_dc_t].astype(str), "Libellé": df_ct[c_lb_t].astype(str), "D": df_ct[c_db_t].apply(nettoyer_montant), "C": df_ct[c_cr_t].apply(nettoyer_montant), "OK": False})
                    ex_n = pd.DataFrame({"Date": df_et[e_dt_t].apply(convertir_date_propre), "Doc": "", "Libellé": df_et[e_lb_t].astype(str), "D": df_et[e_db_t].apply(nettoyer_montant), "C": df_et[e_cr_t].apply(nettoyer_montant), "OK": False})

                    for ib, rb in ex_n.iterrows():
                        for ic, rc in cp_n.iterrows():
                            if not cp_n.at[ic, "OK"]:
                                if (rb["C"] > 0 and abs(rb["C"] - rc["D"]) <= 1) or (rb["D"] > 0 and abs(rb["D"] - rc["C"]) <= 1):
                                    ex_n.at[ib, "OK"] = True
                                    cp_n.at[ic, "OK"] = True
                                    break

                    nr_c, nr_e = cp_n[~cp_n["OK"]], ex_n[~ex_n["OK"]]
                    d2 = nr_c[nr_c["D"] > 0][["Date", "Doc", "Libellé", "D"]].rename(columns={"D": "Montant"})
                    d3 = nr_c[nr_c["C"] > 0][["Date", "Doc", "Libellé", "C"]].rename(columns={"C": "Montant"})
                    d4 = nr_e[nr_e["D"] > 0][["Date", "Doc", "Libellé", "D"]].rename(columns={"D": "Montant"})
                    d5 = nr_e[nr_e["C"] > 0][["Date", "Doc", "Libellé", "C"]].rename(columns={"C": "Montant"})

                    buf_t = io.BytesIO()
                    with pd.ExcelWriter(buf_t, engine="openpyxl") as writer:
                        ws = writer.book.create_sheet(title="1_Rapprochement_Tiers")
                        if "Sheet" in writer.book.sheetnames:
                            del writer.book["Sheet"]
                        fill_h = PatternFill(start_color="8EA9DB", end_color="8EA9DB", fill_type="solid")
                        fmt_xof = '#,##0 "FCFA"'
                        ws.merge_cells("A1:D1")
                        ws["A1"] = f"RAPPROCHEMENT DE COMPTE TIERS - {nom_tiers_r}"
                        ws["A1"].font = Font(bold=True, size=12)
                        ws["A1"].fill = fill_h
                        ws["A3"], ws["A4"], ws["D4"] = soc_t, cpt_tiers_r, dt_arr_t
                        ws.append(["", "", "", ""])
                        ws.append([f"1. Solde {soc_t} (Comptabilité)", "", "", round(float(s_cp_v), 2)])
                        r1 = ws.max_row
                        ws.cell(r1, 4).number_format = fmt_xof

                        def _rub_t(tit, df_x):
                            ws.append([tit, "", "", ""])
                            ws.append(["Date", "Pièce", "Libellé", "Montant (FCFA)"])
                            sr = ws.max_row + 1
                            if df_x.empty:
                                ws.append(["", "", "", 0.0])
                            else:
                                for _, rx in df_x.iterrows():
                                    ws.append([rx["Date"], rx["Doc"], rx["Libellé"], round(float(rx["Montant"]), 2)])
                                    ws.cell(ws.max_row, 4).number_format = fmt_xof
                            er = ws.max_row
                            ws.append(["", "", "", f"=SUM(D{sr}:D{er})"])
                            rt = ws.max_row
                            ws.cell(rt, 4).font = Font(bold=True)
                            ws.cell(rt, 4).number_format = fmt_xof
                            return rt

                        r2 = _rub_t("2. Débits comptabilité non repris chez le tiers", d2)
                        r3 = _rub_t("3. Crédits comptabilité non repris chez le tiers", d3)
                        r4 = _rub_t("4. Débits relevé tiers non comptabilisés", d4)
                        r5 = _rub_t("5. Crédits relevé tiers non comptabilisés", d5)
                        ws.append(["6. Solde rapproché", "", "", f"=D{r1}-D{r2}+D{r3}-D{r4}+D{r5}"])
                        r6 = ws.max_row
                        ws.cell(r6, 4).number_format = fmt_xof
                        ws.append(["7. Solde relevé tiers", "", "", round(float(s_ex_v), 2)])
                        r7 = ws.max_row
                        ws.cell(r7, 4).number_format = fmt_xof
                        ws.append(["8. Écart résiduel (6-7)", "", "", f"=ROUND(D{r6}-D{r7}, 0)"])
                        ws.cell(ws.max_row, 4).number_format = fmt_xof
                        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width, ws.column_dimensions["C"].width, ws.column_dimensions["D"].width = 16, 20, 48, 22

                    st.download_button(
                        "📥 Télécharger Rapprochement Tiers Excel (.xlsx)",
                        data=buf_t.getvalue(),
                        file_name=f"Rapprochement_Tiers_{nom_tiers_r.replace(' ', '_')}_{dt_arr_t}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        type="primary",
                        key="dl_rap_t2"
                    )
