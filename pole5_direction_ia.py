import streamlit as st
import pandas as pd
from fpdf import FPDF
from datetime import datetime

def analyser_balance_importee(df, col_cpt, col_deb, col_cred, nettoyer_montant):
    masses = {
        "capitaux": 0.0, "dettes_fin": 0.0, "immo_brut": 0.0, "amort": 0.0,
        "stocks": 0.0, "clients": 0.0, "fournisseurs": 0.0, "etat_social": 0.0,
        "treso_actif": 0.0, "treso_passif": 0.0, "caisse": 0.0, "attente_47": 0.0,
        "achats_ext": 0.0, "charges_pers": 0.0, "dotations": 0.0, "frais_fin": 0.0,
        "impots_res": 0.0, "ca_ventes": 0.0, "autres_prod": 0.0, "tot_d": 0.0, "tot_c": 0.0
    }
    anomalies_tenue = []
    for _, r in df.iterrows():
        cpt = str(r[col_cpt]).strip()
        if not cpt or not cpt[0].isdigit():
            continue
        d = nettoyer_montant(r[col_deb])
        c = nettoyer_montant(r[col_cred])
        masses["tot_d"] += d
        masses["tot_c"] += c
        solde_d = d - c
        solde_c = c - d

        if cpt.startswith(("10", "11", "12", "13", "14")): masses["capitaux"] += solde_c
        elif cpt.startswith(("16", "17", "18")): masses["dettes_fin"] += solde_c
        elif cpt.startswith("28"):
            masses["amort"] += solde_c
            if solde_d > 1:
                anomalies_tenue.append(f"🔴 Compte d'amortissement `{cpt}` débiteur ({solde_d:,.0f} FCFA) — sens anormal.".replace(",", " "))
        elif cpt.startswith("2"): masses["immo_brut"] += solde_d
        elif cpt.startswith("3"): masses["stocks"] += solde_d
        elif cpt.startswith("41"):
            masses["clients"] += max(0.0, solde_d)
            if solde_c > 1000:
                anomalies_tenue.append(f"🟠 Compte client `{cpt}` créditeur de {solde_c:,.0f} FCFA (avances non lettrées).".replace(",", " "))
        elif cpt.startswith("40"):
            masses["fournisseurs"] += max(0.0, solde_c)
            if solde_d > 1000:
                anomalies_tenue.append(f"🟠 Compte fournisseur `{cpt}` débiteur de {solde_d:,.0f} FCFA (double paiement potentiel).".replace(",", " "))
        elif cpt.startswith(("42", "43", "44")): masses["etat_social"] += solde_c
        elif cpt.startswith("47"): masses["attente_47"] += abs(solde_d)
        elif cpt.startswith("57"):
            masses["caisse"] += solde_d
            if solde_d >= 0: masses["treso_actif"] += solde_d
            else:
                masses["treso_passif"] += abs(solde_d)
                anomalies_tenue.append(f"🔴 **ANOMALIE FISCALE MAJEURE** : Compte Caisse `{cpt}` créditeur de {solde_d:,.0f} FCFA (interdit OHADA).".replace(",", " "))
        elif cpt.startswith(("52", "53", "54")):
            if solde_d >= 0: masses["treso_actif"] += solde_d
            else: masses["treso_passif"] += abs(solde_d)
        elif cpt.startswith(("60", "61", "62", "63", "64", "65")): masses["achats_ext"] += solde_d
        elif cpt.startswith("66"): masses["charges_pers"] += solde_d
        elif cpt.startswith("67"): masses["frais_fin"] += solde_d
        elif cpt.startswith("68"): masses["dotations"] += solde_d
        elif cpt.startswith("89"): masses["impots_res"] += solde_d
        elif cpt.startswith("70"): masses["ca_ventes"] += solde_c
        elif cpt.startswith(("71", "72", "73", "75", "77", "78")): masses["autres_prod"] += solde_c

    if abs(masses["tot_d"] - masses["tot_c"]) >= 1:
        anomalies_tenue.insert(0, f"🔴 **DÉSÉQUILIBRE CRITIQUE** : Débit ({masses['tot_d']:,.0f}) ≠ Crédit ({masses['tot_c']:,.0f}).".replace(",", " "))
    if masses["attente_47"] > 0:
        anomalies_tenue.append(f"🟠 Comptes d'attente (`47`) non soldés pour {masses['attente_47']:,.0f} FCFA.".replace(",", " "))
    return masses, anomalies_tenue

