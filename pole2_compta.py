import streamlit as st
import pandas as pd
import io
import re
from datetime import datetime
from fpdf import FPDF
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from PIL import Image

try:
    import pytesseract
except Exception:
    pytesseract = None


def fmt_fcfa(val):
    return f"{val:,.0f} FCFA".replace(",", " ")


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
    detecter_identite_document = ctx["detecter_identite_document"]

    sp2_1, sp2_2, sp2_3, sp2_4 = st.tabs([
        "🧾 2.1 Saisie, OCR Photo/PDF & Précompte TVA",
        "📄 2.2 Facturation Client & PDF",
        "🏗️ 2.3 Immobilisations & Dotations",
        "🤝 2.4 Rapprochement Tiers (Modèle DAF)"
    ])

    with sp2_1:
        st.subheader("🧾 Saisie Comptable Rapide, Scan OCR (PDF / Image) & Contrôle Fiscal NINEA")
        c_ocr1, c_ocr2 = st.columns([2, 3])
        texte_extrait = ""
        with c_ocr1:
            fichier_scan = st.file_uploader(
                "Scanner une facture ou reçu (PDF, JPG, PNG) :",
                type=["pdf", "jpg", "jpeg", "png"],
                key="scan_piece2"
            )
            if fichier_scan is not None:
                if fichier_scan.name.lower().endswith(".pdf"):
                    try:
                        import pdfplumber
                        with pdfplumber.open(fichier_scan) as pdf_f:
                            for p_f in pdf_f.pages:
                                t = p_f.extract_text()
                                if t:
                                    texte_extrait += t + "\n"
                    except Exception:
                        texte_extrait = ""
                elif fichier_scan.name.lower().endswith((".jpg", ".jpeg", ".png")) and pytesseract is not None:
                    try:
                        img_ocr = Image.open(fichier_scan)
                        texte_extrait = pytesseract.image_to_string(img_ocr, lang="fra+eng")
                    except Exception:
                        texte_extrait = ""

                if texte_extrait:
                    detecter_identite_document(texte_extrait, fichier_scan.name)
                    st.text_area("Texte extrait par OCR :", value=texte_extrait[:800], height=130, key="ocr_txt_view")

        with c_ocr2:
            nature_op = st.radio("Type de pièce comptable :", [
                "📥 Facture d'Achat / Frais Fournisseur (Journal AC)",
                "📤 Facture de Vente / Prestation Client (Journal VE)"
            ], horizontal=True)

            s1, s2 = st.columns(2)
            with s1:
                dt_piece = st.text_input("Date de la pièce :", value=datetime.now().strftime("%d/%m/%Y"), key="dt_p2")
                num_piece = st.text_input("N° Facture / Référence :", value="FA-2026-001", key="num_p2")
                tiers_nom = st.text_input("Nom du Fournisseur ou Client :", value="Fournisseur Local", key="tiers_p2")
                ninea_tiers = st.text_input("NINEA / NCC du Tiers (ex: ...3 ou ...1) :", value="", key="ninea_p2")
            with s2:
                mnt_ht = st.number_input("Montant Hors Taxes (HT) :", min_value=0.0, value=100000.0, step=5000.0, key="ht_p2")
                taux_tva = st.selectbox("Taux TVA applicable :", [18.0, 0.0, 10.0], key="tva_p2")
                cpt_charge_prod = st.text_input(
                    "Compte Charge (6xx) ou Produit (70x) :",
                    value="601000" if "Achat" in nature_op else "701000",
                    key="cpt_cp2"
                )
                echeance_j = st.number_input("Délai de règlement (jours) :", min_value=0, max_value=180, value=30, key="ech_p2")

            mnt_tva = round(mnt_ht * (taux_tva / 100.0), 0)
            mnt_ttc = mnt_ht + mnt_tva
            est_precompte = "Achat" in nature_op and ninea_tiers.strip().endswith("1") and mnt_tva > 0

            if est_precompte:
                st.warning(f"⚠️ **PRÉCOMPTE TVA DÉTECTÉ (NINEA finissant par 1 — Régime CGU) :** Le fournisseur doit être payé strictement en HT (**{fmt_fcfa(mnt_ht)}**) et la TVA (**{fmt_fcfa(mnt_tva)}**) est retenue au crédit du compte **444100** pour reversement sur e-Tax.")

            k_s1, k_s2, k_s3 = st.columns(3)
            k_s1.metric("Montant HT", fmt_fcfa(mnt_ht))
            k_s2.metric("TVA Calculée", fmt_fcfa(mnt_tva))
            k_s3.metric("Net à Payer Tiers", fmt_fcfa(mnt_ht if est_precompte else mnt_ttc))

            if st.button("✅ Comptabiliser la Pièce dans le Journal Central", type="primary", key="btn_val_p2"):
                if "Achat" in nature_op:
                    ecritures = [
                        {"Date": dt_piece, "Journal": "AC", "Piece": num_piece, "Compte": cpt_charge_prod, "Libelle": f"Achat {tiers_nom} ({num_piece})", "Debit": mnt_ht, "Credit": 0.0},
                    ]
                    if mnt_tva > 0:
                        ecritures.append({"Date": dt_piece, "Journal": "AC", "Piece": num_piece, "Compte": "445200", "Libelle": f"TVA déductible {tiers_nom}", "Debit": mnt_tva, "Credit": 0.0})
                    if est_precompte:
                        ecritures.append({"Date": dt_piece, "Journal": "AC", "Piece": num_piece, "Compte": "401000", "Libelle": f"Fournisseur {tiers_nom} (Net HT)", "Debit": 0.0, "Credit": mnt_ht})
                        ecritures.append({"Date": dt_piece, "Journal": "AC", "Piece": num_piece, "Compte": "444100", "Libelle": f"TVA précomptée à reverser ({tiers_nom})", "Debit": 0.0, "Credit": mnt_tva})
                        creer_titre_ouvert("Fournisseur (401)", num_piece, tiers_nom, dt_piece, echeance_j, mnt_ht)
                    else:
                        ecritures.append({"Date": dt_piece, "Journal": "AC", "Piece": num_piece, "Compte": "401000", "Libelle": f"Fournisseur {tiers_nom} (TTC)", "Debit": 0.0, "Credit": mnt_ttc})
                        creer_titre_ouvert("Fournisseur (401)", num_piece, tiers_nom, dt_piece, echeance_j, mnt_ttc)
                    enregistrer_operation_comptable(ecritures, "Journal Achats")
                else:
                    ecritures = [
                        {"Date": dt_piece, "Journal": "VE", "Piece": num_piece, "Compte": "411000", "Libelle": f"Client {tiers_nom} ({num_piece})", "Debit": mnt_ttc, "Credit": 0.0},
                        {"Date": dt_piece, "Journal": "VE", "Piece": num_piece, "Compte": cpt_charge_prod, "Libelle": f"Vente / Prestation {tiers_nom}", "Debit": 0.0, "Credit": mnt_ht},
                    ]
                    if mnt_tva > 0:
                        ecritures.append({"Date": dt_piece, "Journal": "VE", "Piece": num_piece, "Compte": "443100", "Libelle": f"TVA facturée {tiers_nom}", "Debit": 0.0, "Credit": mnt_tva})
                    enregistrer_operation_comptable(ecritures, "Journal Ventes")
                    creer_titre_ouvert("Client (411)", num_piece, tiers_nom, dt_piece, echeance_j, mnt_ttc)

                st.success(f"✅ Écriture {num_piece} comptabilisée et ajoutée au suivi des échéances !")

            if est_precompte:
                pdf_pr = FPDF()
                pdf_pr.add_page()
                pdf_pr.set_font("Helvetica", "B", 13)
                pdf_pr.cell(0, 10, nettoyer_texte_pdf("ATTESTATION DE PRECOMPTE DE TVA (CGI SENEGAL)"), ln=True, align="C")
                pdf_pr.ln(6)
                pdf_pr.set_font("Helvetica", "", 10.5)
                corps_pr = (
                    f"Entreprise retenante : {dos['raison_sociale']} (NINEA : {dos.get('identifiant_fiscal') or 'En cours'})\n"
                    f"Fournisseur concerne : {tiers_nom} (NINEA : {ninea_tiers})\n"
                    f"Facture N.o : {num_piece} du {dt_piece}\n"
                    f"Montant Hors Taxes (HT) paye au fournisseur : {fmt_fcfa(mnt_ht)}\n"
                    f"Montant TVA (18%) precomptee et reversee au Tresor Public : {fmt_fcfa(mnt_tva)}\n"
                )
                pdf_pr.multi_cell(0, 7, nettoyer_texte_pdf(corps_pr))
                st.download_button(
                    "📄 Télécharger l'Attestation de Précompte TVA (PDF)",
                    data=bytes(pdf_pr.output()),
                    file_name=f"Attestation_Precompte_{tiers_nom.replace(' ', '_')}.pdf",
                    mime="application/pdf",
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
                    enregistrer_operation_comptable(ec_f, "Journal Ventes")
                    creer_titre_ouvert("Client (411)", num_fact_em, cl_nom, date_fact_em, ech_fact_em, total_ttc_em)
                    st.success(f"✅ Facture {num_fact_em} comptabilisée et envoyée au recouvrement !")

        with b_f2:
            pdf_fa = FPDF()
            pdf_fa.add_page()
            pdf_fa.set_fill_color(15, 37, 55)
            pdf_fa.rect(10, 10, 190, 20, "F")
            pdf_fa.set_xy(14, 14)
            pdf_fa.set_font("Helvetica", "B", 13)
            pdf_fa.set_text_color(255, 255, 255)
            pdf_fa.cell(0, 8, nettoyer_texte_pdf(f"FACTURE N.o {num_fact_em}"), ln=True)
            pdf_fa.ln(8)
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
            enregistrer_operation_comptable([
                {"Date": dt_dot, "Journal": "OD", "Piece": "DOT-AMORT", "Compte": "681300", "Libelle": f"Dotation amortissement {lib_immo}", "Debit": dot_annuelle, "Credit": 0.0},
                {"Date": dt_dot, "Journal": "OD", "Piece": "DOT-AMORT", "Compte": cpt_am, "Libelle": f"Amortissement {lib_immo}", "Debit": 0.0, "Credit": dot_annuelle},
            ], "OD Amortissements")
            st.success(f"✅ Dotation de {fmt_fcfa(dot_annuelle)} enregistrée au débit du 681300 !")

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
