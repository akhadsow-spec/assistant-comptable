import streamlit as st
import pandas as pd
import pdfplumber
import io

st.set_page_config(page_title="Assistant Comptable Universel SYSCOHADA", layout="wide")

st.title("📊 Assistant Comptable Universel : Rapprochement & TVA")
st.markdown("Outil d'aide pas-à-pas pour le rapprochement bancaire (toutes banques, tous logiciels) et la déclaration de TVA.")

def lire_pdf_bancaire(fichier_pdf):
    toutes_lignes = []
    with pdfplumber.open(fichier_pdf) as pdf:
        for page in pdf.pages:
            tableaux = page.extract_tables()
            for tab in tableaux:
                for ligne in tab:
                    ligne_propre = [cell.replace('\n', ' ').strip() if cell else '' for cell in ligne]
                    if any(ligne_propre):
                        toutes_lignes.append(ligne_propre)
    if not toutes_lignes:
        return pd.DataFrame()
    max_cols = max(len(l) for l in toutes_lignes)
    lignes_norm = [l + [''] * (max_cols - len(l)) for l in toutes_lignes]
    df = pd.DataFrame(lignes_norm[1:], columns=lignes_norm[0])
    return df

def nettoyer_montant(val):
    if pd.isna(val) or str(val).strip() in ['', '-', 'None', 'nan']:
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

def conseiller_ecriture_syscohada(libelle, montant, source):
    lib = str(libelle).lower()
    if source == "Banque uniquement":
        if any(mot in lib for mot in ["frais", "commission", "tenue", "com ", "service"]):
            return "💡 Frais bancaires non comptabilisés → Passer : Débit 631 (Frais bancaires) + 4454 (TVA récupérable) / Crédit 521 (Banque)."
        elif any(mot in lib for mot in ["agio", "interet", "intérêt", "decouvert"]):
            return "💡 Agios / Intérêts débiteurs → Passer : Débit 674 (Autres intérêts) / Crédit 521 (Banque)."
        elif any(mot in lib for mot in ["virement", "vir ", "remise", "encaissement", "versement"]):
            return "💡 Encaissement reçu en banque non saisi en compta → Vérifier le client et passer : Débit 521 (Banque) / Crédit 411 (Clients)."
        elif any(mot in lib for mot in ["prelevement", "prélèvement", "facture", "sde", "senelec", "sonatel", "orange"]):
            return "💡 Prélèvement automatique non saisi → Passer : Débit 605/628 (Charge concernée) / Crédit 521 (Banque)."
        else:
            return "💡 Opération passée en banque mais absente du logiciel → Vérifier la pièce justificative et régulariser le compte 521."
    else:
        if any(mot in lib for mot in ["cheque", "chèque", "chq"]):
            return "⏳ Chèque émis en compta mais pas encore encaissé par le bénéficiaire (à maintenir en rapprochement)."
        elif any(mot in lib for mot in ["remise", "versement", "espece", "espèce"]):
            return "⏳ Remise en cours d'encaissement par la banque (vérifier sur le relevé du mois suivant)."
        else:
            return "⚠️ Écriture saisie en comptabilité introuvable sur le relevé : vérifier s'il n'y a pas une erreur de montant, de date ou un doublon."

onglet1, onglet2 = st.tabs(["🏦 1. Rapprochement Bancaire Universel", "🧾 2. Préparation Déclaration TVA (18 %)"])

