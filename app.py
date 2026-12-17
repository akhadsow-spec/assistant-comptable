import streamlit as st
import pandas as pd
import pdfplumber
import re
import io

st.set_page_config(page_title="Suite Financière & Comptable SYSCOHADA", layout="wide")

# ==============================================================================
# 1. PROTECTION PAR MOT DE PASSE À L'OUVERTURE
# ==============================================================================
MOT_DE_PASSE_ACCES = st.secrets["MOT_DE_PASSE"]

if "authentifie" not in st.session_state:
    st.session_state["authentifie"] = False

if not st.session_state["authentifie"]:
    st.title("🔒 Accès Sécurisé — Suite Financière & Comptable SYSCOHADA")
    st.write("Veuillez saisir le mot de passe d'accès réservé à l'équipe financière.")
    mdp_saisi = st.text_input("Mot de passe", type="password")
    if st.button("Se connecter", type="primary"):
        if mdp_saisi == MOT_DE_PASSE_ACCES:
            st.session_state["authentifie"] = True
            st.rerun()
        else:
            st.error("❌ Mot de passe incorrect. Veuillez réessayer.")
    st.stop()

with st.sidebar:
    st.success("🟢 Session sécurisée active")
    st.info("💡 **Confidentialité :** Vos fichiers sont analysés uniquement en mémoire et effacés à la fermeture.")
    if st.button("🔒 Verrouiller / Déconnexion"):
        st.session_state["authentifie"] = False
        st.rerun()

st.title("📊 Suite Financière & Comptable SYSCOHADA (PME / PMI)")
st.markdown("Rapprochement Bancaire • Lettrage Tiers • Trésorerie & Provisions • TVA 18 % • États Financiers")

# ==============================================================================
# FONCTIONS DE LECTURE ET NETTOYAGE UNIVERSELLES
# ==============================================================================
def lire_fichier_universel(fichier):
    if fichier.name.endswith('.pdf'):
        toutes_lignes = []
        texte_brut_lignes = []
        with pdfplumber.open(fichier) as pdf:
            for page in pdf.pages:
                tableaux = page.extract_tables()
                for tab in tableaux:
                    for ligne in tab:
                        ligne_propre = [cell.replace('\n', ' ').strip() if cell else '' for cell in ligne]
                        if any(ligne_propre):
                            toutes_lignes.append(ligne_propre)
                texte = page.extract_text()
                if texte:
                    for line in texte.split('\n'):
                        match_date = re.match(r'^(\d{2}[/-]\d{2}(?:[/-]\d{2,4})?)\s+(.+)$', line.strip())
                        if match_date:
                            date_op = match_date.group(1)
                            reste = match_date.group(2)
                            montants = re.findall(r'[\d\s\xa0]+[.,]\d{2}|\b\d{1,3}(?:[\s\xa0]\d{3})+\b', reste)
                            libelle = reste
                            for m in montants:
                                libelle = libelle.replace(m, '').strip()
                            m1 = montants[0] if len(montants) >= 1 else '0'
                            m2 = montants[1] if len(montants) >= 2 else '0'
                            texte_brut_lignes.append([date_op, libelle, m1, m2])
        if toutes_lignes and max(len(l) for l in toutes_lignes) >= 3:
            max_cols = max(len(l) for l in toutes_lignes)
            lignes_norm = [l + [''] * (max_cols - len(l)) for l in toutes_lignes]
            df = pd.DataFrame(lignes_norm[1:], columns=lignes_norm[0])
            df.columns = [f"Col_{i+1}_{c}" if c else f"Colonne_{i+1}" for i, c in enumerate(df.columns)]
            return df
        elif texte_brut_lignes:
            return pd.DataFrame(texte_brut_lignes, columns=["Date_Detectee", "Libelle_Detecte", "Montant_1", "Montant_2"])
        return pd.DataFrame()
    elif fichier.name.endswith('.csv'):
        return pd.read_csv(fichier, sep=None, engine='python')
    else:
        return pd.read_excel(fichier)

def nettoyer_montant(val):
    if pd.isna(val) or str(val).strip() in ['', '-', 'None', 'nan', 'NaN']:
        return 0.0
    txt = str(val).replace(' ', '').replace('\xa0', '').replace('FCFA', '').replace('XOF', '')
    if ',' in txt and '.' in txt:
        txt = txt.replace('.', '').replace(',', '.')
    elif ',' in txt:
        txt = txt.replace(',', '.')
    try:
        return abs(float(txt))
    except:
        return 0.0

