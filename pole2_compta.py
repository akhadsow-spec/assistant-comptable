import streamlit as st
import pandas as pd
import pdfplumber
from fpdf import FPDF
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import re
import io
from datetime import datetime

def analyser_ninea_fournisseur(ninea_str):
    s = str(ninea_str).strip().upper()
    if not s or len(s) < 3:
        return "NON_IMMATRICULE", "🛑 NINEA absent ou incomplet : Paiement STRICTEMENT EN HORS TAXES (HT) + Retenue BRS 5 % obligatoire.", True
    suffixe = s[-3:]
    dernier_chiffre = suffixe[-1] if suffixe[-1].isdigit() else ""
    if dernier_chiffre == "3":
        return "REEL_NORMAL", f"✅ Code Fiscal '{suffixe}' (Réel Normal - Assujetti TVA) : Règlement en TTC autorisé.", False
    elif dernier_chiffre == "2":
        return "REEL_SIMPLIFIE", f"⚠️ Code Fiscal '{suffixe}' (Réel Simplifié) : Vérifier attestation TVA avant paiement TTC (sinon HT).", True
    elif dernier_chiffre == "1":
        return "CGU", f"🛑 Code Fiscal '{suffixe}' (CGU - Non assujetti TVA) : Paiement STRICTEMENT EN HORS TAXES (HT) + Vérifier BRS 5 %.", True
    return "A_VERIFIER", f"⚠️ Code Fiscal '{suffixe}' : Vérifier statut TVA avant paiement TTC.", True

def sugestion_compte_syscohada(libelle, type_op="Achat"):
    lib = str(libelle).lower()
    if type_op == "Achat":
        if any(k in lib for k in ["senelec", "sodeci", "cie", "sen'eau", "eau", "electricite", "électricité"]): return "605100", "Eau et Électricité"
        elif any(k in lib for k in ["sonatel", "orange", "free", "expresso", "mtn", "moov", "internet", "telephone"]): return "628100", "Télécommunications"
        elif any(k in lib for k in ["carburant", "total", "shell", "vivo", "ola", "essence", "gasoil"]): return "604200", "Carburant / Fournitures"
        elif any(k in lib for k in ["loyer", "bail", "location"]): return "622200", "Locations"
        elif any(k in lib for k in ["honoraire", "avocat", "notaire", "audit", "conseil", "consultant"]): return "632400", "Honoraires"
        elif any(k in lib for k in ["assurance", "wafa", "axa", "allianz", "sunu", "salama", "nsia"]): return "625100", "Primes d'assurances"
        return "601000", "Achats de marchandises / prestations"
    return "701000", "Ventes de marchandises / prestations"

def generer_pdf_attestation_precompte(nettoyer_texte_pdf, ent_nom, ent_ninea, four_nom, four_ninea, num_fact, dt_fact, mnt_ht, mnt_tva, periode_decl):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, nettoyer_texte_pdf("ATTESTATION DE PRECOMPTE DE LA TVA (100 %)"), ln=True, align="C")
    pdf.set_font("Helvetica", "I", 9.5)
    pdf.cell(0, 6, nettoyer_texte_pdf("Code General des Impots (CGI) - Retenue de TVA reversee au Tresor Public (DGID)"), ln=True, align="C")
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.cell(0, 7, nettoyer_texte_pdf(f"Entreprise Collectrice : {ent_nom} (NINEA : {ent_ninea or 'En cours'})"), ln=True)
    pdf.cell(0, 7, nettoyer_texte_pdf(f"Fournisseur Precompte : {four_nom} (NINEA : {four_ninea or 'Non communique'})"), ln=True)
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 10)
    mention = f"Certifie avoir retenu a la source la somme de {mnt_tva:,.0f} FCFA de TVA (18 %) sur la facture N.o {num_fact} du {dt_fact} (Periode {periode_decl}) et regle uniquement le montant Hors Taxes de {mnt_ht:,.0f} FCFA.".replace(",", " ")
    pdf.multi_cell(0, 6, nettoyer_texte_pdf(mention))
    pdf.ln(10)
    pdf.cell(0, 6, nettoyer_texte_pdf(f"Fait le {datetime.now().strftime('%d/%m/%Y')} - Cachet & Signature"), ln=True)
    return bytes(pdf.output())