with onglet1:
    st.header("Rapprochement Bancaire Automatique (Toutes banques & Tous logiciels)")
    
    col_b, col_c = st.columns(2)
    with col_b:
        st.subheader("Étape A : Relevé Bancaire")
        fichier_banque = st.file_uploader("Importer le relevé (PDF, Excel ou CSV)", type=["pdf", "xlsx", "xls", "csv"], key="banque")
    with col_c:
        st.subheader("Étape B : Journal de Banque (Logiciel Comptable)")
        fichier_compta = st.file_uploader("Importer l'export comptable (Excel ou CSV)", type=["xlsx", "xls", "csv"], key="compta")

    if fichier_banque and fichier_compta:
        if fichier_banque.name.endswith('.pdf'):
            df_banque = lire_pdf_bancaire(fichier_banque)
            if df_banque.empty:
                st.error("Aucun tableau lisible détecté dans ce PDF. S'il s'agit d'un PDF scanné (image), exportez-le d'abord en Excel ou CSV depuis votre banque en ligne.")
        elif fichier_banque.name.endswith('.csv'):
            df_banque = pd.read_csv(fichier_banque, sep=None, engine='python')
        else:
            df_banque = pd.read_excel(fichier_banque)

        if fichier_compta.name.endswith('.csv'):
            df_compta = pd.read_csv(fichier_compta, sep=None, engine='python')
        else:
            df_compta = pd.read_excel(fichier_compta)

        if not df_banque.empty and not df_compta.empty:
            st.divider()
            st.subheader("Étape C : Associer les colonnes (Universel tous logiciels / banques)")
            st.info("Sélectionnez simplement à quoi correspond chaque colonne dans vos deux fichiers.")

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Colonnes du Relevé Bancaire**")
                cols_b = list(df_banque.columns)
                b_date = st.selectbox("Date (Banque)", cols_b, index=0)
                b_lib = st.selectbox("Libellé / Opération (Banque)", cols_b, index=min(1, len(cols_b)-1))
                b_deb = st.selectbox("Débit / Sortie (Banque)", cols_b, index=min(2, len(cols_b)-1))
                b_cred = st.selectbox("Crédit / Entrée (Banque)", cols_b, index=min(3, len(cols_b)-1))

            with c2:
                st.markdown("**Colonnes du Journal Comptable**")
                cols_c = list(df_compta.columns)
                c_date = st.selectbox("Date (Compta)", cols_c, index=0)
                c_lib = st.selectbox("Libellé (Compta)", cols_c, index=min(1, len(cols_c)-1))
                c_deb = st.selectbox("Débit Compta (Entrée en 521)", cols_c, index=min(2, len(cols_c)-1))
                c_cred = st.selectbox("Crédit Compta (Sortie en 521)", cols_c, index=min(3, len(cols_c)-1))

            if st.button("🚀 Lancer le Rapprochement Automatique", type="primary"):
                banque_norm = pd.DataFrame()
                banque_norm['Date'] = df_banque[b_date].astype(str)
                banque_norm['Libellé'] = df_banque[b_lib].astype(str)
                banque_norm['Débit_B'] = df_banque[b_deb].apply(nettoyer_montant)
                banque_norm['Crédit_B'] = df_banque[b_cred].apply(nettoyer_montant)
                banque_norm = banque_norm[(banque_norm['Débit_B'] > 0) | (banque_norm['Crédit_B'] > 0)].copy()

                compta_norm = pd.DataFrame()
                compta_norm['Date'] = df_compta[c_date].astype(str)
                compta_norm['Libellé'] = df_compta[c_lib].astype(str)
                compta_norm['Débit_C'] = df_compta[c_deb].apply(nettoyer_montant)
                compta_norm['Crédit_C'] = df_compta[c_cred].apply(nettoyer_montant)
                compta_norm = compta_norm[(compta_norm['Débit_C'] > 0) | (compta_norm['Crédit_C'] > 0)].copy()

                banque_norm['Rapproché'] = False
                compta_norm['Rapproché'] = False
                correspondances = []

                for idx_b, row_b in banque_norm.iterrows():
                    for idx_c, row_c in compta_norm.iterrows():
                        if not compta_norm.at[idx_c, 'Rapproché']:
                            if row_b['Crédit_B'] > 0 and abs(row_b['Crédit_B'] - row_c['Débit_C']) < 1:
                                banque_norm.at[idx_b, 'Rapproché'] = True
                                compta_norm.at[idx_c, 'Rapproché'] = True
                                correspondances.append({
                                    'Date Banque': row_b['Date'],
                                    'Libellé Banque': row_b['Libellé'],
                                    'Date Compta': row_c['Date'],
                                    'Libellé Compta': row_c['Libellé'],
                                    'Sens': 'Encaissement (+)',
                                    'Montant': row_b['Crédit_B']
                                })
                                break
                            elif row_b['Débit_B'] > 0 and abs(row_b['Débit_B'] - row_c['Crédit_C']) < 1:
                                banque_norm.at[idx_b, 'Rapproché'] = True
                                compta_norm.at[idx_c, 'Rapproché'] = True
                                correspondances.append({
                                    'Date Banque': row_b['Date'],
                                    'Libellé Banque': row_b['Libellé'],
                                    'Date Compta': row_c['Date'],
                                    'Libellé Compta': row_c['Libellé'],
                                    'Sens': 'Décaissement (-)',
                                    'Montant': row_b['Débit_B']
                                })
                                break

                non_rappro_banque = banque_norm[~banque_norm['Rapproché']].copy()
                non_rappro_compta = compta_norm[~compta_norm['Rapproché']].copy()

                if not non_rappro_banque.empty:
                    non_rappro_banque['Montant'] = non_rappro_banque['Débit_B'] + non_rappro_banque['Crédit_B']
                    non_rappro_banque['Sens Banque'] = non_rappro_banque.apply(lambda r: 'Débit (Sortie)' if r['Débit_B'] > 0 else 'Crédit (Entrée)', axis=1)
                    non_rappro_banque['Conseil Comptable SYSCOHADA'] = non_rappro_banque.apply(
                        lambda r: conseiller_ecriture_syscohada(r['Libellé'], r['Montant'], "Banque uniquement"), axis=1
                    )

                if not non_rappro_compta.empty:
                    non_rappro_compta['Montant'] = non_rappro_compta['Débit_C'] + non_rappro_compta['Crédit_C']
                    non_rappro_compta['Sens Compta'] = non_rappro_compta.apply(lambda r: 'Débit (Entrée)' if r['Débit_C'] > 0 else 'Crédit (Sortie)', axis=1)
                    non_rappro_compta['Analyse & Action'] = non_rappro_compta.apply(
                        lambda r: conseiller_ecriture_syscohada(r['Libellé'], r['Montant'], "Compta uniquement"), axis=1
                    )

                st.divider()
                m1, m2, m3 = st.columns(3)
                m1.metric("✅ Opérations Rapprochées", len(correspondances))
                m2.metric("🏦 Écarts côté Banque (à régulariser)", len(non_rappro_banque))
                m3.metric("💻 Écarts côté Compta (en circulation)", len(non_rappro_compta))

                st.subheader("1. Opérations en Banque absentes de la Comptabilité (Actions requises)")
                if non_rappro_banque.empty:
                    st.success("Aucune opération en suspens côté banque !")
                else:
                    st.dataframe(non_rappro_banque[['Date', 'Libellé', 'Sens Banque', 'Montant', 'Conseil Comptable SYSCOHADA']], use_container_width=True)

                st.subheader("2. Opérations en Comptabilité absentes du Relevé Bancaire")
                if non_rappro_compta.empty:
                    st.success("Aucune opération en suspens côté comptabilité !")
                else:
                    st.dataframe(non_rappro_compta[['Date', 'Libellé', 'Sens Compta', 'Montant', 'Analyse & Action']], use_container_width=True)

                with st.expander("Voir le détail des opérations déjà rapprochées"):
                    st.dataframe(pd.DataFrame(correspondances), use_container_width=True)

                buffer = io.BytesIO()
                with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                    pd.DataFrame(correspondances).to_excel(writer, sheet_name='Rapprochés', index=False)
                    if not non_rappro_banque.empty:
                        non_rappro_banque[['Date', 'Libellé', 'Sens Banque', 'Montant', 'Conseil Comptable SYSCOHADA']].to_excel(writer, sheet_name='Ecarts_Banque', index=False)
                    if not non_rappro_compta.empty:
                        non_rappro_compta[['Date', 'Libellé', 'Sens Compta', 'Montant', 'Analyse & Action']].to_excel(writer, sheet_name='Ecarts_Compta', index=False)

                st.download_button(
                    label="📥 Télécharger l'État de Rapprochement Complet (Excel)",
                    data=buffer.getvalue(),
                    file_name="Etat_Rapprochement_Bancaire.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

with onglet2:
    st.header("Assistant de Préparation de la Déclaration de TVA (SYSCOHADA - 18 %)")
    st.write("Importez la **Balance Générale** ou le **Grand Livre** extrait de votre logiciel comptable pour calculer automatiquement votre déclaration.")

    fichier_tva = st.file_uploader("Importer la Balance ou le Grand Livre (Excel ou CSV)", type=["xlsx", "xls", "csv"], key="tva")
    credit_anterieur = st.number_input("Crédit de TVA du mois précédent à reporter (en FCFA)", min_value=0.0, value=0.0, step=1000.0)

    if fichier_tva:
        if fichier_tva.name.endswith('.csv'):
            df_tva = pd.read_csv(fichier_tva, sep=None, engine='python')
        else:
            df_tva = pd.read_excel(fichier_tva)

        cols_t = list(df_tva.columns)
        tc1, tc2, tc3, tc4 = st.columns(4)
        with tc1:
            col_compte = st.selectbox("Colonne Numéro de Compte", cols_t, index=0)
        with tc2:
            col_intitule = st.selectbox("Colonne Intitulé / Libellé", cols_t, index=min(1, len(cols_t)-1))
        with tc3:
            col_t_deb = st.selectbox("Colonne Débit (ou Solde Débiteur)", cols_t, index=min(2, len(cols_t)-1))
        with tc4:
            col_t_cred = st.selectbox("Colonne Crédit (ou Solde Créditeur)", cols_t, index=min(3, len(cols_t)-1))

        if st.button("🧮 Calculer la Déclaration de TVA", type="primary"):
            df_tva['Compte_Str'] = df_tva[col_compte].astype(str).str.strip()
            df_tva['Mnt_Debit'] = df_tva[col_t_deb].apply(nettoyer_montant)
            df_tva['Mnt_Credit'] = df_tva[col_t_cred].apply(nettoyer_montant)

            lignes_443 = df_tva[df_tva['Compte_Str'].str.startswith('443')]
            lignes_445 = df_tva[df_tva['Compte_Str'].str.startswith('445')]
            lignes_ca = df_tva[df_tva['Compte_Str'].str.startswith('70')]

            tva_collectee = (lignes_443['Mnt_Credit'] - lignes_443['Mnt_Debit']).sum()
            tva_deductible = (lignes_445['Mnt_Debit'] - lignes_445['Mnt_Credit']).sum()
            ca_ht = (lignes_ca['Mnt_Credit'] - lignes_ca['Mnt_Debit']).sum()

            tva_brute = tva_collectee - tva_deductible
            tva_nette = tva_brute - credit_anterieur

            st.divider()
            k1, k2, k3 = st.columns(3)
            k1.metric("TVA Collectée (Comptes 443)", f"{tva_collectee:,.0f} FCFA".replace(",", " "))
            k2.metric("TVA Déductible (Comptes 445)", f"{tva_deductible:,.0f} FCFA".replace(",", " "))
            k3.metric("Chiffre d'Affaires HT (Comptes 70)", f"{ca_ht:,.0f} FCFA".replace(",", " "))

            if ca_ht > 0:
                tva_theorique = ca_ht * 0.18
                ecart_tva = abs(tva_theorique - tva_collectee)
                if ecart_tva > 100:
                    st.warning(f"⚠️ **Point de vigilance :** 18 % de votre CA HT ({ca_ht:,.0f} FCFA) donne **{tva_theorique:,.0f} FCFA**, alors que votre compte 443 affiche **{tva_collectee:,.0f} FCFA**. Vérifiez si vous avez des ventes exonérées de TVA ou des encaissements d'acomptes.".replace(",", " "))
                else:
                    st.success("✅ **Cohérence validée :** Votre TVA collectée correspond exactement à 18 % de votre Chiffre d'Affaires HT.")

            st.subheader("Résultat de la Déclaration")
            if tva_nette > 0:
                st.error(f"💰 **TVA NETTE À PAYER : {tva_nette:,.0f} FCFA** (À déclarer et payer avant le 15 du mois suivant)".replace(",", " "))
                st.info("📝 **Écriture de centralisation à passer en fin de mois :** Débit 443 (TVA facturée) / Crédit 445 (TVA récupérable) + Crédit 4441 (État, TVA due).")
            else:
                credit_a_reporter = abs(tva_nette)
                st.success(f"🟢 **CRÉDIT DE TVA À REPORTER : {credit_a_reporter:,.0f} FCFA** (Aucun paiement à effectuer ce mois-ci)".replace(",", " "))
                st.info("📝 **Écriture de centralisation à passer en fin de mois :** Débit 443 (TVA facturée) + Débit 4449 (État, crédit de TVA à reporter) / Crédit 445 (TVA récupérable).")