def analyser_sans_compta_releves(df_rel, col_lib, col_deb, col_cred, total_factures_clients, total_factures_achats, nettoyer_montant):
    encaissements, decaissements, frais_caches, retraits_non_justifies = 0.0, 0.0, 0.0, 0.0
    for _, r in df_rel.iterrows():
        lib = str(r[col_lib]).lower()
        if any(m in lib for m in ["solde", "total", "report"]):
            continue
        sortie = nettoyer_montant(r[col_deb])
        entree = nettoyer_montant(r[col_cred])
        encaissements += entree
        decaissements += sortie
        if sortie > 0:
            if any(m in lib for m in ["frais", "agio", "commission", "cion", "tob", "tenue", "retrait", "interet"]):
                frais_caches += sortie
            elif any(m in lib for m in ["espece", "espèces", "divers", "cheque", "chèque", "sans lib"]):
                retraits_non_justifies += sortie

    creances_dehors = max(0.0, total_factures_clients - encaissements)
    achats_non_couvert = max(0.0, decaissements - total_factures_achats - frais_caches)
    perte_estimee = frais_caches + creances_dehors + round(achats_non_couvert * 0.15, 0)
    return {
        "encaissements": encaissements,
        "decaissements": decaissements,
        "flux_net": encaissements - decaissements,
        "frais_caches": frais_caches,
        "creances_dehors": creances_dehors,
        "achats_non_justifies": achats_non_couvert,
        "perte_estimee": perte_estimee
    }