def conseiller_ecriture_syscohada(libelle, source):
    lib = str(libelle).lower()
    if source == "Banque uniquement":
        if any(mot in lib for mot in ["frais", "commission", "tenue", "com ", "service", "tva", "tob", "timbre"]):
            return "💡 Frais bancaires → Débit 631 (Frais bancaires) + 4454 (TVA/TOB) / Crédit 521 (Banque)."
        elif any(mot in lib for mot in ["agio", "interet", "intérêt", "decouvert"]):
            return "💡 Agios / Intérêts → Débit 674 (Autres intérêts) / Crédit 521 (Banque)."
        elif any(mot in lib for mot in ["virement", "vir ", "remise", "encaissement", "versement", "recu", "reçu"]):
            return "💡 Encaissement reçu en banque → Débit 521 (Banque) / Crédit 411 (Clients)."
        else:
            return "💡 Opération en banque absente du logiciel → Vérifier pièce justificative et régulariser le 521."
    else:
        if any(mot in lib for mot in ["cheque", "chèque", "chq"]):
            return "⏳ Chèque émis en compta non encore encaissé (à maintenir en provision trésorerie)."
        elif any(mot in lib for mot in ["remise", "versement", "espece", "espèce"]):
            return "⏳ Remise en cours d'encaissement par la banque."
        else:
            return "⚠️ Écriture en compta absente du relevé : vérifier montant, date ou doublon."

# ==============================================================================
# 5 ONGLETS DE LA SUITE FINANCIÈRE
# ==============================================================================
onglet1, onglet2, onglet3, onglet4, onglet5 = st.tabs([
    "🏦 1. Rapprochement Bancaire",
    "🤝 2. Clients & Fournisseurs",
    "💼 3. Trésorerie & Provisions",
    "🧾 4. Déclaration TVA (18 %)",
    "📈 5. États Financiers SYSCOHADA"
])