def afficher(ctx):
    pays_actif = ctx["pays_actif"]
    dos = ctx["dos"]
    lire_plusieurs_fichiers = ctx["lire_plusieurs_fichiers"]
    trouver_index_colonne = ctx["trouver_index_colonne"]
    nettoyer_montant = ctx["nettoyer_montant"]
    extraire_solde_automatique = ctx["extraire_solde_automatique"]
    normaliser_num_facture = ctx["normaliser_num_facture"]
    convertir_date_propre = ctx["convertir_date_propre"]
    nettoyer_texte_pdf = ctx["nettoyer_texte_pdf"]
    enregistrer_operation_comptable = ctx["enregistrer_operation_comptable"]
    creer_titre_ouvert = ctx["creer_titre_ouvert"]

    sp2_1, sp2_2, sp2_3, sp2_4 = st.tabs([
        "📸 2.1 Saisie & OCR Intelligent (Précompte NINEA)",
        "📄 2.2 Facturation Clients & Devis PDF",
        "🤝 2.3 Audit & Rapprochement Tiers (Modèle DAF)",
        "🏗️ 2.4 Immobilisations & Amortissements"
    ])

    with sp2_1:
        st.subheader("📸 Traitement Universel de Factures (Achat, Vente, Caisse) & Contrôle Fiscal NINEA")
        col_ocr1, col_ocr2 = st.columns(2)
        with col_ocr1:
            type_piece = st.selectbox("Nature de l'opération :", [
                "🛒 Facture d'Achat / Fournisseur (Journal AC -> 401 + Titre Ouvert)",
                "💰 Facture de Vente / Client (Journal VE -> 411 + Titre Ouvert)",
                "💵 Pièce de Caisse / Reçu Espèces (Journal CA -> 57100)"
            ])
            fichier_scan = st.file_uploader("Importer la pièce (PDF, Photo JPG/PNG, Excel/CSV)", type=["pdf", "jpg", "jpeg", "png", "xlsx", "csv"], key="scan_piece")

        texte_extrait, montant_ttc_detecte, date_detectee, num_piece_detecte, ninea_detecte = "", 0.0, datetime.now().strftime("%d/%m/%Y"), "FAC-001", ""
        if fichier_scan:
            ctx["controler_et_assainir_fichier"](fichier_scan) if "controler_et_assainir_fichier" in ctx else None
            if fichier_scan.name.lower().endswith('.pdf'):
                with pdfplumber.open(fichier_scan) as pdf:
                    for p in pdf.pages:
                        t = p.extract_text()
                        if t: texte_extrait += t + "\n"
            m_dates = re.findall(r'\b(\d{2}[/-]\d{2}[/-]\d{4})\b', texte_extrait)
            if m_dates: date_detectee = m_dates[0]
            m_nums = re.findall(r'(?:facture|fac|n°|no|ref)[\s:.-]*([A-Z0-9/-]{3,15})', texte_extrait, re.IGNORECASE)
            if m_nums: num_piece_detecte = m_nums[0]
            m_ninea = re.findall(r'\b\d{7,9}\s*[0-2][A-Z][1-3]\b', texte_extrait, re.IGNORECASE)
            if m_ninea: ninea_detecte = m_ninea[0].upper()
            tous_mnts = re.findall(r'\b\d{1,3}(?:[\s\xa0.,]\d{3})+(?:[.,]\d{2})?\b', texte_extrait)
            valeurs_num = [nettoyer_montant(x) for x in tous_mnts if nettoyer_montant(x) > 100]
            if valeurs_num: montant_ttc_detecte = max(valeurs_num)
        with col_ocr2:
            c_date_p = st.text_input("Date de la pièce :", value=date_detectee)
            c_num_p = st.text_input("N° Pièce / Facture :", value=num_piece_detecte)
            c_tiers_p = st.text_input("Nom du Fournisseur / Client :", value="Senelec / Fournisseur")
            ech_jours = st.number_input("Délai de règlement (jours) :", min_value=0, max_value=180, value=30)

            sens_ia = "Achat" if "Achat" in type_piece or "Caisse" in type_piece else "Vente"
            cpt_sugg, lib_cpt_sugg = sugestion_compte_syscohada(c_tiers_p, sens_ia)
            cpt_imput = st.text_input(f"Compte SYSCOHADA suggéré ({lib_cpt_sugg}) :", value=cpt_sugg)

            c_ttc_p = st.number_input("Montant Total Facture (TTC ou Brut FCFA) :", min_value=0.0, value=float(montant_ttc_detecte), step=1000.0)
            avec_tva = st.checkbox("Facture comportant de la TVA (18 %)", value=True)
            ht_calc = round(c_ttc_p / 1.18, 0) if avec_tva else c_ttc_p
            tva_calc = (c_ttc_p - ht_calc) if avec_tva else 0.0

            precompte_tva, ninea_four = False, ""
            if "Achat" in type_piece:
                ninea_four = st.text_input("NINEA / Code Fiscal du Fournisseur (ex: 008452190 2G3 ou 2G1) :", value=ninea_detecte)
                statut_fisc, msg_fisc, sugg_precompte = analyser_ninea_fournisseur(ninea_four)
                if statut_fisc == "REEL_NORMAL": st.success(msg_fisc)
                elif statut_fisc == "REEL_SIMPLIFIE": st.warning(msg_fisc)
                else: st.error(msg_fisc)
                precompte_tva = st.checkbox("🔒 Fournisseur à précompter (Payer en HT et retenir 100 % TVA DGID)", value=sugg_precompte and avec_tva)

            net_a_payer_tiers = ht_calc if precompte_tva else c_ttc_p
            st.info(f"💡 **HT :** {ht_calc:,.0f} FCFA | **TVA :** {tva_calc:,.0f} FCFA | **Net à Payer :** {net_a_payer_tiers:,.0f} FCFA".replace(",", " "))

        b_val_ocr, b_att_ocr = st.columns(2)
        with b_val_ocr:
            if st.button("✅ Comptabiliser & Ouvrir Titre (Comptes Courants)", type="primary", key="btn_val_ocr_v2"):
                if "Achat" in type_piece:
                    lignes = [{"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": cpt_imput, "Libelle": f"Achat {c_tiers_p} - {c_num_p}", "Debit": ht_calc, "Credit": 0.0}]
                    if tva_calc > 0 and not precompte_tva:
                        lignes.append({"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": "445200", "Libelle": f"TVA déductible {c_tiers_p}", "Debit": tva_calc, "Credit": 0.0})
                    if precompte_tva and tva_calc > 0:
                        lignes.append({"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": "444100", "Libelle": f"TVA précomptée DGID ({c_tiers_p})", "Debit": 0.0, "Credit": tva_calc})
                    lignes.append({"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": "401000", "Libelle": f"Fournisseur {c_tiers_p} - {c_num_p}", "Debit": 0.0, "Credit": net_a_payer_tiers})
                    enregistrer_operation_comptable(lignes, "À payer (Fournisseur 401)")
                    creer_titre_ouvert("Fournisseur (401)", c_num_p, c_tiers_p, c_date_p, ech_jours, net_a_payer_tiers, 0.0)
                    st.success(f"✅ Facture d'achat comptabilisée ({net_a_payer_tiers:,.0f} FCFA à payer) !".replace(",", " "))
                elif "Vente" in type_piece:
                    lignes = [
                        {"Date": c_date_p, "Journal": "VE", "Piece": c_num_p, "Compte": "411000", "Libelle": f"Client {c_tiers_p} - {c_num_p}", "Debit": c_ttc_p, "Credit": 0.0},
                        {"Date": c_date_p, "Journal": "VE", "Piece": c_num_p, "Compte": cpt_imput, "Libelle": f"Vente {c_tiers_p} - {c_num_p}", "Debit": 0.0, "Credit": ht_calc},
                    ]
                    if tva_calc > 0:
                        lignes.append({"Date": c_date_p, "Journal": "VE", "Piece": c_num_p, "Compte": "443100", "Libelle": f"TVA collectée {c_tiers_p}", "Debit": 0.0, "Credit": tva_calc})
                    enregistrer_operation_comptable(lignes, "À encaisser (Client 411)")
                    creer_titre_ouvert("Client (411)", c_num_p, c_tiers_p, c_date_p, ech_jours, c_ttc_p, 0.0)
                    st.success(f"✅ Facture de vente comptabilisée ({c_ttc_p:,.0f} FCFA à recouvrer) !".replace(",", " "))
                else:
                    lignes = [
                        {"Date": c_date_p, "Journal": "CA", "Piece": c_num_p, "Compte": cpt_imput, "Libelle": f"Dépense caisse : {c_tiers_p}", "Debit": ht_calc, "Credit": 0.0},
                        {"Date": c_date_p, "Journal": "CA", "Piece": c_num_p, "Compte": "57100", "Libelle": f"Règlement espèces {c_tiers_p}", "Debit": 0.0, "Credit": c_ttc_p},
                    ]
                    if tva_calc > 0:
                        lignes.insert(1, {"Date": c_date_p, "Journal": "CA", "Piece": c_num_p, "Compte": "445400", "Libelle": f"TVA caisse {c_tiers_p}", "Debit": tva_calc, "Credit": 0.0})
                    enregistrer_operation_comptable(lignes, "57100 - Caisse Principale Espèces")
                    st.success("✅ Pièce de caisse comptabilisée !")

        with b_att_ocr:
            if "Achat" in type_piece and precompte_tva and tva_calc > 0:
                pdf_att = generer_pdf_attestation_precompte(nettoyer_texte_pdf, dos["raison_sociale"], dos["identifiant_fiscal"], c_tiers_p, ninea_four, c_num_p, c_date_p, ht_calc, tva_calc, datetime.now().strftime("%m/%Y"))
                st.download_button("📄 Télécharger Attestation Précompte TVA (PDF)", data=pdf_att, file_name=f"Attestation_Precompte_{c_num_p}.pdf", mime="application/pdf")

    with sp2_2:
        st.subheader(f"📄 Émission de Factures & Devis Officiels (PDF) — {pays_actif}")
        f1, f2 = st.columns(2)
        with f1:
            em_nom = st.text_input("Émetteur", value=dos["raison_sociale"], key="em_n2")
            em_fisc = st.text_input("NINEA / NCC Émetteur", value=dos["identifiant_fiscal"] or "NINEA : 009876543 2G3", key="em_f2")
        with f2:
            cl_nom = st.text_input("Client", value="CLIENT ENTREPRISE SA", key="cl_n2")
            num_fact_em = st.text_input("N° Facture", value=f"FA-{datetime.now().strftime('%Y')}-001", key="nf_em2")
            date_fact_em = st.text_input("Date", value=datetime.now().strftime("%d/%m/%Y"), key="df_em2")
            ech_fact_em = st.number_input("Échéance (jours)", min_value=0, max_value=180, value=30, key="ech_em2")

        if "lignes_facture_em" not in st.session_state:
            st.session_state["lignes_facture_em"] = [{"Désignation": "Prestation de services / Travaux", "Quantité": 1.0, "Prix Unitaire HT": 500000.0}]
        df_lignes_edit = st.data_editor(pd.DataFrame(st.session_state["lignes_facture_em"]), num_rows="dynamic", use_container_width=True, key="ed_fact2")
        tva_fact_em = st.checkbox("Appliquer la TVA (18 %)", value=True, key="tva_em2")

        total_ht_em = (df_lignes_edit["Quantité"].fillna(0) * df_lignes_edit["Prix Unitaire HT"].fillna(0)).sum()
        total_tva_em = round(total_ht_em * 0.18, 0) if tva_fact_em else 0.0
        total_ttc_em = total_ht_em + total_tva_em
        st.metric("NET À PAYER (TTC)", f"{total_ttc_em:,.0f} FCFA".replace(",", " "))

        if st.button("📒 Comptabiliser & Ouvrir Créance Client (VE)", type="primary", key="btn_compta_ve2"):
            ecritures_vente = [
                {"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "411000", "Libelle": f"Facture client {cl_nom} - {num_fact_em}", "Debit": total_ttc_em, "Credit": 0.0},
                {"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "701000", "Libelle": f"Vente {cl_nom} - {num_fact_em}", "Debit": 0.0, "Credit": total_ht_em},
            ]
            if total_tva_em > 0:
                ecritures_vente.append({"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "443100", "Libelle": f"TVA collectée {cl_nom}", "Debit": 0.0, "Credit": total_tva_em})
            enregistrer_operation_comptable(ecritures_vente, "À encaisser (Client 411)")
            creer_titre_ouvert("Client (411)", num_fact_em, cl_nom, date_fact_em, ech_fact_em, total_ttc_em, 0.0)
            st.success(f"✅ Facture {num_fact_em} comptabilisée et ajoutée aux Créances Clients !")

    with sp2_4:
        st.subheader("🏗️ Immobilisations & Dotations aux Amortissements (SYSCOHADA)")
        im1, im2 = st.columns(2)
        with im1:
            lib_immo = st.text_input("Désignation", value="Matériel & Outillage", key="lib_im2")
            val_acq = st.number_input("Valeur d'acquisition HT (FCFA) :", min_value=0.0, value=12000000.0, step=500000.0, key="val_im2")
            duree_ans = st.number_input("Durée (années) :", min_value=1, max_value=50, value=5, key="dur_im2")
        with im2:
            nb_jours_prorata = st.number_input("Jours d'utilisation (base 360 j) :", min_value=1, max_value=360, value=360, key="pror_im2")
            date_inv = st.text_input("Date d'inventaire", value=f"31/12/{dos['exercice']}", key="dt_inv2")
            dotation_annuelle = round((val_acq / duree_ans) * (nb_jours_prorata / 360.0), 0)
            st.metric("Dotation annuelle", f"{dotation_annuelle:,.0f} FCFA".replace(",", " "))

        if st.button("✅ Comptabiliser Dotation (681 / 28)", type="primary", key="btn_dot_immo2"):
            enregistrer_operation_comptable([
                {"Date": date_inv, "Journal": "OD", "Piece": "AMORT-INV", "Compte": "681300", "Libelle": f"Dotation amortissement : {lib_immo}", "Debit": dotation_annuelle, "Credit": 0.0},
                {"Date": date_inv, "Journal": "OD", "Piece": "AMORT-INV", "Compte": "284000", "Libelle": f"Amortissement cumulé : {lib_immo}", "Debit": 0.0, "Credit": dotation_annuelle},
            ], "Dotation Amortissement")
            st.success("✅ Écriture d'amortissement injectée dans le Journal Central !")

    with sp2_3:
        st.subheader("🤝 État de Rapprochement & Audit Exhaustif de Compte Tiers (Modèle DAF)")
        st.caption("Filtre automatiquement le compte Tiers (ex: A410000), isole les avoirs neutralisés et génère l'état Excel avec formules dynamiques (=SUM) et preuve = 0 FCFA.")

        id1, id2, id3 = st.columns(3)
        with id1:
            nom_entreprise = st.text_input("Nom de votre Entreprise", value=dos["raison_sociale"], key="t_ent2")
            s_erp_manuel = st.number_input("1. Solde réel dans notre comptabilité (0 = auto)", value=0.0, step=10000.0, format="%.0f", key="t_serp2")
        with id2:
            nom_partenaire = st.text_input("Nom du Tiers / Partenaire", value="CVL", key="t_part2")
            s_tiers_manuel = st.number_input("7. Solde réel sur le relevé du tiers (0 = auto)", value=0.0, step=10000.0, format="%.0f", key="t_stiers2")
        with id3:
            date_arrete_tiers = st.text_input("Date d'arrêté du rapprochement", value=datetime.now().strftime("%d/%m/%Y"), key="t_dt2")

        t1, t2 = st.columns(2)
        with t1:
            f_ext_list = st.file_uploader("2A. Relevé(s) du Tiers (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv", "txt"], accept_multiple_files=True, key="t_ext2")
        with t2:
            f_int_list = st.file_uploader("2B. Grand(s) Livre(s) de votre ERP (Excel, CSV, PDF)", type=["xlsx", "xls", "csv", "pdf", "txt"], accept_multiple_files=True, key="t_int2")

        if f_ext_list and f_int_list:
            df_ext = lire_plusieurs_fichiers(f_ext_list)
            df_int = lire_plusieurs_fichiers(f_int_list)

            if not df_ext.empty and not df_int.empty:
                tc1, tc2 = st.columns(2)
                with tc1:
                    ce = list(df_ext.columns)
                    e_date = st.selectbox("Date (Tiers)", ce, index=trouver_index_colonne(ce, ['accounting date', 'date'], 0), key="ed2")
                    e_num = st.selectbox("N° Facture / Num. Doc (Tiers)", ce, index=trouver_index_colonne(ce, ['n° facture', 'num. doc', 'invoice number', 'facture', 'document'], 1), key="en2")
                    e_lib = st.selectbox("Document / Libellé (Tiers)", ce, index=trouver_index_colonne(ce, ['transaction', 'line memo', 'memo', 'libellé', 'libelle', 'document'], 2), key="el2")
                    e_deb = st.selectbox("Débit (Tiers)", ce, index=trouver_index_colonne(ce, ['debit amount', 'ledger debit', 'débit', 'debit'], 3), key="edeb2")
                    e_cred = st.selectbox("Crédit (Tiers)", ce, index=trouver_index_colonne(ce, ['credit amount', 'ledger credit', 'crédit', 'credit'], 4), key="ecr2")
                with tc2:
                    ci = list(df_int.columns)
                    i_date = st.selectbox("Date (Notre ERP)", ci, index=trouver_index_colonne(ci, ['date', 'accounting date'], 0), key="id2")
                    i_num = st.selectbox("N° Facture / Référence (Notre ERP)", ci, index=trouver_index_colonne(ci, ['num. doc', 'n° facture', 'facture', 'document'], 2), key="in2")
                    i_lib = st.selectbox("Libellé / Transaction (Notre ERP)", ci, index=trouver_index_colonne(ci, ['document', 'transaction', 'libellé', 'libelle'], 1), key="il2")
                    i_deb = st.selectbox("Débit (Notre ERP)", ci, index=trouver_index_colonne(ci, ['débit', 'debit', 'debit amount'], 6), key="ideb2")
                    i_cred = st.selectbox("Crédit (Notre ERP)", ci, index=trouver_index_colonne(ci, ['crédit', 'credit', 'credit amount'], 7), key="icr2")

                cols_cpt_ext = [c for c in ce if any(k in str(c).lower() for k in ['account', 'compte', 'ledger'])]
                filtre_ext_actif = False
                compte_ext_choisi = "Tous"
                if cols_cpt_ext:
                    idx_ce = trouver_index_colonne(cols_cpt_ext, ['account', 'ledger account', 'compte'], 0) + 1
                    col_cpt_ext = st.selectbox("Filtrer sur un compte précis côté Tiers (auto-détecté) :", ["Ne pas filtrer"] + cols_cpt_ext, index=min(idx_ce, len(cols_cpt_ext)), key="f_ce2")
                    if col_cpt_ext != "Ne pas filtrer":
                        vals_ext = ["Tous les comptes"] + sorted(df_ext[col_cpt_ext].dropna().astype(str).unique().tolist())
                        idx_vc = trouver_index_colonne(vals_ext, ['a41000', '41110000', '411', 'trade debtors', 'clients'], 1)
                        compte_ext_choisi = st.selectbox("Sélectionnez le compte Tiers :", vals_ext, index=idx_vc, key="v_ce2")
                        if compte_ext_choisi != "Tous les comptes":
                            filtre_ext_actif = True

                regrouper_factures = st.checkbox("✅ Regrouper automatiquement les lignes éclatées par N° de Facture (HT + TVA)", value=True, key="reg_f2")
                if st.button("🔍 Générer le Rapprochement Tiers (Excel Modèle DAF)", type="primary", key="btn_t2"):
                    df_ext_work = df_ext[df_ext[col_cpt_ext].astype(str) == compte_ext_choisi].copy() if filtre_ext_actif else df_ext.copy()
                    solde_av_tiers = s_tiers_manuel if s_tiers_manuel != 0 else extraire_solde_automatique(df_ext_work, e_deb, e_cred)[0]
                    solde_av_erp = s_erp_manuel if s_erp_manuel != 0 else extraire_solde_automatique(df_int, i_deb, i_cred)[0]

                    df_ext_mouv = df_ext_work[~df_ext_work.astype(str).apply(lambda r: r.str.contains('Solde final|Total', case=False, na=False)).any(axis=1)].copy()
                    ext_rows = []
                    for _, r in df_ext_mouv.iterrows():
                        d_str = convertir_date_propre(r[e_date])
                        deb, cred = nettoyer_montant(r[e_deb]), nettoyer_montant(r[e_cred])
                        if deb == 0 and cred == 0: continue
                        num_f = normaliser_num_facture(r[e_num], d_str) or normaliser_num_facture(r[e_lib], d_str)
                        ext_rows.append({'Date': d_str, 'Num_Facture': num_f, 'Libellé': str(r[e_lib]), 'Débit_Tiers': deb, 'Crédit_Tiers': cred})
                    df_ext_n = pd.DataFrame(ext_rows)

                    df_int_mouv = df_int[~df_int.astype(str).apply(lambda r: r.str.contains('Solde final|Total', case=False, na=False)).any(axis=1)].copy()
                    int_rows = []
                    for _, r in df_int_mouv.iterrows():
                        d_str = convertir_date_propre(r[i_date])
                        deb, cred = nettoyer_montant(r[i_deb]), nettoyer_montant(r[i_cred])
                        if deb == 0 and cred == 0: continue
                        num_f = normaliser_num_facture(r[i_num], d_str) or normaliser_num_facture(r[i_lib], d_str)
                        int_rows.append({'Date': d_str, 'Num_Facture': num_f, 'Libellé': str(r[i_lib]), 'Débit_ERP': deb, 'Crédit_ERP': cred})
                    df_int_n = pd.DataFrame(int_rows)

                    pattern_fact = r'^\d{2}/\d{5,7}$'
                    ext_fact = df_ext_n[df_ext_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()
                    int_fact = df_int_n[df_int_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()

                    ext_grp = ext_fact.groupby('Num_Facture', as_index=False).agg({'Date': 'first', 'Libellé': lambda x: ' + '.join(sorted(set(x))), 'Débit_Tiers': 'sum', 'Crédit_Tiers': 'sum'}) if (regrouper_factures and not ext_fact.empty) else ext_fact.copy()
                    ext_grp['Net_Tiers'] = ext_grp['Débit_Tiers'] - ext_grp['Crédit_Tiers'] if not ext_grp.empty else 0.0
                    int_grp = int_fact.groupby('Num_Facture', as_index=False).agg({'Date': 'first', 'Libellé': lambda x: ' + '.join(sorted(set(x))), 'Débit_ERP': 'sum', 'Crédit_ERP': 'sum'}) if (regrouper_factures and not int_fact.empty) else int_fact.copy()
                    int_grp['Net_ERP'] = int_grp['Crédit_ERP'] - int_grp['Débit_ERP'] if not int_grp.empty else 0.0

                    comp_fact = pd.merge(int_grp, ext_grp, on='Num_Facture', how='outer', suffixes=('_ERP', '_Tiers')).fillna(0)
                    comp_fact['Écart (ERP - Tiers)'] = comp_fact['Net_ERP'] - comp_fact['Net_Tiers']
                    comp_fact['Commentaire Explication'] = comp_fact.apply(lambda r: "Concordance parfaite (Ecart = 0)" if abs(r['Écart (ERP - Tiers)']) < 1 else (f"Facture chez {nom_entreprise} absente chez {nom_partenaire}" if abs(r['Net_Tiers']) < 1 else (f"Facture {nom_partenaire} non saisie chez {nom_entreprise}" if abs(r['Net_ERP']) < 1 else f"Ecart valorisation : {r['Écart (ERP - Tiers)']:,.0f} FCFA")), axis=1)

                    ok_df = comp_fact[comp_fact['Écart (ERP - Tiers)'].abs() < 1].copy()
                    anom_actives = comp_fact[comp_fact['Écart (ERP - Tiers)'].abs() >= 1].copy()
                    anom_neutralisees = pd.DataFrame(columns=comp_fact.columns)
                    if not anom_actives.empty:
                        anom_actives['_abs'] = anom_actives['Écart (ERP - Tiers)'].abs().round(0)
                        grp_a = anom_actives.groupby('_abs')['Écart (ERP - Tiers)'].agg(['count', 'sum'])
                        neutres = grp_a[(grp_a['count'] >= 2) & (grp_a['sum'].abs() < 1)].index.tolist()
                        if neutres:
                            anom_neutralisees = anom_actives[anom_actives['_abs'].isin(neutres)].drop(columns=['_abs'])
                            anom_actives = anom_actives[~anom_actives['_abs'].isin(neutres)].drop(columns=['_abs'])
                        else:
                            anom_actives = anom_actives.drop(columns=['_abs'])

                    fact_erp_seul = anom_actives[anom_actives['Net_Tiers'].abs() < 1]['Net_ERP'].sum() if not anom_actives.empty else 0.0
                    fact_tiers_seul = anom_actives[anom_actives['Net_ERP'].abs() < 1]['Net_Tiers'].sum() if not anom_actives.empty else 0.0
                    ecarts_prix = anom_actives[(anom_actives['Net_ERP'].abs() >= 1) & (anom_actives['Net_Tiers'].abs() >= 1)]['Écart (ERP - Tiers)'].sum() if not anom_actives.empty else 0.0
                    solde_oppose_tiers = -solde_av_tiers
                    ecart_reg_complet = (solde_av_erp - solde_oppose_tiers) - (fact_erp_seul - fact_tiers_seul + ecarts_prix)
                    solde_reconcilie_calc = solde_av_erp - fact_erp_seul + fact_tiers_seul - ecarts_prix - ecart_reg_complet
                    preuve_finale = solde_reconcilie_calc - solde_oppose_tiers

                    synthese_rows = [
                        {"Rubrique": f"1. Solde {nom_entreprise} (Comptabilité)", "Montant": solde_av_erp},
                        {"Rubrique": f"2. Mouvements (débit) figurant en comptabilité mais pas sur le relevé {nom_partenaire}", "Montant": fact_erp_seul},
                        {"Rubrique": f"3. Mouvements (crédit) figurant en comptabilité mais pas sur le relevé {nom_partenaire}", "Montant": fact_tiers_seul},
                        {"Rubrique": f"4. Mouvements (débit) figurant sur le relevé {nom_partenaire} mais pas sur la comptabilité", "Montant": -ecarts_prix},
                        {"Rubrique": f"5. Mouvements (crédit) figurant sur le relevé {nom_partenaire} mais pas sur la comptabilité", "Montant": -ecart_reg_complet},
                        {"Rubrique": "Solde rapproché (1-2+3-4+5)", "Montant": solde_reconcilie_calc},
                        {"Rubrique": f"Solde sur le relevé {nom_partenaire}", "Montant": solde_oppose_tiers},
                        {"Rubrique": "Différence (6-7)", "Montant": preuve_finale}
                    ]
                    st.dataframe(pd.DataFrame(synthese_rows), use_container_width=True)

                    buf_tiers = io.BytesIO()
                    with pd.ExcelWriter(buf_tiers, engine='openpyxl') as writer:
                        ws = writer.book.create_sheet(title='1_Rapprochement_DAF')
                        if 'Sheet' in writer.book.sheetnames: del writer.book['Sheet']
                        fill_h = PatternFill(start_color="8EA9DB", end_color="8EA9DB", fill_type="solid")
                        fill_g = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
                        thin, med = Side(border_style="thin", color="000000"), Side(border_style="medium", color="000000")
                        b_thin, b_med = Border(left=thin, right=thin, top=thin, bottom=thin), Border(left=med, right=med, top=med, bottom=med)
                        fmt_x = '#,##0 "FCFA"'
                        ws.merge_cells("A1:D1")
                        ws["A1"] = "RAPPROCHEMENT DE COMPTE TIERS"
                        ws["A1"].font = Font(name="Calibri", size=13, bold=True)
                        ws["A1"].alignment = Alignment(horizontal="center")
                        for ri in range(1, 5):
                            for ci in range(1, 5): ws.cell(ri, ci).fill = fill_h
                        ws["A3"], ws["A4"], ws["D4"] = f"Entité : {nom_entreprise}", f"Tiers : {nom_partenaire}", str(date_arrete_tiers)
                        ws.append(["", "", "", ""])
                        ws.append([f"1. Solde {nom_entreprise} (Comptabilité)", "", "", round(float(solde_av_erp), 2)])
                        rs1 = ws.max_row
                        ws.cell(rs1, 1).font, ws.cell(rs1, 4).font, ws.cell(rs1, 4).number_format, ws.cell(rs1, 4).border = Font(bold=True), Font(bold=True), fmt_x, b_med

                        def _rub_t(tit, df_s, cdt, cdoc, clib, cmnt, sgn=1.0):
                            ws.append([tit, "", "", ""])
                            ws.cell(ws.max_row, 1).font = Font(bold=True)
                            ws.append(["Date", "N° Document", "Fournisseur / Observations", "Montant (FCFA)"])
                            sr = ws.max_row + 1
                            if df_s.empty:
                                ws.append(["", "", "Aucune instance", 0.0])
                            else:
                                for _, rw in df_s.iterrows():
                                    ws.append([str(rw[cdt]), str(rw[cdoc]), str(rw[clib]), round(float(rw[cmnt]) * sgn, 2)])
                                    ws.cell(ws.max_row, 4).number_format = fmt_x
                            er = ws.max_row
                            ws.append(["", "", "", f"=SUM(D{sr}:D{er})"])
                            rt = ws.max_row
                            ws.cell(rt, 4).font, ws.cell(rt, 4).number_format, ws.cell(rt, 4).border = Font(bold=True), fmt_x, b_thin
                            ws.append(["", "", "", ""])
                            return rt

                        rr2 = _rub_t(f"2. Mouvements (débit) figurant en comptabilité mais pas sur le relevé {nom_partenaire}", anom_actives[anom_actives['Net_Tiers'].abs() < 1] if not anom_actives.empty else pd.DataFrame(), 'Date_ERP', 'Num_Facture', 'Libellé_ERP', 'Écart (ERP - Tiers)', 1.0)
                        rr3 = _rub_t(f"3. Mouvements (crédit) figurant en comptabilité mais pas sur le relevé {nom_partenaire}", anom_actives[anom_actives['Net_ERP'].abs() < 1] if not anom_actives.empty else pd.DataFrame(), 'Date_Tiers', 'Num_Facture', 'Libellé_Tiers', 'Écart (ERP - Tiers)', -1.0)
                        rr4 = _rub_t(f"4. Mouvements (débit) figurant sur le relevé {nom_partenaire} mais pas sur la comptabilité", anom_actives[(anom_actives['Net_ERP'].abs() >= 1) & (anom_actives['Net_Tiers'].abs() >= 1)] if not anom_actives.empty else pd.DataFrame(), 'Date_ERP', 'Num_Facture', 'Commentaire Explication', 'Écart (ERP - Tiers)', 1.0)

                        ws.append([f"5. Mouvements (crédit) figurant sur le relevé {nom_partenaire} mais pas sur la comptabilité", "", "", ""])
                        ws.cell(ws.max_row, 1).font = Font(bold=True)
                        ws.append(["Date", "N° Document", "Fournisseur / Observations", "Montant (FCFA)"])
                        ws.append([str(date_arrete_tiers), "REG-NET", "Solde net règlements & mouvements hors factures", round(float(ecart_reg_complet), 2)])
                        rr5_l = ws.max_row
                        ws.cell(rr5_l, 4).number_format = fmt_x
                        ws.append(["", "", "", f"=SUM(D{rr5_l}:D{rr5_l})"])
                        rr5 = ws.max_row
                        ws.cell(rr5, 4).font, ws.cell(rr5, 4).number_format, ws.cell(rr5, 4).border = Font(bold=True), fmt_x, b_thin
                        ws.append(["", "", "", ""])

                        ws.append(["Solde rapproché (1-2+3-4+5)", "", "", f"=D{rs1}-D{rr2}+D{rr3}-D{rr4}-D{rr5}"])
                        rs6 = ws.max_row
                        ws.cell(rs6, 1).font, ws.cell(rs6, 4).font, ws.cell(rs6, 4).number_format, ws.cell(rs6, 4).border = Font(bold=True), Font(bold=True), fmt_x, b_thin
                        ws.append([f"Solde sur le relevé {nom_partenaire}", "", "", round(float(solde_oppose_tiers), 2)])
                        rs7 = ws.max_row
                        ws.cell(rs7, 1).font, ws.cell(rs7, 4).font, ws.cell(rs7, 4).fill, ws.cell(rs7, 4).number_format, ws.cell(rs7, 4).border = Font(bold=True), Font(bold=True), fill_g, fmt_x, b_thin
                        ws.append(["Différence (6-7)", "", "", f"=ROUND(D{rs6}-D{rs7}, 0)"])
                        rs8 = ws.max_row
                        ws.cell(rs8, 1).font, ws.cell(rs8, 4).font, ws.cell(rs8, 4).number_format, ws.cell(rs8, 4).border = Font(bold=True), Font(bold=True), fmt_x, b_med

                        ws.column_dimensions['A'].width, ws.column_dimensions['B'].width, ws.column_dimensions['C'].width, ws.column_dimensions['D'].width = 16, 22, 55, 24
                        anom_actives.to_excel(writer, sheet_name='2_Instances_Actives', index=False)
                        ok_df.to_excel(writer, sheet_name='3_Factures_Validees', index=False)
                        if not anom_neutralisees.empty:
                            anom_neutralisees.to_excel(writer, sheet_name='6_Avoirs_Neutralises', index=False)

                    st.download_button("📥 Télécharger Rapprochement Tiers Excel (.xlsx) [Modèle DAF]", data=buf_tiers.getvalue(), file_name=f"Audit_Tiers_{nom_partenaire}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary", key="dl_t_xl2")