def afficher(ctx):
    pays_actif = ctx["pays_actif"]
    dos = ctx["dos"]
    lire_un_fichier = ctx["lire_un_fichier"]
    lire_plusieurs_fichiers = ctx["lire_plusieurs_fichiers"]
    trouver_index_colonne = ctx["trouver_index_colonne"]
    nettoyer_montant = ctx["nettoyer_montant"]
    nettoyer_texte_pdf = ctx["nettoyer_texte_pdf"]

    sp5_1, sp5_2, sp5_3, sp5_4 = st.tabs([
        "📊 5.1 Diagnostic Financier (Avec ou Sans Compta) & Prévisions",
        "📞 5.2 Recouvrement Universel (OHADA / CIMA)",
        "🤖 5.3 Copilote IA & Audit SYSCOHADA",
        "🔔 5.4 Veille & Mises à Jour (Validation)"
    ])

    with sp5_1:
        st.subheader("📊 Diagnostic Financier Pointu, Détection de Pertes & Prévisions 3 Ans")
        mode_src_ana = st.radio("Situation comptable du client :", [
            "🚀 Client SANS comptabilité (Analyse à partir de Relevés Bancaires / Wave / OM + Factures)",
            "📂 Client AVEC comptabilité (Import Balance Générale / Bilan / Résultat Excel, CSV, PDF)",
            "🔄 Dossier en cours dans l'application (Journal Central)"
        ])

        masses = None
        anomalies_tenue = []

        if "SANS comptabilité" in mode_src_ana:
            st.info("💡 **Mode Conviction Informel → Formel :** Importez simplement les relevés bancaires (ou Wave/OM) et les factures disponibles du commerçant. L'outil révèle immédiatement **l'argent perdu** et les fuites de cash.")
            sc1, sc2 = st.columns(2)
            with sc1:
                f_rels = st.file_uploader("1. Relevé(s) Bancaire(s) / Wave / Orange Money (PDF, Excel, CSV) :", type=["pdf", "xlsx", "xls", "csv", "txt"], accept_multiple_files=True, key="up_rel_inf5")
            with sc2:
                tot_fact_cli_inf = st.number_input("2. Total Factures / Carnets Ventes Clients connus (FCFA) :", min_value=0.0, value=18500000.0, step=500000.0, key="fc_inf5")
                tot_fact_frn_inf = st.number_input("3. Total Factures Achats Fournisseurs retrouvées (FCFA) :", min_value=0.0, value=9200000.0, step=500000.0, key="ff_inf5")

            if f_rels:
                df_rels = lire_plusieurs_fichiers(f_rels)
                if not df_rels.empty:
                    cr_i = list(df_rels.columns)
                    ic1, ic2, ic3 = st.columns(3)
                    with ic1:
                        c_lib_i = st.selectbox("Colonne Libellé / Motif :", cr_i, index=trouver_index_colonne(cr_i, ["libelle", "libellé", "description", "operation"], 1), key="cli_i5")
                    with ic2:
                        c_deb_i = st.selectbox("Colonne Sortie / Débit :", cr_i, index=trouver_index_colonne(cr_i, ["debit", "débit", "sortie"], 2), key="deb_i5")
                    with ic3:
                        c_cred_i = st.selectbox("Colonne Entrée / Crédit :", cr_i, index=trouver_index_colonne(cr_i, ["credit", "crédit", "entree"], 3), key="crd_i5")

                    res_inf = analyser_sans_compta_releves(df_rels, c_lib_i, c_deb_i, c_cred_i, tot_fact_cli_inf, tot_fact_frn_inf, nettoyer_montant)
                    st.divider()
                    st.error(f"🚨 **ALERTE FINANCIÈRE : Vous avez potentiellement perdu ou immobilisé {res_inf['perte_estimee']:,.0f} FCFA faute de suivi comptable !**".replace(",", " "))

                    ik1, ik2, ik3, ik4 = st.columns(4)
                    ik1.metric("Encaissements Relevés", f"{res_inf['encaissements']:,.0f} FCFA".replace(",", " "))
                    ik2.metric("Frais & Agios Cachés", f"{res_inf['frais_caches']:,.0f} FCFA".replace(",", " "))
                    ik3.metric("Ventes Non Encaissées", f"{res_inf['creances_dehors']:,.0f} FCFA".replace(",", " "))
                    ik4.metric("Sorties Sans Facture", f"{res_inf['achats_non_justifies']:,.0f} FCFA".replace(",", " "))

                    df_pertes_chart = pd.DataFrame({
                        "Poste": ["Frais & Agios Cachés", "Créances Clients Dehors", "Sorties Sans Justificatif"],
                        "Montant (FCFA)": [res_inf["frais_caches"], res_inf["creances_dehors"], res_inf["achats_non_justifies"]]
                    }).set_index("Poste")
                    st.bar_chart(df_pertes_chart)

                    b_inf1, b_inf2 = st.columns(2)
                    with b_inf1:
                        if st.button("✅ Le client accepte de se structurer : Ouvrir sa Comptabilité (Journal AN)", type="primary", key="btn_conv_inf5"):
                            dt_op = dos.get("date_reprise", datetime.today().strftime("%Y-%m-%d"))
                            solde_tr_inf = max(0.0, res_inf["flux_net"])
                            cap_inf = solde_tr_inf + res_inf["creances_dehors"]
                            if solde_tr_inf > 0:
                                ctx["enregistrer_operation_comptable"]([{"Date": dt_op, "Journal": "AN", "Piece": "INIT-INF", "Compte": "52101", "Libelle": "Trésorerie initiale reconstituée", "Debit": solde_tr_inf, "Credit": 0.0}], "52101 - BOA (Bank of Africa)")
                            if res_inf["creances_dehors"] > 0:
                                ctx["enregistrer_operation_comptable"]([{"Date": dt_op, "Journal": "AN", "Piece": "INIT-INF", "Compte": "411000", "Libelle": "Créances clients à recouvrer", "Debit": res_inf["creances_dehors"], "Credit": 0.0}], "Ouverture")
                                ctx["creer_titre_ouvert"]("Client (411)", "INIT-CLI", "Créances Reconstituées", dt_op, 15, res_inf["creances_dehors"])
                            if cap_inf > 0:
                                ctx["enregistrer_operation_comptable"]([{"Date": dt_op, "Journal": "AN", "Piece": "INIT-INF", "Compte": "103000", "Libelle": "Capital initial reconstitué", "Debit": 0.0, "Credit": cap_inf}], "Ouverture")
                            st.success("🎉 Comptabilité initialisée dans le Journal Central et créances envoyées au Recouvrement !")
                    with b_inf2:
                        pdf_inf = FPDF()
                        pdf_inf.add_page()
                        pdf_inf.set_font("Helvetica", "B", 14)
                        pdf_inf.cell(0, 9, nettoyer_texte_pdf(f"DIAGNOSTIC FLASH TRESORERIE & PERTES — {dos['raison_sociale']}"), ln=True, align="C")
                        pdf_inf.ln(5)
                        pdf_inf.set_font("Helvetica", "", 10)
                        txt_inf_pdf = (
                            f"Analyse realisee sur vos releves et pieces justificatives :\n"
                            f"- Encaissements constates : {res_inf['encaissements']:,.0f} FCFA\n"
                            f"- Decaissements constates : {res_inf['decaissements']:,.0f} FCFA\n"
                            f"- Frais bancaires / agios / commissions : {res_inf['frais_caches']:,.0f} FCFA\n"
                            f"- Ventes non encore encaissees : {res_inf['creances_dehors']:,.0f} FCFA\n"
                            f"- Sorties d'argent sans facture justificative : {res_inf['achats_non_justifies']:,.0f} FCFA\n\n"
                            f"PERTE / MANQUE A GAGNER ESTIME : {res_inf['perte_estimee']:,.0f} FCFA.\n"
                            f"Recommandation : Mise en place immediate d'une comptabilite SYSCOHADA avec suivi hebdomadaire de caisse, banque et recouvrement."
                        ).replace(",", " ")
                        pdf_inf.multi_cell(0, 6, nettoyer_texte_pdf(txt_inf_pdf))
                        st.download_button("📄 Télécharger Diagnostic Choc (PDF)", data=bytes(pdf_inf.output()), file_name="Diagnostic_Pertes_Client.pdf", mime="application/pdf")

        elif "AVEC comptabilité" in mode_src_ana:
            f_etats = st.file_uploader("Charger la Balance Générale / Bilan / Résultat du client (Excel, CSV, PDF) :", type=["xlsx", "xls", "csv", "pdf"], key="up_etats_fin5")
            if f_etats is not None:
                df_et = lire_un_fichier(f_etats)
                if not df_et.empty:
                    cols_e = list(df_et.columns)
                    ec1, ec2, ec3 = st.columns(3)
                    with ec1: c_cpt_e = st.selectbox("Colonne Compte SYSCOHADA :", cols_e, index=trouver_index_colonne(cols_e, ["compte", "account", "num"], 0), key="ec_cpt")
                    with ec2: c_deb_e = st.selectbox("Colonne Débit / Actif / Charges :", cols_e, index=trouver_index_colonne(cols_e, ["debit", "débit", "actif"], 2), key="ec_deb")
                    with ec3: c_cred_e = st.selectbox("Colonne Crédit / Passif / Produits :", cols_e, index=trouver_index_colonne(cols_e, ["credit", "crédit", "passif"], 3), key="ec_cred")
                    masses, anomalies_tenue = analyser_balance_importee(df_et, c_cpt_e, c_deb_e, c_cred_e, nettoyer_montant)
        else:
            jc_cur = st.session_state["journal_central"]
            if not jc_cur.empty:
                masses, anomalies_tenue = analyser_balance_importee(jc_cur, "Compte", "Debit", "Credit", nettoyer_montant)
            else:
                st.info("Le Journal Central est vide.")

        if masses is not None:
            if "AVEC comptabilité" in mode_src_ana and f_etats is not None:
                if st.button("✅ Le client signe avec nous : Injecter cet état dans le Journal Central (AN)", type="primary", key="btn_sign_client"):
                    lignes_inj = []
                    dt_rep = dos.get("date_reprise", datetime.today().strftime("%Y-%m-%d"))
                    for _, rw in df_et.iterrows():
                        cp = str(rw[c_cpt_e]).strip()
                        if cp and cp[0].isdigit():
                            dv, cv = nettoyer_montant(rw[c_deb_e]), nettoyer_montant(rw[c_cred_e])
                            if dv > 0 or cv > 0:
                                lignes_inj.append({"Date": dt_rep, "Journal": "AN", "Piece": "REPRISE-CLIENT", "Compte": cp, "Libelle": f"Reprise auditée : Compte {cp}", "Debit": dv, "Credit": cv})
                    if lignes_inj:
                        ctx["enregistrer_operation_comptable"](lignes_inj, "Reprise Client Signé")
                        if masses["clients"] > 0: ctx["creer_titre_ouvert"]("Client (411)", "REP-CLI", "Clients Repris", dt_rep, 30, masses["clients"])
                        if masses["fournisseurs"] > 0: ctx["creer_titre_ouvert"]("Fournisseur (401)", "REP-FRN", "Fournisseurs Repris", dt_rep, 30, masses["fournisseurs"])
                        st.success(f"🎉 Dossier activé ! {len(lignes_inj)} comptes injectés dans le Journal Central.")

            score_compta = max(0, 100 - len(anomalies_tenue) * 20)
            st.divider()
            st.subheader(f"🩺 Verdict Audit Tenue Comptable : {score_compta} / 100")
            if not anomalies_tenue:
                st.success("✅ **Comptabilité saine et équilibrée.**")
            else:
                for an in anomalies_tenue: st.markdown(an)

            ca_tot = masses["ca_ventes"] + masses["autres_prod"]
            ebe = (ca_tot - masses["achats_ext"]) - masses["charges_pers"]
            res_net = ebe - masses["dotations"] - masses["frais_fin"] - masses["impots_res"]
            fr = (masses["capitaux"] + masses["dettes_fin"]) - max(0.0, masses["immo_brut"] - masses["amort"])
            bfr = (masses["stocks"] + masses["clients"]) - (masses["fournisseurs"] + masses["etat_social"])
            tn = fr - bfr

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Chiffre d'Affaires", f"{ca_tot:,.0f} FCFA".replace(",", " "))
            k2.metric("Excédent Brut (EBE)", f"{ebe:,.0f} FCFA".replace(",", " "))
            k3.metric("Résultat Net", f"{res_net:,.0f} FCFA".replace(",", " "))
            k4.metric("Trésorerie Nette (FR-BFR)", f"{tn:,.0f} FCFA".replace(",", " "))

            st.subheader("📈 Prévisions Financières sur 3 Ans & Correctifs")
            croiss_ca = st.slider("Croissance annuelle CA visée (%) :", -10, 40, 12, key="sl_ca5")
            annees = ["Année N", "Année N+1", "Année N+2", "Année N+3"]
            prev_ca, prev_res = [ca_tot], [res_net]
            ca_c, ch_c = ca_tot, masses["achats_ext"]
            for _ in range(3):
                ca_c *= (1 + croiss_ca / 100.0)
                ch_c *= (1 + (croiss_ca - 4) / 100.0)
                prev_ca.append(round(ca_c, 0))
                prev_res.append(round(ca_c - ch_c - masses["charges_pers"] - masses["dotations"], 0))
            st.line_chart(pd.DataFrame({"Période": annees, "CA Prévisionnel": prev_ca, "Résultat Prévisionnel": prev_res}).set_index("Période"))

    with sp5_2:
        st.subheader(f"📞 Suivi des Impayés Clients, Dettes Fournisseurs & Relances — {dos['secteur']}")
        t_ouv = st.session_state["titres_ouverts"]
        if t_ouv.empty:
            st.info("Aucun titre ouvert pour le moment. Saisissez une facture en Pôle 2 ou activez un dossier en Pôle 5.1.")
        else:
            cli_imp = t_ouv[(t_ouv["Type"] == "Client (411)") & (t_ouv["Reste_A_Payer"] > 0)].copy()
            frn_imp = t_ouv[(t_ouv["Type"] == "Fournisseur (401)") & (t_ouv["Reste_A_Payer"] > 0)].copy()
            mr1, mr2 = st.columns(2)
            mr1.metric("💰 Créances Clients Impayées", f"{cli_imp['Reste_A_Payer'].sum():,.0f} FCFA".replace(",", " "))
            mr2.metric("📤 Dettes Fournisseurs à Payer", f"{frn_imp['Reste_A_Payer'].sum():,.0f} FCFA".replace(",", " "))
            st.dataframe(cli_imp, use_container_width=True)
            st.dataframe(frn_imp, use_container_width=True)

            if not cli_imp.empty:
                cli_rel = st.selectbox("Client à relancer :", sorted(cli_imp["Tiers"].unique().tolist()), key="sel_cli_oh5")
                tot_c_rel = cli_imp[cli_imp["Tiers"] == cli_rel]["Reste_A_Payer"].sum()
                txt_md = f"Objet : MISE EN DEMEURE DE PAYER ({'Article 13 Code CIMA' if 'CIMA' in dos['secteur'] else 'Droit OHADA AUDCG/AUPSRVE'})\n\nMadame, Monsieur ({cli_rel}),\n\nVotre compte présente un solde impayé de {tot_c_rel:,.0f} FCFA. Merci de régulariser sous 8 jours.\n\nDirection Financière — {dos['raison_sociale']}".replace(",", " ")
                st.text_area("Courrier :", value=txt_md, height=150, key="ar_md5")
                pdf_md = FPDF()
                pdf_md.add_page()
                pdf_md.set_font("Helvetica", "", 11)
                pdf_md.multi_cell(0, 6, nettoyer_texte_pdf(txt_md))
                st.download_button("📄 Télécharger Mise en Demeure PDF", data=bytes(pdf_md.output()), file_name=f"Relance_{cli_rel.replace(' ', '_')}.pdf", mime="application/pdf")

    with sp5_3:
        st.subheader("🤖 Copilote IA Comptable & Fiscal SYSCOHADA")
        question_ia = st.text_input("Posez une question comptable ou fiscale (ex: caution, précompte TVA, BRS, FR/BFR) :", key="q_ia5")
        if question_ia:
            ql = question_ia.lower()
            if "precompte" in ql or "précompte" in ql or "ninea" in ql:
                st.info("📘 **Précompte TVA (CGI Sénégal) :** Code NINEA finissant par `1` (CGU) = paiement strict en HT (`Crédit 401`) et retenue 100 % TVA au `Crédit 4441` pour reversement sur `e-Tax`.")
            elif "caution" in ql:
                st.info("📘 **Cautions de marchés :** Débit `275` (Dépôts et cautionnements) par Crédit `521` (Banque).")
            else:
                st.info("📘 **Conseil IA :** Importez la balance ou les relevés du client dans l'onglet **5.1** pour obtenir le diagnostic complet et les prévisions.")

    with sp5_4:
        st.subheader("🔔 Centre de Veille Continue & Mises à Jour Sous Validation")
        st.info("🛡️ Aucune mise à jour n'est appliquée sans votre clic de validation. Vous pouvez aussi enregistrer ici toute nouvelle règle fiscale ou sociale.")

        if "catalogue_veille" not in st.session_state:
            st.session_state["catalogue_veille"] = [
                {"id": "MAJ-2026-01", "titre": "Contrôle Précompte TVA & Code Fiscal NINEA (DGID)", "detail": "Paiement HT obligatoire sur code fiscal 1 (CGU) + attestation de précompte PDF."},
                {"id": "MAJ-2026-02", "titre": "Plafonds DSN CSS (63 000 FCFA) & IPRES RG (432 000 FCFA)", "detail": "Application des plafonds sociaux mensuels Sénégal & CNPS Côte d'Ivoire."},
                {"id": "MAJ-2026-03", "titre": "Diagnostic Sans Compta (Relevés + Factures) & Prévisions 3 Ans", "detail": "Détection des pertes d'argent sur relevés bancaires/Wave/OM et projection 3 ans."}
            ]

        with st.expander("➕ Ajouter une nouvelle mise à jour réglementaire / nouveauté métier"):
            nv_id = st.text_input("Code MAJ :", value=f"MAJ-2026-0{len(st.session_state['catalogue_veille'])+1}", key="nv_id_maj")
            nv_tit = st.text_input("Titre de la nouveauté :", placeholder="Ex: Nouveau taux retenue ou barème fiscal", key="nv_tit_maj")
            nv_det = st.text_area("Détail de la règle à appliquer :", key="nv_det_maj")
            if st.button("Enregistrer dans la file de validation", key="btn_add_maj") and nv_tit.strip():
                st.session_state["catalogue_veille"].append({"id": nv_id, "titre": nv_tit, "detail": nv_det})
                st.success("Nouveauté ajoutée en attente de validation !")
                st.rerun()

        for maj in st.session_state["catalogue_veille"]:
            est_valide = maj["id"] in st.session_state["mises_a_jour_validees"]
            with st.container(border=True):
                st.markdown(f"**{maj['id']} — {maj['titre']}** ({'✅ Validée & Active' if est_valide else '🟡 En attente de votre validation'})")
                st.caption(maj["detail"])
                if not est_valide:
                    if st.button(f"✅ Valider & Appliquer {maj['id']}", key=f"val_{maj['id']}", type="primary"):
                        st.session_state["mises_a_jour_validees"].append(maj["id"])
                        st.rerun()