# ------------------------------------------------------------------------------
# ONGLET 1 : RAPPROCHEMENT BANCAIRE + PREUVE D'ÉQUILIBRE
# ------------------------------------------------------------------------------
with onglet1:
    st.header("Rapprochement Bancaire Universel (Tous logiciels & Toutes banques)")
    s1, s2 = st.columns(2)
    with s1:
        solde_fin_banque = st.number_input("Solde final Relevé Bancaire (FCFA)", value=0.0, step=1000.0, format="%.0f", key="s_bq")
    with s2:
        solde_fin_compta = st.number_input("Solde final Compte 521 Comptabilité (FCFA)", value=0.0, step=1000.0, format="%.0f", key="s_cp")

    col_b, col_c = st.columns(2)
    with col_b:
        fichier_banque = st.file_uploader("1. Relevé Bancaire (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv"], key="banque")
    with col_c:
        fichier_compta = st.file_uploader("2. Export Logiciel Comptable (Excel, CSV)", type=["xlsx", "xls", "csv"], key="compta")

    if fichier_banque and fichier_compta:
        df_banque = lire_fichier_universel(fichier_banque)
        df_compta = lire_fichier_universel(fichier_compta)
        if not df_banque.empty and not df_compta.empty:
            c1, c2 = st.columns(2)
            with c1:
                cols_b = list(df_banque.columns)
                b_date = st.selectbox("Date (Banque)", cols_b, index=0)
                b_lib = st.selectbox("Libellé (Banque)", cols_b, index=min(1, len(cols_b)-1))
                b_deb = st.selectbox("Débit / Sortie (Banque)", cols_b, index=min(2, len(cols_b)-1))
                b_cred = st.selectbox("Crédit / Entrée (Banque)", cols_b, index=min(3, len(cols_b)-1))
            with c2:
                cols_c = list(df_compta.columns)
                c_date = st.selectbox("Date (Compta)", cols_c, index=0)
                c_lib = st.selectbox("Libellé (Compta)", cols_c, index=min(1, len(cols_c)-1))
                c_deb = st.selectbox("Débit Compta (Entrée 521)", cols_c, index=min(2, len(cols_c)-1))
                c_cred = st.selectbox("Crédit Compta (Sortie 521)", cols_c, index=min(3, len(cols_c)-1))

            if st.button("🚀 Lancer le Rapprochement Bancaire", type="primary"):
                banque_norm = pd.DataFrame({
                    'Date': df_banque[b_date].astype(str),
                    'Libellé': df_banque[b_lib].astype(str),
                    'Débit_B': df_banque[b_deb].apply(nettoyer_montant),
                    'Crédit_B': df_banque[b_cred].apply(nettoyer_montant),
                    'Rapproché': False
                })
                banque_norm = banque_norm[(banque_norm['Débit_B'] > 0) | (banque_norm['Crédit_B'] > 0)].copy()

                compta_norm = pd.DataFrame({
                    'Date': df_compta[c_date].astype(str),
                    'Libellé': df_compta[c_lib].astype(str),
                    'Débit_C': df_compta[c_deb].apply(nettoyer_montant),
                    'Crédit_C': df_compta[c_cred].apply(nettoyer_montant),
                    'Rapproché': False
                })
                compta_norm = compta_norm[(compta_norm['Débit_C'] > 0) | (compta_norm['Crédit_C'] > 0)].copy()

                correspondances = []
                for idx_b, row_b in banque_norm.iterrows():
                    for idx_c, row_c in compta_norm.iterrows():
                        if not compta_norm.at[idx_c, 'Rapproché']:
                            if row_b['Crédit_B'] > 0 and abs(row_b['Crédit_B'] - row_c['Débit_C']) < 1:
                                banque_norm.at[idx_b, 'Rapproché'] = True
                                compta_norm.at[idx_c, 'Rapproché'] = True
                                correspondances.append({'Date Banque': row_b['Date'], 'Libellé Banque': row_b['Libellé'], 'Date Compta': row_c['Date'], 'Libellé Compta': row_c['Libellé'], 'Montant': row_b['Crédit_B']})
                                break
                            elif row_b['Débit_B'] > 0 and abs(row_b['Débit_B'] - row_c['Crédit_C']) < 1:
                                banque_norm.at[idx_b, 'Rapproché'] = True
                                compta_norm.at[idx_c, 'Rapproché'] = True
                                correspondances.append({'Date Banque': row_b['Date'], 'Libellé Banque': row_b['Libellé'], 'Date Compta': row_c['Date'], 'Libellé Compta': row_c['Libellé'], 'Montant': row_b['Débit_B']})
                                break

                non_rappro_banque = banque_norm[~banque_norm['Rapproché']].copy()
                non_rappro_compta = compta_norm[~compta_norm['Rapproché']].copy()

                solde_rappro_bq = solde_fin_banque + non_rappro_compta['Débit_C'].sum() - non_rappro_compta['Crédit_C'].sum()
                solde_rappro_cp = solde_fin_compta + non_rappro_banque['Crédit_B'].sum() - non_rappro_banque['Débit_B'].sum()
                ecart = solde_rappro_bq - solde_rappro_cp

                p1, p2, p3 = st.columns(3)
                p1.metric("Solde Rapproché Banque", f"{solde_rappro_bq:,.0f} FCFA".replace(",", " "))
                p2.metric("Solde Rapproché Compta", f"{solde_rappro_cp:,.0f} FCFA".replace(",", " "))
                p3.metric("Écart de Contrôle", f"{ecart:,.0f} FCFA".replace(",", " "))

                if abs(ecart) < 1:
                    st.success("✅ **ÉTAT DE RAPPROCHEMENT ÉQUILIBRÉ (ÉCART = 0 FCFA) !**")
                else:
                    st.warning(f"⚠️ **Écart de {ecart:,.0f} FCFA :** Vérifiez le sens (+ ou -) des soldes de fin ou les suspens antérieurs.".replace(",", " "))

                if not non_rappro_banque.empty:
                    non_rappro_banque['Montant'] = non_rappro_banque['Débit_B'] + non_rappro_banque['Crédit_B']
                    non_rappro_banque['Conseil SYSCOHADA'] = non_rappro_banque['Libellé'].apply(lambda l: conseiller_ecriture_syscohada(l, "Banque uniquement"))
                    st.subheader("Opérations en Banque à passer en Comptabilité")
                    st.dataframe(non_rappro_banque[['Date', 'Libellé', 'Montant', 'Conseil SYSCOHADA']], use_container_width=True)

                if not non_rappro_compta.empty:
                    non_rappro_compta['Montant'] = non_rappro_compta['Débit_C'] + non_rappro_compta['Crédit_C']
                    non_rappro_compta['Analyse'] = non_rappro_compta['Libellé'].apply(lambda l: conseiller_ecriture_syscohada(l, "Compta uniquement"))
                    st.subheader("Opérations en Comptabilité absentes du Relevé")
                    st.dataframe(non_rappro_compta[['Date', 'Libellé', 'Montant', 'Analyse']], use_container_width=True)

