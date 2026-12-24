import streamlit as st
import pandas as pd
from datetime import datetime

def afficher(ctx):
    dos = ctx["dos"]
    lire_un_fichier = ctx["lire_un_fichier"]
    trouver_index_colonne = ctx["trouver_index_colonne"]
    nettoyer_montant = ctx["nettoyer_montant"]
    enregistrer_operation_comptable = ctx["enregistrer_operation_comptable"]
    creer_titre_ouvert = ctx["creer_titre_ouvert"]

    if "checklist_mensuelle" not in st.session_state:
        st.session_state["checklist_mensuelle"] = {
            "1. Collecte 100 % des pièces (Relevés, Caisse, Achats, Ventes, Paie)": False,
            "2. Équilibre strict du Journal Général Central (Débit = Crédit)": False,
            "3. Rapprochement bancaire de chaque banque à 0 FCFA d'écart": False,
            "4. Contrôle physique de la Caisse (Solde 571 jamais négatif)": False,
            "5. Lettrage des comptes Clients (411) & relance impayés": False,
            "6. Audit des comptes Fournisseurs (401) & échéancier": False,
            "7. Preuve de cohérence TVA (CA HT x 18 % = Compte 443)": False,
            "8. Calcul & déclaration des retenues à la source (BRS 5 % / BNC 7,5 %)": False,
            "9. Bouclage Paie & charges sociales (IPRES/CSS ou CNPS/FDFP)": False,
            "10. Sauvegarde Dossier (.xlsx) & Note de Synthèse Direction (PDF)": False
        }

    sp1_1, sp1_2, sp1_3 = st.tabs([
        "🚀 1.1 Ouverture / Reprise Exercice",
        "📒 1.2 Journal Central & Balance Générale",
        "✅ 1.3 Checklist Contrôle Mensuel (10 pts)"
    ])

    with sp1_1:
        if dos["regime_depart"] == "Démarrage à zéro (Transition Informel -> Formel)":
            st.subheader("🚀 Démarrage à Zéro : Établissement du Bilan d'Ouverture Initial (SYSCOHADA)")
            st.info("💡 Saisissez l'inventaire physique et financier réel au jour du démarrage. L'application calcule automatiquement le Capital Initial (Compte 103 / 101) et génère l'écriture d'ouverture équilibrée.")
            c_act, c_pas = st.columns(2)
            with c_act:
                st.markdown("**1. Inventaire de l'Actif (Ce que l'entreprise possède)**")
                val_immo = st.number_input("Locaux, Véhicules & Matériels (Compte 23/24) :", min_value=0.0, step=100000.0, key="init_immo")
                val_stock = st.number_input("Stock de marchandises inventorié (Compte 31) :", min_value=0.0, step=50000.0, key="init_stock")
                val_creances = st.number_input("Créances clients à recouvrer (Compte 411) :", min_value=0.0, step=50000.0, key="init_creances")
                val_banque = st.number_input("Solde réel en Banque (Compte 521) :", min_value=0.0, step=50000.0, key="init_banque")
                bq_init_choisie = st.selectbox("Banque abritant ce solde initial :", st.session_state["liste_banques_caisses"], key="bq_init_sel")
                val_caisse = st.number_input("Espèces en Caisse / Coffre (Compte 571) :", min_value=0.0, step=10000.0, key="init_caisse")
            with c_pas:
                st.markdown("**2. Inventaire des Dettes (Ce que l'entreprise doit)**")
                val_fourn = st.number_input("Dettes Fournisseurs à payer (Compte 401) :", min_value=0.0, step=50000.0, key="init_fourn")
                val_emprunt = st.number_input("Emprunts bancaires / Dettes fin. (Compte 162) :", min_value=0.0, step=100000.0, key="init_emp")
                compte_cap = st.selectbox("Forme juridique / Compte Capital :", ["103 - Capital personnel (Entreprise Individuelle)", "101 - Capital social (SARL / SUARL / SA)"], key="init_cap_type")

                tot_actif_init = val_immo + val_stock + val_creances + val_banque + val_caisse
                tot_dettes_init = val_fourn + val_emprunt
                capital_calcule = tot_actif_init - tot_dettes_init

                st.metric("Total Actif Inventorié", f"{tot_actif_init:,.0f} FCFA".replace(",", " "))
                st.metric("Capital Initial Calculé (Actif - Dettes)", f"{capital_calcule:,.0f} FCFA".replace(",", " "))

            if st.button("✅ Générer l'Écriture d'Ouverture (Journal AN)", type="primary", key="btn_gen_init"):
                if tot_actif_init <= 0:
                    st.warning("Veuillez saisir au moins un élément d'actif supérieur à 0 FCFA.")
                else:
                    num_cap = compte_cap.split(" - ")[0]
                    dt_op = dos.get("date_reprise", datetime.today().strftime("%Y-%m-%d"))
                    cpt_bq_init = bq_init_choisie.split(" - ")[0]
                    postes = [
                        ("241000", "Matériel, mobilier & équipements initiaux", val_immo, 0.0, "Ouverture"),
                        ("311000", "Stock initial de marchandises inventorié", val_stock, 0.0, "Ouverture"),
                        ("411000", "Créances clients reprises à l'ouverture", val_creances, 0.0, "Ouverture"),
                        (cpt_bq_init, f"Solde initial {bq_init_choisie}", val_banque, 0.0, bq_init_choisie),
                        ("57100", "Espèces en caisse à l'ouverture", val_caisse, 0.0, "57100 - Caisse Principale Espèces"),
                        ("401000", "Dettes fournisseurs reprises à l'ouverture", 0.0, val_fourn, "Ouverture"),
                        ("162000", "Emprunts et dettes financières à l'ouverture", 0.0, val_emprunt, "Ouverture"),
                    ]
                    for cpt, lib, deb, cred, mt in postes:
                        if deb > 0 or cred > 0:
                            enregistrer_operation_comptable([{"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": cpt, "Libelle": lib, "Debit": deb, "Credit": cred}], mt)
                    if capital_calcule >= 0:
                        enregistrer_operation_comptable([{"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": f"{num_cap}000", "Libelle": "Capital initial d'ouverture (Inventaire)", "Debit": 0.0, "Credit": capital_calcule}], "Ouverture")
                    else:
                        enregistrer_operation_comptable([{"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": f"{num_cap}000", "Libelle": "Situation nette initiale débitrice", "Debit": abs(capital_calcule), "Credit": 0.0}], "Ouverture")
                    if val_creances > 0:
                        creer_titre_ouvert("Client (411)", "OUV-CLI-001", "Clients Repris à l'Ouverture", dt_op, 30, val_creances)
                    if val_fourn > 0:
                        creer_titre_ouvert("Fournisseur (401)", "OUV-FRN-001", "Fournisseurs Repris à l'Ouverture", dt_op, 30, val_fourn)
                    st.success("✅ Bilan d'ouverture (Journal AN) généré et créances/dettes ouvertes enregistrées !")
        else:
            st.subheader("📥 Reprise de Comptabilité Existante en Cours d'Exercice (Import Balance)")
            f_rep_bal = st.file_uploader("Charger la Balance de reprise (Excel / CSV / PDF)", type=["xlsx", "xls", "csv", "pdf"], key="up_bal_reprise")
            if f_rep_bal is not None:
                df_rep = lire_un_fichier(f_rep_bal)
                if not df_rep.empty:
                    st.dataframe(df_rep.head(10), use_container_width=True)
                    cols_r = list(df_rep.columns)
                    cr1, cr2, cr3, cr4 = st.columns(4)
                    with cr1:
                        col_c_rep = st.selectbox("Colonne Compte :", cols_r, index=trouver_index_colonne(cols_r, ["compte", "num"], 0), key="rep_c")
                    with cr2:
                        col_l_rep = st.selectbox("Colonne Intitulé :", cols_r, index=trouver_index_colonne(cols_r, ["libelle", "intitule", "nom"], 1), key="rep_l")
                    with cr3:
                        col_d_rep = st.selectbox("Colonne Solde Débit :", cols_r, index=trouver_index_colonne(cols_r, ["debit", "débit"], 2), key="rep_d")
                    with cr4:
                        col_cr_rep = st.selectbox("Colonne Solde Crédit :", cols_r, index=trouver_index_colonne(cols_r, ["credit", "crédit"], 3), key="rep_cr")

                    if st.button("🚀 Importer ces À-Nouveaux dans le Journal Central", type="primary", key="btn_imp_rep"):
                        lignes_rep = []
                        dt_op = dos.get("date_reprise", datetime.today().strftime("%Y-%m-%d"))
                        for _, row in df_rep.iterrows():
                            cpt_val = str(row[col_c_rep]).strip()
                            if cpt_val and cpt_val[0].isdigit():
                                d_v = nettoyer_montant(row[col_d_rep])
                                c_v = nettoyer_montant(row[col_cr_rep])
                                if d_v > 0 or c_v > 0:
                                    lignes_rep.append({
                                        "Date": dt_op, "Journal": "AN", "Piece": "REP-001",
                                        "Compte": cpt_val, "Libelle": f"Reprise : {str(row[col_l_rep]).strip()}",
                                        "Debit": d_v, "Credit": c_v
                                    })
                        if lignes_rep:
                            enregistrer_operation_comptable(lignes_rep, "Reprise AN")
                            st.success(f"✅ {len(lignes_rep)} lignes d'à-nouveaux injectées dans le Journal Central !")

    with sp1_2:
        st.subheader("📒 Journal Général Central & Balance Générale Temps Réel")
        jc = st.session_state["journal_central"]
        if jc.empty:
            st.warning("Le Journal Central de ce dossier est vide pour l'instant.")
        else:
            filtre_mode = st.selectbox("Filtrer les écritures par Banque / Caisse / Journal :", ["Toutes les écritures"] + sorted(jc["Mode_Tresorerie"].dropna().unique().tolist()))
            jc_view = jc if filtre_mode == "Toutes les écritures" else jc[jc["Mode_Tresorerie"] == filtre_mode]

            tot_d_jc = jc_view["Debit"].sum()
            tot_c_jc = jc_view["Credit"].sum()
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Débit Affiché", f"{tot_d_jc:,.0f} FCFA".replace(",", " "))
            m2.metric("Total Crédit Affiché", f"{tot_c_jc:,.0f} FCFA".replace(",", " "))
            m3.metric("Contrôle Équilibre (Écart)", f"{(tot_d_jc - tot_c_jc):,.0f} FCFA".replace(",", " "))

            t_jc, t_bg = st.tabs(["📜 Journal Général Central", "⚖️ Balance Générale SYSCOHADA"])
            with t_jc:
                st.dataframe(jc_view, use_container_width=True)
                if st.button("🗑️ Vider le Journal Central", key="btn_clear_jc"):
                    st.session_state["journal_central"] = pd.DataFrame(columns=["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit", "Mode_Tresorerie"])
                    st.rerun()
            with t_bg:
                bg = jc.groupby("Compte", as_index=False).agg({"Libelle": "first", "Debit": "sum", "Credit": "sum"})
                bg["Solde Debiteur"] = (bg["Debit"] - bg["Credit"]).clip(lower=0)
                bg["Solde Crediteur"] = (bg["Credit"] - bg["Debit"]).clip(lower=0)
                st.dataframe(bg, use_container_width=True)

    with sp1_3:
        st.subheader("✅ Checklist de Contrôle Mensuel Senior (SYSCOHADA)")
        nb_ok_chk = 0
        for item_chk, val_chk in st.session_state["checklist_mensuelle"].items():
            st.session_state["checklist_mensuelle"][item_chk] = st.checkbox(item_chk, value=val_chk, key=f"chk_{item_chk[:3]}")
            if st.session_state["checklist_mensuelle"][item_chk]:
                nb_ok_chk += 1
        st.progress(nb_ok_chk / 10.0)
        st.info(f"Progression de la clôture mensuelle : **{nb_ok_chk} / 10 contrôles validés**.")
