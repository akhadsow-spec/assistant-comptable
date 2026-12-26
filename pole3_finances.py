import streamlit as st
import pandas as pd
import io
from datetime import datetime
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

def afficher(ctx):
    dos = ctx["dos"]
    lire_plusieurs_fichiers = ctx["lire_plusieurs_fichiers"]
    trouver_index_colonne = ctx["trouver_index_colonne"]
    nettoyer_montant = ctx["nettoyer_montant"]
    extraire_solde_automatique = ctx["extraire_solde_automatique"]
    convertir_date_propre = ctx["convertir_date_propre"]
    enregistrer_operation_comptable = ctx["enregistrer_operation_comptable"]

    sp3_1, sp3_2, sp3_3, sp3_4 = st.tabs([
        "💳 3.1 Règlements, Encaissements & Frais Financiers",
        "🏦 3.2 Rapprochement Bancaire Officiel (Modèle DAF)",
        "📊 3.3 Position Multi-Banques & Cautions",
        "📅 3.4 Plan de Trésorerie Prévisionnel (30/60/90j)"
    ])

    with sp3_1:
        st.subheader("💳 Gestion des Comptes Bancaires / Caisses, Règlements & Frais Financiers")
        st.caption("Toute facture saisie en Comptabilité reste en statut Impayé tant qu'un règlement n'est pas enregistré ici sur une Banque ou la Caisse.")

        with st.expander("➕ Ajouter une nouvelle banque ou caisse personnalisée"):
            nb_c1, nb_c2, nb_c3 = st.columns([2, 3, 1])
            with nb_c1:
                new_cpt_bq = st.text_input("Code compte SYSCOHADA :", value="52120", key="new_bq_cpt")
            with nb_c2:
                new_nom_bq = st.text_input("Nom de la Banque / Caisse :", placeholder="Ex: Banque Atlantique / Caisse Chantier 2", key="new_bq_nom")
            with nb_c3:
                st.write("")
                st.write("")
                if st.button("Ajouter", key="btn_add_bq") and new_nom_bq.strip():
                    lib_complet = f"{new_cpt_bq.strip()} - {new_nom_bq.strip()}"
                    if lib_complet not in st.session_state["liste_banques_caisses"]:
                        st.session_state["liste_banques_caisses"].append(lib_complet)
                        st.success(f"✅ '{lib_complet}' ajoutée !")
                        st.rerun()

        r_col1, r_col2 = st.columns(2)
        with r_col1:
            sens_treso = st.radio("Nature du mouvement de trésorerie :", [
                "📥 Encaissement Client (Entrée Banque / Caisse -> Solde 411)",
                "📤 Paiement Fournisseur / Impôt / Charge (Sortie Banque / Caisse -> Solde 401/44)",
                "🏦 Frais Financiers, Agios & Commissions Bancaires (Sortie Banque -> 631 / 674 / 4454)"
            ])
            compte_treso_choisi = st.selectbox("Banque ou Caisse concernée :", st.session_state["liste_banques_caisses"], key="sel_bq_reg")
            dt_reg = st.text_input("Date de l'opération :", value=datetime.now().strftime("%d/%m/%Y"), key="dt_reg_treso")
            ref_reg = st.text_input("Réf. Chèque / Virement / Avis :", value="VIR-001", key="ref_reg_treso")

        with r_col2:
            titres_df = st.session_state["titres_ouverts"]
            titre_selectionne = "Mouvement libre (Hors facture pré-enregistrée)"
            mnt_defaut = 0.0
            tiers_defaut = "Frais tenue de compte / Agios" if "Frais Financiers" in sens_treso else "Client / Fournisseur"

            if "Frais Financiers" not in sens_treso:
                type_filtre_t = "Client (411)" if "Encaissement" in sens_treso else "Fournisseur (401)"
                titres_dispo = titres_df[(titres_df["Type"] == type_filtre_t) & (titres_df["Reste_A_Payer"] > 0)] if not titres_df.empty else pd.DataFrame()
                options_titres = ["Mouvement libre (Hors facture pré-enregistrée)"]
                if not titres_dispo.empty:
                    for idx_t, rt in titres_dispo.iterrows():
                        options_titres.append(f"#{idx_t} | {rt['Piece']} - {rt['Tiers']} (Reste : {rt['Reste_A_Payer']:,.0f} FCFA)".replace(",", " "))
                titre_selectionne = st.selectbox("Rattacher à une facture ouverte :", options_titres, key="sel_titre_prim")
                if titre_selectionne != "Mouvement libre (Hors facture pré-enregistrée)":
                    idx_sel = int(titre_selectionne.split("|")[0].replace("#", "").strip())
                    mnt_defaut = float(titres_df.at[idx_sel, "Reste_A_Payer"])
                    tiers_defaut = str(titres_df.at[idx_sel, "Tiers"])

            tiers_reg = st.text_input("Tiers / Motif bancaire :", value=tiers_defaut, key="tiers_reg_tr")
            mnt_reg = st.number_input("Montant TTC prélevé, payé ou encaissé (FCFA) :", min_value=0.0, value=mnt_defaut, step=5000.0, key="mnt_reg_tr")
            cpt_contrepartie = st.text_input("Compte de contrepartie (411000 / 401000 / 444100) :", value="411000" if "Encaissement" in sens_treso else "401000", key="cpt_cp_tr")

        if st.button("✅ Valider le Mouvement & Mettre à jour la Banque", type="primary", key="btn_val_reg_tr"):
            if mnt_reg <= 0:
                st.warning("Veuillez saisir un montant supérieur à 0 FCFA.")
            else:
                cpt_bq_code = compte_treso_choisi.split(" - ")[0].strip()
                jnl_tr = "CA" if cpt_bq_code.startswith("57") else "BQ"
                if "Encaissement" in sens_treso:
                    ecritures_tr = [
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_bq_code, "Libelle": f"Encaissement {tiers_reg} ({ref_reg})", "Debit": mnt_reg, "Credit": 0.0},
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_contrepartie, "Libelle": f"Règlement client {tiers_reg}", "Debit": 0.0, "Credit": mnt_reg},
                    ]
                elif "Frais Financiers" in sens_treso:
                    ht_frais = round(mnt_reg / 1.17, 0)
                    tob_frais = mnt_reg - ht_frais
                    cpt_frais = "674000" if any(m in tiers_reg.lower() for m in ["agio", "interet", "intérêt", "decouvert"]) else "631000"
                    ecritures_tr = [
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_frais, "Libelle": f"Frais financiers / Commissions ({tiers_reg})", "Debit": ht_frais, "Credit": 0.0},
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": "445400", "Libelle": f"TOB / TVA sur frais bancaires ({tiers_reg})", "Debit": tob_frais, "Credit": 0.0},
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_bq_code, "Libelle": f"Prélèvement bancaire {tiers_reg} ({ref_reg})", "Debit": 0.0, "Credit": mnt_reg},
                    ]
                else:
                    ecritures_tr = [
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_contrepartie, "Libelle": f"Paiement {tiers_reg} ({ref_reg})", "Debit": mnt_reg, "Credit": 0.0},
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_bq_code, "Libelle": f"Règlement {tiers_reg} ({ref_reg})", "Debit": 0.0, "Credit": mnt_reg},
                    ]
                enregistrer_operation_comptable(ecritures_tr, compte_treso_choisi)

                if titre_selectionne != "Mouvement libre (Hors facture pré-enregistrée)":
                    idx_sel = int(titre_selectionne.split("|")[0].replace("#", "").strip())
                    nouv_regle = float(st.session_state["titres_ouverts"].at[idx_sel, "Montant_Regle"]) + mnt_reg
                    tot_ttc_t = float(st.session_state["titres_ouverts"].at[idx_sel, "Montant_TTC"])
                    nouv_reste = max(0.0, tot_ttc_t - nouv_regle)
                    st.session_state["titres_ouverts"].at[idx_sel, "Montant_Regle"] = nouv_regle
                    st.session_state["titres_ouverts"].at[idx_sel, "Reste_A_Payer"] = nouv_reste
                    st.session_state["titres_ouverts"].at[idx_sel, "Statut"] = "🟢 Soldé" if nouv_reste < 1 else "🟠 Partiel"

                st.success(f"✅ Mouvement de {mnt_reg:,.0f} FCFA enregistré sur '{compte_treso_choisi}' !".replace(",", " "))

        st.divider()
        st.subheader("🔍 Consultation des Opérations & Solde par Banque / Caisse")
        bq_consult = st.selectbox("Cliquez sur une Banque ou Caisse pour voir ses mouvements et son solde :", st.session_state["liste_banques_caisses"], key="bq_consult_sel")
        jc_all = st.session_state["journal_central"]
        cpt_bq_c = bq_consult.split(" - ")[0].strip()
        ops_bq = jc_all[jc_all["Compte"].astype(str).str.startswith(cpt_bq_c)] if not jc_all.empty else pd.DataFrame()
        if ops_bq.empty:
            st.info(f"Aucune opération enregistrée sur **{bq_consult}** pour le moment (Solde = 0 FCFA).")
        else:
            tot_entrees = ops_bq["Debit"].sum()
            tot_sorties = ops_bq["Credit"].sum()
            bqm1, bqm2, bqm3 = st.columns(3)
            bqm1.metric("Total Encaissements (Débit)", f"{tot_entrees:,.0f} FCFA".replace(",", " "))
            bqm2.metric("Total Décaissements (Crédit)", f"{tot_sorties:,.0f} FCFA".replace(",", " "))
            bqm3.metric(f"Solde Comptable {bq_consult}", f"{(tot_entrees - tot_sorties):,.0f} FCFA".replace(",", " "))
            st.dataframe(ops_bq, use_container_width=True)

    with sp3_2:
        st.subheader("🏦 État de Rapprochement Bancaire Officiel (Modèle DAF & Formules Excel)")
        id_b1, id_b2, id_b3 = st.columns(3)
        with id_b1:
            nom_soc_bq = st.text_input("Société", value=dos["raison_sociale"], key="bq_soc3")
            s_cp_manuel = st.number_input("1. Solde réel comptabilité (0 = auto)", value=0.0, step=1000.0, format="%.2f", key="s_cp3")
        with id_b2:
            nom_banque_cpt = st.selectbox("Banque / Compte rapproché :", st.session_state["liste_banques_caisses"], key="bq_cpt3")
            s_bq_manuel = st.number_input("7. Solde réel relevé bancaire (0 = auto)", value=0.0, step=1000.0, format="%.2f", key="s_bq3")
        with id_b3:
            date_arr_bq = st.text_input("Date d'arrêté", value=datetime.now().strftime("%Y-%m-%d"), key="bq_dt3")
            tolerance_frais = st.number_input("Tolérance écart arrondi/frais (FCFA)", min_value=0.0, value=1.0, step=10.0, key="bq_tol3")

        col_b, col_c = st.columns(2)
        with col_b:
            fichiers_banque = st.file_uploader("A. Relevé(s) Bancaire(s) du mois (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv", "txt"], accept_multiple_files=True, key="banque3")
        with col_c:
            fichiers_compta = st.file_uploader("B. Export(s) Comptabilité du mois (Excel, CSV, PDF)", type=["xlsx", "xls", "csv", "pdf", "txt"], accept_multiple_files=True, key="compta3")

        if fichiers_banque and fichiers_compta:
            df_banque = lire_plusieurs_fichiers(fichiers_banque)
            df_compta = lire_plusieurs_fichiers(fichiers_compta)
            if not df_banque.empty and not df_compta.empty:
                c1, c2 = st.columns(2)
                with c1:
                    cols_b = list(df_banque.columns)
                    b_date = st.selectbox("Date (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['date'], 0), key="bd3")
                    b_lib = st.selectbox("Libellé (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['libellé', 'libelle', 'opération', 'description'], 1), key="bl3")
                    b_deb = st.selectbox("Débit / Sortie (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['débit', 'debit', 'sortie'], 2), key="bdeb3")
                    b_cred = st.selectbox("Crédit / Entrée (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['crédit', 'credit', 'entrée'], 3), key="bcr3")
                with c2:
                    cols_c = list(df_compta.columns)
                    c_date = st.selectbox("Date (Compta)", cols_c, index=trouver_index_colonne(cols_c, ['date'], 0), key="cd3")
                    c_doc = st.selectbox("N° Document / Pièce (Compta)", cols_c, index=trouver_index_colonne(cols_c, ['num. doc', 'document', 'pièce', 'ref'], 1), key="cdoc3")
                    c_lib = st.selectbox("Fournisseur / Libellé (Compta)", cols_c, index=trouver_index_colonne(cols_c, ['fournisseur', 'tiers', 'libellé', 'description'], 2), key="cl3")
                    c_deb = st.selectbox("Débit Compta (Entrée 521)", cols_c, index=trouver_index_colonne(cols_c, ['débit', 'debit'], 3), key="cdeb3")
                    c_cred = st.selectbox("Crédit Compta (Sortie 521)", cols_c, index=trouver_index_colonne(cols_c, ['crédit', 'credit'], 4), key="ccr3")

                if st.button("🚀 Générer Rapprochement Bancaire (Excel Modèle DAF)", type="primary", key="btn_bq3"):
                    solde_fin_compta = s_cp_manuel if s_cp_manuel != 0 else extraire_solde_automatique(df_compta, c_deb, c_cred)[0]
                    solde_fin_banque = s_bq_manuel if s_bq_manuel != 0 else -extraire_solde_automatique(df_banque, b_deb, b_cred)[0]

                    banque_norm = pd.DataFrame({'Date': df_banque[b_date].apply(convertir_date_propre), 'Doc': '', 'Libellé': df_banque[b_lib].astype(str), 'Débit_B': df_banque[b_deb].apply(nettoyer_montant), 'Crédit_B': df_banque[b_cred].apply(nettoyer_montant), 'Rapproché': False})
                    banque_norm = banque_norm[(banque_norm['Débit_B'] > 0) | (banque_norm['Crédit_B'] > 0)].copy()
                    compta_norm = pd.DataFrame({'Date': df_compta[c_date].apply(convertir_date_propre), 'Doc': df_compta[c_doc].astype(str), 'Libellé': df_compta[c_lib].astype(str), 'Débit_C': df_compta[c_deb].apply(nettoyer_montant), 'Crédit_C': df_compta[c_cred].apply(nettoyer_montant), 'Rapproché': False})
                    compta_norm = compta_norm[(compta_norm['Débit_C'] > 0) | (compta_norm['Crédit_C'] > 0)].copy()

                    for idx_b, row_b in banque_norm.iterrows():
                        for idx_c, row_c in compta_norm.iterrows():
                            if not compta_norm.at[idx_c, 'Rapproché']:
                                if (row_b['Crédit_B'] > 0 and abs(row_b['Crédit_B'] - row_c['Débit_C']) <= tolerance_frais) or (row_b['Débit_B'] > 0 and abs(row_b['Débit_B'] - row_c['Crédit_C']) <= tolerance_frais):
                                    banque_norm.at[idx_b, 'Rapproché'] = True
                                    compta_norm.at[idx_c, 'Rapproché'] = True
                                    break

                    nr_bq, nr_cp = banque_norm[~banque_norm['Rapproché']], compta_norm[~compta_norm['Rapproché']]
                    df_2 = nr_cp[nr_cp['Débit_C'] > 0][['Date', 'Doc', 'Libellé', 'Débit_C']].rename(columns={'Débit_C': 'Montant'}).copy()
                    df_3 = nr_cp[nr_cp['Crédit_C'] > 0][['Date', 'Doc', 'Libellé', 'Crédit_C']].rename(columns={'Crédit_C': 'Montant'}).copy()
                    df_4 = nr_bq[nr_bq['Débit_B'] > 0][['Date', 'Doc', 'Libellé', 'Débit_B']].rename(columns={'Débit_B': 'Montant'}).copy()
                    df_5 = nr_bq[nr_bq['Crédit_B'] > 0][['Date', 'Doc', 'Libellé', 'Crédit_B']].rename(columns={'Crédit_B': 'Montant'}).copy()

                    tot_2, tot_3, tot_4, tot_5 = df_2['Montant'].sum(), df_3['Montant'].sum(), df_4['Montant'].sum(), df_5['Montant'].sum()
                    solde_6 = solde_fin_compta - tot_2 + tot_3 - tot_4 + tot_5
                    diff_8 = solde_6 - solde_fin_banque
                    st.metric("⚖️ Preuve Vérification (6 - 7)", f"{diff_8:,.2f} FCFA".replace(",", " "))

                    buf_bq = io.BytesIO()
                    with pd.ExcelWriter(buf_bq, engine='openpyxl') as writer:
                        ws_daf = writer.book.create_sheet(title='1_Rapprochement_DAF')
                        if 'Sheet' in writer.book.sheetnames: del writer.book['Sheet']
                        fill_h = PatternFill(start_color="8EA9DB", end_color="8EA9DB", fill_type="solid")
                        fill_g = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
                        thin, med = Side(border_style="thin", color="000000"), Side(border_style="medium", color="000000")
                        b_thin, b_med = Border(left=thin, right=thin, top=thin, bottom=thin), Border(left=med, right=med, top=med, bottom=med)
                        fmt_xof = '#,##0 "FCFA"'
                        ws_daf.merge_cells("A1:D1")
                        ws_daf["A1"] = "RAPPROCHEMENT BANCAIRE"
                        ws_daf["A1"].font = Font(name="Calibri", size=13, bold=True)
                        ws_daf["A1"].alignment = Alignment(horizontal="center")
                        for r_i in range(1, 5):
                            for c_i in range(1, 5): ws_daf.cell(r_i, c_i).fill = fill_h
                        ws_daf["A3"], ws_daf["A4"], ws_daf["D4"] = nom_soc_bq, nom_banque_cpt, str(date_arr_bq)
                        ws_daf.append(["", "", "", ""])
                        ws_daf.append([f"1. Solde {nom_soc_bq} (Comptabilité)", "", "", round(float(solde_fin_compta), 2)])
                        row_s1 = ws_daf.max_row
                        ws_daf.cell(row_s1, 1).font, ws_daf.cell(row_s1, 4).font, ws_daf.cell(row_s1, 4).number_format, ws_daf.cell(row_s1, 4).border = Font(bold=True), Font(bold=True), fmt_xof, b_med

                        def _rub_bq(tit, df_r):
                            ws_daf.append([tit, "", "", ""])
                            ws_daf.cell(ws_daf.max_row, 1).font = Font(bold=True)
                            ws_daf.append(["Date", "N° Document", "Fournisseur / Observations", "Montant (FCFA)"])
                            sr = ws_daf.max_row + 1
                            if df_r.empty:
                                ws_daf.append(["", "", "", 0.0])
                            else:
                                for _, ri_item in df_r.iterrows():
                                    ws_daf.append([str(ri_item.get('Date', '')), str(ri_item.get('Doc', '')), str(ri_item.get('Libellé', '')), round(float(ri_item.get('Montant', 0)), 2)])
                                    ws_daf.cell(ws_daf.max_row, 4).number_format = fmt_xof
                            er = ws_daf.max_row
                            ws_daf.append(["", "", "", f"=SUM(D{sr}:D{er})"])
                            rst = ws_daf.max_row
                            ws_daf.cell(rst, 4).font, ws_daf.cell(rst, 4).number_format, ws_daf.cell(rst, 4).border = Font(bold=True), fmt_xof, b_thin
                            return rst

                        rs2 = _rub_bq("2. Mouvements (débit) figurant en comptabilité mais pas sur le relevé bancaire", df_2)
                        rs3 = _rub_bq("3. Mouvements (crédit) figurant en comptabilité mais pas sur le relevé bancaire", df_3)
                        rs4 = _rub_bq("4. Mouvements (débit) figurant sur le relevé bancaire mais pas sur la comptabilité", df_4)
                        rs5 = _rub_bq("5. Mouvements (crédit) figurant sur le relevé bancaire mais pas sur la comptabilité", df_5)

                        ws_daf.append(["", "", "", ""])
                        ws_daf.append(["Solde rapproché (1-2+3-4+5)", "", "", f"=D{row_s1}-D{rs2}+D{rs3}-D{rs4}+D{rs5}"])
                        rs6 = ws_daf.max_row
                        ws_daf.cell(rs6, 1).font, ws_daf.cell(rs6, 4).font, ws_daf.cell(rs6, 4).number_format, ws_daf.cell(rs6, 4).border = Font(bold=True), Font(bold=True), fmt_xof, b_thin
                        ws_daf.append(["Solde sur le relevé bancaire", "", "", round(float(solde_fin_banque), 2)])
                        rs7 = ws_daf.max_row
                        ws_daf.cell(rs7, 1).font, ws_daf.cell(rs7, 4).font, ws_daf.cell(rs7, 4).fill, ws_daf.cell(rs7, 4).number_format, ws_daf.cell(rs7, 4).border = Font(bold=True), Font(bold=True), fill_g, fmt_xof, b_thin
                        ws_daf.append(["Différence (6-7)", "", "", f"=ROUND(D{rs6}-D{rs7}, 0)"])
                        rs8 = ws_daf.max_row
                        ws_daf.cell(rs8, 1).font, ws_daf.cell(rs8, 4).font, ws_daf.cell(rs8, 4).number_format, ws_daf.cell(rs8, 4).border = Font(bold=True), Font(bold=True), fmt_xof, b_med

                        ws_daf.column_dimensions['A'].width, ws_daf.column_dimensions['B'].width, ws_daf.column_dimensions['C'].width, ws_daf.column_dimensions['D'].width = 16, 22, 52, 24
                        df_2.to_excel(writer, sheet_name='2_Debit_Compta', index=False)
                        df_3.to_excel(writer, sheet_name='3_Credit_Compta', index=False)
                        df_4.to_excel(writer, sheet_name='4_Debit_Banque', index=False)
                        df_5.to_excel(writer, sheet_name='5_Credit_Banque', index=False)

                    st.download_button("📥 Télécharger Rapprochement Bancaire Excel (.xlsx) [Modèle DAF]", data=buf_bq.getvalue(), file_name=f"Rapprochement_Bancaire_{date_arr_bq}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary", key="dl_bq3")

    with sp3_3:
        st.subheader("📊 Position Consolidée Multi-Banques & Cautions de Marchés")
        if "banques_cautions" not in st.session_state:
            st.session_state["banques_cautions"] = [
                {"Établissement Bancaire": "BOA Sénégal", "Solde Disponible (FCFA)": 42500000.0, "Cautions Soumission (FCFA)": 5000000.0, "Cautions Bonne Exécution (FCFA)": 18000000.0},
                {"Établissement Bancaire": "CBAO Attijariwafa", "Solde Disponible (FCFA)": 31200000.0, "Cautions Soumission (FCFA)": 3500000.0, "Cautions Bonne Exécution (FCFA)": 12500000.0},
            ]
        df_bc_edit = st.data_editor(pd.DataFrame(st.session_state["banques_cautions"]), num_rows="dynamic", use_container_width=True, key="ed_bc3")
        bc1, bc2, bc3 = st.columns(3)
        bc1.metric("💰 Trésorerie Consolidée", f"{df_bc_edit['Solde Disponible (FCFA)'].fillna(0).sum():,.0f} FCFA".replace(",", " "))
        bc2.metric("📑 Cautions Soumission", f"{df_bc_edit['Cautions Soumission (FCFA)'].fillna(0).sum():,.0f} FCFA".replace(",", " "))
        bc3.metric("🛡️ Cautions Bonne Exécution", f"{df_bc_edit['Cautions Bonne Exécution (FCFA)'].fillna(0).sum():,.0f} FCFA".replace(",", " "))
    with sp3_4:
        st.subheader("📅 Plan de Trésorerie Prévisionnel à 90 Jours & Détection d'Impasse")
        jc_tr = st.session_state["journal_central"]
        t_ouv_tr = st.session_state["titres_ouverts"]

        treso_depart = 0.0
        if not jc_tr.empty:
            mask_tr = jc_tr["Compte"].astype(str).str.startswith(("51", "52", "53", "54", "57", "58"))
            treso_depart = float(jc_tr.loc[mask_tr, "Debit"].sum() - jc_tr.loc[mask_tr, "Credit"].sum())

        creances_411 = float(t_ouv_tr[(t_ouv_tr["Type"] == "Client (411)") & (t_ouv_tr["Reste_A_Payer"] > 0)]["Reste_A_Payer"].sum()) if not t_ouv_tr.empty else 0.0
        dettes_401 = float(t_ouv_tr[(t_ouv_tr["Type"] == "Fournisseur (401)") & (t_ouv_tr["Reste_A_Payer"] > 0)]["Reste_A_Payer"].sum()) if not t_ouv_tr.empty else 0.0

        p1, p2, p3 = st.columns(3)
        with p1:
            treso_init_sim = st.number_input("Trésorerie initiale (FCFA) :", value=treso_depart, step=100000.0, key="tr_init_90")
            taux_recouv_30 = st.slider("% Créances clients encaissées sous 30j :", 0, 100, 60, key="rec_30_sl")
        with p2:
            charges_fixes_m = st.number_input("Charges fixes mensuelles (Salaires/Loyers) :", min_value=0.0, value=2500000.0, step=100000.0, key="cf_m_90")
            ventes_prev_m = st.number_input("Encaissements prévus / mois (M2 & M3) :", min_value=0.0, value=4000000.0, step=250000.0, key="vp_m_90")
        with p3:
            achats_prev_m = st.number_input("Achats & frais prévus / mois (M2 & M3) :", min_value=0.0, value=2000000.0, step=250000.0, key="ap_m_90")

        enc_m1 = round(creances_411 * (taux_recouv_30 / 100.0), 0)
        enc_m2 = round(creances_411 * ((100 - taux_recouv_30) / 100.0) + ventes_prev_m, 0)
        enc_m3 = round(ventes_prev_m * 1.10, 0)

        dec_m1 = round(dettes_401 * 0.70 + charges_fixes_m, 0)
        dec_m2 = round(dettes_401 * 0.30 + charges_fixes_m + achats_prev_m, 0)
        dec_m3 = round(charges_fixes_m + achats_prev_m, 0)

        solde_m1 = treso_init_sim + enc_m1 - dec_m1
        solde_m2 = solde_m1 + enc_m2 - dec_m2
        solde_m3 = solde_m2 + enc_m3 - dec_m3

        if min(solde_m1, solde_m2, solde_m3) < 0:
            st.error(f"🚨 **ALERTE IMPASSE DE TRÉSORERIE :** Solde prévisionnel négatif ({min(solde_m1, solde_m2, solde_m3):,.0f} FCFA). Accélérez le recouvrement ou négociez une ligne court terme.".replace(",", " "))
        else:
            st.success(f"✅ **Trajectoire de trésorerie positive sur 90 jours** (Point bas : {min(solde_m1, solde_m2, solde_m3):,.0f} FCFA).".replace(",", " "))

        df_plan_tr = pd.DataFrame([
            {"Horizon": "0 - 30 Jours (Mois 1)", "Solde Début": treso_init_sim, "Encaissements": enc_m1, "Décaissements": dec_m1, "Solde Fin": solde_m1},
            {"Horizon": "31 - 60 Jours (Mois 2)", "Solde Début": solde_m1, "Encaissements": enc_m2, "Décaissements": dec_m2, "Solde Fin": solde_m2},
            {"Horizon": "61 - 90 Jours (Mois 3)", "Solde Début": solde_m2, "Encaissements": enc_m3, "Décaissements": dec_m3, "Solde Fin": solde_m3},
        ])
        st.dataframe(df_plan_tr, use_container_width=True)
        st.line_chart(df_plan_tr.set_index("Horizon")[["Solde Fin", "Encaissements", "Décaissements"]])