# ------------------------------------------------------------------------------
# ONGLET 2 : RAPPROCHEMENT CLIENTS (411) & FOURNISSEURS (401)
# ------------------------------------------------------------------------------
with onglet2:
    st.header("Rapprochement & Lettrage Clients (411) / Fournisseurs (401)")
    type_tiers = st.radio("Compte à analyser :", ["Fournisseur (401)", "Client (411)"], horizontal=True)
    t1, t2 = st.columns(2)
    with t1:
        f_ext = st.file_uploader("1. Relevé reçu du Fournisseur / Client (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv"], key="t_ext")
    with t2:
        f_int = st.file_uploader("2. Votre Grand Livre 401/411 (Excel, CSV)", type=["xlsx", "xls", "csv"], key="t_int")

    if f_ext and f_int:
        df_ext = lire_fichier_universel(f_ext)
        df_int = lire_fichier_universel(f_int)
        if not df_ext.empty and not df_int.empty:
            tc1, tc2 = st.columns(2)
            with tc1:
                ce = list(df_ext.columns)
                e_date = st.selectbox("Date (Tiers)", ce, index=0)
                e_lib = st.selectbox("Libellé / Facture (Tiers)", ce, index=min(1, len(ce)-1))
                e_deb = st.selectbox("Débit (Tiers)", ce, index=min(2, len(ce)-1))
                e_cred = st.selectbox("Crédit (Tiers)", ce, index=min(3, len(ce)-1))
            with tc2:
                ci = list(df_int.columns)
                i_date = st.selectbox("Date (Notre Compta)", ci, index=0)
                i_lib = st.selectbox("Libellé / Facture (Notre Compta)", ci, index=min(1, len(ci)-1))
                i_deb = st.selectbox("Débit (Notre Compta)", ci, index=min(2, len(ci)-1))
                i_cred = st.selectbox("Crédit (Notre Compta)", ci, index=min(3, len(ci)-1))

            if st.button("🔍 Comparer Tiers vs Comptabilité", type="primary"):
                ext_n = pd.DataFrame({'Date': df_ext[e_date].astype(str), 'Libellé': df_ext[e_lib].astype(str), 'Débit': df_ext[e_deb].apply(nettoyer_montant), 'Crédit': df_ext[e_cred].apply(nettoyer_montant), 'OK': False})
                int_n = pd.DataFrame({'Date': df_int[i_date].astype(str), 'Libellé': df_int[i_lib].astype(str), 'Débit': df_int[i_deb].apply(nettoyer_montant), 'Crédit': df_int[i_cred].apply(nettoyer_montant), 'OK': False})
                ext_n = ext_n[(ext_n['Débit'] > 0) | (ext_n['Crédit'] > 0)].copy()
                int_n = int_n[(int_n['Débit'] > 0) | (int_n['Crédit'] > 0)].copy()

                for idx_e, r_e in ext_n.iterrows():
                    for idx_i, r_i in int_n.iterrows():
                        if not int_n.at[idx_i, 'OK']:
                            if (r_e['Débit'] > 0 and abs(r_e['Débit'] - r_i['Crédit']) < 1) or (r_e['Crédit'] > 0 and abs(r_e['Crédit'] - r_i['Débit']) < 1):
                                ext_n.at[idx_e, 'OK'] = True
                                int_n.at[idx_i, 'OK'] = True
                                break

                st.subheader("Écritures présentes chez le Tiers mais absentes chez vous")
                st.dataframe(ext_n[~ext_n['OK']][['Date', 'Libellé', 'Débit', 'Crédit']], use_container_width=True)
                st.subheader("Écritures présentes chez vous mais absentes chez le Tiers")
                st.dataframe(int_n[~int_n['OK']][['Date', 'Libellé', 'Débit', 'Crédit']], use_container_width=True)

# ------------------------------------------------------------------------------
# ONGLET 3 : PILOTAGE QUOTIDIEN TRÉSORERIE & PROVISIONS (TOUS LOGICIELS)
# ------------------------------------------------------------------------------
with onglet3:
    st.header("💼 Pilotage Quotidien de la Trésorerie & Provisions d'Engagements")
    st.markdown("Calculez votre **Solde Réel Disponible** en déduisant automatiquement les paiements saisis dans votre logiciel comptable (Primavera, Sage, Odoo...) non encore débités en banque ainsi que vos traites à échoir.")

    mode_tr = st.radio(
        "Mode de calcul :",
        ["🔄 Croisement Quotidien Universel (Relevé Banque du jour + Export Logiciel Comptable + Traites)",
         "📊 Import Direct Classeur Excel Multi-Banques (Format Suivi Trésorerie complet)"],
        horizontal=True
    )

    if "Croisement Quotidien" in mode_tr:
        nom_banque_tr = st.text_input("Nom du compte bancaire analysé (ex. Ecobank RC SN, BOA, SGBS, BICIS...)", value="Compte Bancaire Principal")
        tr_c1, tr_c2 = st.columns(2)
        with tr_c1:
            solde_jour_bq = st.number_input("1. Solde Réel affiché sur le Relevé Banque du jour (FCFA)", value=0.0, step=10000.0, format="%.0f")
            f_bq_jour = st.file_uploader("Relevé bancaire du jour / mois en cours (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv"], key="tr_bq_j")
        with tr_c2:
            prov_traites_manuel = st.number_input("2. (-) Provision Traites / Effets & Échéances à venir à réserver (FCFA)", value=0.0, step=10000.0, format="%.0f")
            f_log_jour = st.file_uploader("Export opérations du logiciel comptable (Primavera, Sage, Odoo...)", type=["xlsx", "xls", "csv"], key="tr_log_j")

        if f_bq_jour and f_log_jour:
            df_bj = lire_fichier_universel(f_bq_jour)
            df_lj = lire_fichier_universel(f_log_jour)
            if not df_bj.empty and not df_lj.empty:
                mc1, mc2 = st.columns(2)
                with mc1:
                    cbj = list(df_bj.columns)
                    bj_deb = st.selectbox("Colonne Sortie / Débit (Relevé Banque)", cbj, index=min(2, len(cbj)-1))
                    bj_cred = st.selectbox("Colonne Entrée / Crédit (Relevé Banque)", cbj, index=min(3, len(cbj)-1))
                with mc2:
                    clj = list(df_lj.columns)
                    lj_lib = st.selectbox("Colonne Libellé / Tiers (Logiciel)", clj, index=min(1, len(clj)-1))
                    lj_deb = st.selectbox("Colonne Encaissement / Débit (Logiciel)", clj, index=min(2, len(clj)-1))
                    lj_cred = st.selectbox("Colonne Paiement émis / Crédit (Logiciel)", clj, index=min(3, len(clj)-1))

                if st.button("⚖️ Calculer le Solde Réel Disponible de Décision", type="primary"):
                    bq_sorties = df_bj[bj_deb].apply(nettoyer_montant).tolist()

                    log_df = pd.DataFrame({
                        'Opération': df_lj[lj_lib].astype(str),
                        'Encaissement': df_lj[lj_deb].apply(nettoyer_montant),
                        'Paiement_Emis': df_lj[lj_cred].apply(nettoyer_montant)
                    })
                    log_df = log_df[(log_df['Encaissement'] > 0) | (log_df['Paiement_Emis'] > 0)].copy()

                    paiements_non_debites = []
                    bq_sorties_dispo = list(bq_sorties)
                    for idx, r in log_df[log_df['Paiement_Emis'] > 0].iterrows():
                        mnt = r['Paiement_Emis']
                        trouve = False
                        for b_val in bq_sorties_dispo:
                            if abs(b_val - mnt) < 1:
                                bq_sorties_dispo.remove(b_val)
                                trouve = True
                                break
                        if not trouve:
                            paiements_non_debites.append({'Opération en cours (Logiciel)': r['Opération'], 'Montant Provisionné (FCFA)': mnt})

                    total_prov_cheques = sum(x['Montant Provisionné (FCFA)'] for x in paiements_non_debites)
                    solde_dispo_final = solde_jour_bq - total_prov_cheques - prov_traites_manuel

                    st.divider()
                    k1, k2, k3, k4 = st.columns(4)
                    k1.metric("Solde Banque Réel (Jour)", f"{solde_jour_bq:,.0f} FCFA".replace(",", " "))
                    k2.metric("(-) Chèques/Vrt émis non débités", f"- {total_prov_cheques:,.0f} FCFA".replace(",", " "))
                    k3.metric("(-) Provision Traites à venir", f"- {prov_traites_manuel:,.0f} FCFA".replace(",", " "))
                    k4.metric("= SOLDE RÉEL DISPONIBLE", f"{solde_dispo_final:,.0f} FCFA".replace(",", " "))

                    if solde_dispo_final > 0:
                        st.success(f"🟢 **FEU VERT ({nom_banque_tr}) :** Vous pouvez engager jusqu'à **{solde_dispo_final:,.0f} FCFA** de nouveaux paiements sans risque de découvert.".replace(",", " "))
                    else:
                        st.error(f"🔴 **FEU ROUGE ({nom_banque_tr}) :** Déficit prévisionnel de **{solde_dispo_final:,.0f} FCFA** une fois les chèques émis et traites couverts. Bloquez les paiements ou faites un nivellement.".replace(",", " "))

                    if paiements_non_debites:
                        st.subheader("Détail des paiements saisis dans le logiciel en attente de débit bancaire")
                        st.dataframe(pd.DataFrame(paiements_non_debites), use_container_width=True)

    else:
        fichier_treso = st.file_uploader("Importer votre Classeur Excel Multi-Banques (.xlsx)", type=["xlsx", "xls"], key="treso_xl")
        if fichier_treso:
            xl = pd.ExcelFile(fichier_treso)
            resume_banques = []
            traites_en_cours = pd.DataFrame()
            for nom_feuille in xl.sheet_names:
                df_raw = pd.read_excel(xl, sheet_name=nom_feuille, header=None)
                texte_haut = " ".join(df_raw.head(6).fillna('').astype(str).values.flatten()).upper()
                if "BANQUE" in texte_haut and "Date Banque" in " ".join(df_raw.head(10).fillna('').astype(str).values.flatten()):
                    header_idx = next((i for i, row in df_raw.head(12).iterrows() if "Date" in [str(x).strip() for x in row.values]), None)
                    if header_idx is not None:
                        df_bq = pd.read_excel(xl, sheet_name=nom_feuille, header=header_idx)
                        if 'Débit' in df_bq.columns and 'Crédit' in df_bq.columns:
                            df_bq['Deb_Num'] = df_bq['Débit'].apply(nettoyer_montant)
                            df_bq['Cred_Num'] = df_bq['Crédit'].apply(nettoyer_montant)
                            ops = df_bq[(df_bq['Deb_Num'] > 0) | (df_bq['Cred_Num'] > 0)].copy()
                            solde_compta_calc = ops['Deb_Num'].sum() - ops['Cred_Num'].sum()
                            if 'Date Banque' in ops.columns:
                                mask_bq = ops['Date Banque'].notna() & (ops['Date Banque'].astype(str).str.strip() != '') & (ops['Date Banque'].astype(str).str.lower() != 'nan')
                                solde_bq_reel = ops[mask_bq]['Deb_Num'].sum() - ops[mask_bq]['Cred_Num'].sum()
                                chq_non_deb = ops[~mask_bq]['Cred_Num'].sum()
                            else:
                                solde_bq_reel = solde_compta_calc
                                chq_non_deb = 0.0
                            resume_banques.append({
                                "Compte Bancaire": nom_feuille,
                                "Solde Banque Réel": solde_bq_reel,
                                "(-) Chèques/Vrt en cours": chq_non_deb,
                                "Solde Trésorerie Dispo": solde_compta_calc
                            })
                if "TRAITE" in nom_feuille.upper():
                    for i, row in df_raw.head(20).iterrows():
                        vals = [str(x).strip() for x in row.values]
                        if "Fournisseur" in vals and "PAYÉ" in vals:
                            df_tr = pd.read_excel(xl, sheet_name=nom_feuille, header=i)
                            df_tr['Montant_Abs'] = df_tr['Montant_XOF'].apply(nettoyer_montant)
                            traites_en_cours = df_tr[(df_tr['PAYÉ'].astype(str).str.upper().str.strip() == 'NON') & (df_tr['Montant_Abs'] > 0)].copy()
                            break

            if resume_banques:
                df_res = pd.DataFrame(resume_banques)
                total_tr = traites_en_cours['Montant_Abs'].sum() if not traites_en_cours.empty else 0.0
                net_global = df_res["Solde Trésorerie Dispo"].sum() - total_tr
                m1, m2, m3 = st.columns(3)
                m1.metric("Solde Trésorerie Multi-Banques", f"{df_res['Solde Trésorerie Dispo'].sum():,.0f} FCFA".replace(",", " "))
                m2.metric("(-) Provision Traites Non Payées", f"- {total_tr:,.0f} FCFA".replace(",", " "))
                m3.metric("= Capacité Réelle Nette", f"{net_global:,.0f} FCFA".replace(",", " "))
                st.dataframe(df_res, use_container_width=True)

# ------------------------------------------------------------------------------
# ONGLET 4 : DÉCLARATION DE TVA (18 %)
# ------------------------------------------------------------------------------
with onglet4:
    st.header("Préparation Déclaration de TVA (SYSCOHADA - 18 %)")
    fichier_tva = st.file_uploader("Importer la Balance Générale ou le Grand Livre (Excel, CSV)", type=["xlsx", "xls", "csv"], key="tva")
    credit_anterieur = st.number_input("Crédit de TVA antérieur à reporter (FCFA)", min_value=0.0, value=0.0, step=1000.0)

    if fichier_tva:
        df_tva = lire_fichier_universel(fichier_tva)
        cols_t = list(df_tva.columns)
        tc1, tc2, tc3 = st.columns(3)
        with tc1:
            col_compte = st.selectbox("Numéro de Compte", cols_t, index=0)
        with tc2:
            col_t_deb = st.selectbox("Débit / Solde Débiteur", cols_t, index=min(2, len(cols_t)-1))
        with tc3:
            col_t_cred = st.selectbox("Crédit / Solde Créditeur", cols_t, index=min(3, len(cols_t)-1))

        if st.button("🧮 Calculer la TVA", type="primary"):
            df_tva['Compte_Str'] = df_tva[col_compte].astype(str).str.strip()
            df_tva['D'] = df_tva[col_t_deb].apply(nettoyer_montant)
            df_tva['C'] = df_tva[col_t_cred].apply(nettoyer_montant)
            tva_coll = (df_tva[df_tva['Compte_Str'].str.startswith('443')]['C'] - df_tva[df_tva['Compte_Str'].str.startswith('443')]['D']).sum()
            tva_ded = (df_tva[df_tva['Compte_Str'].str.startswith('445')]['D'] - df_tva[df_tva['Compte_Str'].str.startswith('445')]['C']).sum()
            tva_nette = tva_coll - tva_ded - credit_anterieur

            k1, k2, k3 = st.columns(3)
            k1.metric("TVA Collectée (443)", f"{tva_coll:,.0f} FCFA".replace(",", " "))
            k2.metric("TVA Déductible (445)", f"{tva_ded:,.0f} FCFA".replace(",", " "))
            k3.metric("TVA Nette à Payer / (Crédit)", f"{tva_nette:,.0f} FCFA".replace(",", " "))

# ------------------------------------------------------------------------------
# ONGLET 5 : AUTOMATISATION DES ÉTATS FINANCIERS SYSCOHADA (BILAN & RÉSULTAT)
# ------------------------------------------------------------------------------
with onglet5:
    st.header("📈 Générateur Automatique d'États Financiers SYSCOHADA (PME / PMI)")
    st.write("Importez la **Balance Générale de clôture** (issue de Primavera, Sage, Odoo, Ciel...) pour générer instantanément les grands postes du **Compte de Résultat** et du **Bilan**.")

    f_bal = st.file_uploader("Importer la Balance Générale (Excel ou CSV)", type=["xlsx", "xls", "csv"], key="bal_ef")
    if f_bal:
        df_bal = lire_fichier_universel(f_bal)
        cb = list(df_bal.columns)
        b1, b2, b3 = st.columns(3)
        with b1:
            b_cpt = st.selectbox("Colonne Compte SYSCOHADA", cb, index=0)
        with b2:
            b_sd = st.selectbox("Colonne Solde Débiteur (ou Débit)", cb, index=min(2, len(cb)-1))
        with b3:
            b_sc = st.selectbox("Colonne Solde Créditeur (ou Crédit)", cb, index=min(3, len(cb)-1))

        if st.button("📊 Générer le Compte de Résultat & le Bilan Synthétique", type="primary"):
            df_bal['Cpt'] = df_bal[b_cpt].astype(str).str.strip()
            df_bal['SD'] = df_bal[b_sd].apply(nettoyer_montant)
            df_bal['SC'] = df_bal[b_sc].apply(nettoyer_montant)

            ca_70 = (df_bal[df_bal['Cpt'].str.startswith('70')]['SC'] - df_bal[df_bal['Cpt'].str.startswith('70')]['SD']).sum()
            autres_prod_7 = (df_bal[df_bal['Cpt'].str.startswith(('71', '72', '73', '75', '77', '78'))]['SC'] - df_bal[df_bal['Cpt'].str.startswith(('71', '72', '73', '75', '77', '78'))]['SD']).sum()
            achats_60_61 = (df_bal[df_bal['Cpt'].str.startswith(('60', '61'))]['SD'] - df_bal[df_bal['Cpt'].str.startswith(('60', '61'))]['SC']).sum()
            services_ext_62_63 = (df_bal[df_bal['Cpt'].str.startswith(('62', '63'))]['SD'] - df_bal[df_bal['Cpt'].str.startswith(('62', '63'))]['SC']).sum()
            impots_taxes_64 = (df_bal[df_bal['Cpt'].str.startswith('64')]['SD'] - df_bal[df_bal['Cpt'].str.startswith('64')]['SC']).sum()
            salaires_66 = (df_bal[df_bal['Cpt'].str.startswith('66')]['SD'] - df_bal[df_bal['Cpt'].str.startswith('66')]['SC']).sum()
            autres_charges_65_67_68 = (df_bal[df_bal['Cpt'].str.startswith(('65', '67', '68', '69'))]['SD'] - df_bal[df_bal['Cpt'].str.startswith(('65', '67', '68', '69'))]['SC']).sum()

            valeur_ajoutee = (ca_70 + autres_prod_7) - (achats_60_61 + services_ext_62_63)
            ebe = valeur_ajoutee - impots_taxes_64 - salaires_66
            resultat_net = ebe - autres_charges_65_67_68

            actif_immo = (df_bal[df_bal['Cpt'].str.startswith('2')]['SD'] - df_bal[df_bal['Cpt'].str.startswith('2')]['SC']).sum()
            stocks = (df_bal[df_bal['Cpt'].str.startswith('3')]['SD'] - df_bal[df_bal['Cpt'].str.startswith('3')]['SC']).sum()
            creances_actif = df_bal[df_bal['Cpt'].str.startswith('4')]['SD'].sum()
            treso_actif = df_bal[df_bal['Cpt'].str.startswith('5')]['SD'].sum()
            total_actif = actif_immo + stocks + creances_actif + treso_actif

            capitaux_propres = (df_bal[df_bal['Cpt'].str.startswith('1')]['SC'] - df_bal[df_bal['Cpt'].str.startswith('1')]['SD']).sum() + resultat_net
            dettes_passif = df_bal[df_bal['Cpt'].str.startswith('4')]['SC'].sum()
            treso_passif = df_bal[df_bal['Cpt'].str.startswith('5')]['SC'].sum()
            total_passif = capitaux_propres + dettes_passif + treso_passif

            st.subheader("1. Soldes Intermédiaires de Gestion & Résultat Net")
            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Chiffre d'Affaires (70)", f"{ca_70:,.0f} FCFA".replace(",", " "))
            r2.metric("Valeur Ajoutée (VA)", f"{valeur_ajoutee:,.0f} FCFA".replace(",", " "))
            r3.metric("Excédent Brut d'Exploitation (EBE)", f"{ebe:,.0f} FCFA".replace(",", " "))
            r4.metric("Résultat Net Comptable", f"{resultat_net:,.0f} FCFA".replace(",", " "))

            st.subheader("2. Équilibre du Bilan SYSCOHADA")
            b_col1, b_col2 = st.columns(2)
            with b_col1:
                st.dataframe(pd.DataFrame([
                    {"Poste ACTIF": "Actif Immobilisé (Classe 2)", "Montant (FCFA)": actif_immo},
                    {"Poste ACTIF": "Stocks (Classe 3)", "Montant (FCFA)": stocks},
                    {"Poste ACTIF": "Créances Clients & Débiteurs (Classe 4)", "Montant (FCFA)": creances_actif},
                    {"Poste ACTIF": "Trésorerie-Actif (Classe 5)", "Montant (FCFA)": treso_actif},
                    {"Poste ACTIF": "TOTAL ACTIF", "Montant (FCFA)": total_actif}
                ]), use_container_width=True)
            with b_col2:
                st.dataframe(pd.DataFrame([
                    {"Poste PASSIF": "Capitaux Propres & Résultat (Classe 1 + Résultat)", "Montant (FCFA)": capitaux_propres},
                    {"Poste PASSIF": "Dettes Fournisseurs, Fiscales & Sociales (Classe 4)", "Montant (FCFA)": dettes_passif},
                    {"Poste PASSIF": "Trésorerie-Passif / Découverts (Classe 5)", "Montant (FCFA)": treso_passif},
                    {"Poste PASSIF": "TOTAL PASSIF", "Montant (FCFA)": total_passif}
                ]), use_container_width=True)
