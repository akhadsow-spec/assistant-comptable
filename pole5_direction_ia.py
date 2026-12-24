import streamlit as st
import pandas as pd
from fpdf import FPDF
from datetime import datetime

def afficher(ctx):
    pays_actif = ctx["pays_actif"]
    dos = ctx["dos"]
    lire_un_fichier = ctx["lire_un_fichier"]
    nettoyer_texte_pdf = ctx["nettoyer_texte_pdf"]

    sp5_1, sp5_2, sp5_3, sp5_4 = st.tabs([
        "📞 5.1 Recouvrement Universel (OHADA / CIMA)",
        "🤖 5.2 Copilote IA & Audit SYSCOHADA",
        "📈 5.3 Diagnostic avec Courbes & Conseils",
        "🔔 5.4 Veille & Mises à Jour (Validation)"
    ])

    with sp5_1:
        st.subheader(f"📞 Suivi des Impayés Clients, Dettes Fournisseurs & Relances — {dos['secteur']}")
        st.caption("Liaison automatique avec la Trésorerie : toute facture non réglée en Pôle 3 apparaît ici automatiquement en impayé.")

        mode_rec = st.radio("Source des créances / dettes :", [
            "🔄 Comptes Courants en Direct (Factures saisies dans l'application)",
            "📂 Import d'une Balance Âgée / Portefeuille Externe (Excel, CSV, PDF)"
        ], horizontal=True)

        if "Comptes Courants en Direct" in mode_rec:
            t_ouv = st.session_state["titres_ouverts"]
            if t_ouv.empty:
                st.info("Aucun titre ouvert pour le moment. Saisissez une facture d'achat ou de vente dans le Pôle 2 pour la voir apparaître automatiquement ici.")
            else:
                cli_imp = t_ouv[(t_ouv["Type"] == "Client (411)") & (t_ouv["Reste_A_Payer"] > 0)].copy()
                frn_imp = t_ouv[(t_ouv["Type"] == "Fournisseur (401)") & (t_ouv["Reste_A_Payer"] > 0)].copy()

                m_r1, m_r2, m_r3 = st.columns(3)
                m_r1.metric("💰 Créances Clients Impayées", f"{cli_imp['Reste_A_Payer'].sum():,.0f} FCFA".replace(",", " "))
                m_r2.metric("📤 Dettes Fournisseurs à Payer", f"{frn_imp['Reste_A_Payer'].sum():,.0f} FCFA".replace(",", " "))
                m_r3.metric("⚖️ Position Nette (Clients - Fourn.)", f"{(cli_imp['Reste_A_Payer'].sum() - frn_imp['Reste_A_Payer'].sum()):,.0f} FCFA".replace(",", " "))

                st.markdown("**1. Créances Clients à Recouvrer**")
                st.dataframe(cli_imp if not cli_imp.empty else pd.DataFrame([{"Info": "Aucune créance client impayée"}]), use_container_width=True)
                st.markdown("**2. Échéancier Dettes Fournisseurs à Payer**")
                st.dataframe(frn_imp if not frn_imp.empty else pd.DataFrame([{"Info": "Aucune dette fournisseur en attente"}]), use_container_width=True)

                if not cli_imp.empty:
                    st.divider()
                    cli_rel = st.selectbox("Choisir le client à relancer :", sorted(cli_imp["Tiers"].unique().tolist()), key="sel_cli_ohada")
                    sub_c = cli_imp[cli_imp["Tiers"] == cli_rel]
                    tot_c_rel = sub_c["Reste_A_Payer"].sum()
                    liste_p_rel = "\n".join([f"- Facture {r['Piece']} (Échéance {r['Date_Echeance']}) : Reste dû {r['Reste_A_Payer']:,.0f} FCFA".replace(",", " ") for _, r in sub_c.iterrows()])

                    if "CIMA" in dos["secteur"]:
                        txt_md = f"Objet : MISE EN DEMEURE DE PAIEMENT DE PRIMES (Article 13 Code CIMA)\n\nMadame, Monsieur ({cli_rel}),\n\nVotre compte présente un solde impayé de {tot_c_rel:,.0f} FCFA :\n{liste_p_rel}\n\nConformément à l'Article 13 du Code CIMA, à défaut de règlement sous 30 jours, les garanties seront suspendues de plein droit.\n\nDirection Financière — {dos['raison_sociale']}".replace(",", " ")
                    else:
                        txt_md = f"Objet : MISE EN DEMEURE DE PAYER — SOMMATION AVANT PROCÉDURE OHADA (AUDCG / AUPSRVE)\n\nMadame, Monsieur ({cli_rel}),\n\nLes factures échues ci-dessous restent impayées pour un total de {tot_c_rel:,.0f} FCFA :\n{liste_p_rel}\n\nConformément à l'Acte Uniforme OHADA (AUDCG), nous vous mettons en demeure de régulariser sous 8 jours avant requête en Injonction de Payer (AUPSRVE).\n\nDirection Financière — {dos['raison_sociale']}".replace(",", " ")

                    st.text_area("Courrier prêt à envoyer :", value=txt_md, height=190, key="area_md_ohada")
                    pdf_md = FPDF()
                    pdf_md.add_page()
                    pdf_md.set_font("Helvetica", "B", 13)
                    pdf_md.cell(0, 8, nettoyer_texte_pdf(f"{dos['raison_sociale']} - SERVICE RECOUVREMENT"), ln=True)
                    pdf_md.set_font("Helvetica", "", 10.5)
                    pdf_md.ln(4)
                    pdf_md.multi_cell(0, 6, nettoyer_texte_pdf(txt_md))
                    st.download_button("📄 Télécharger Mise en Demeure PDF", data=bytes(pdf_md.output()), file_name=f"Mise_en_Demeure_{cli_rel.replace(' ', '_')}.pdf", mime="application/pdf", type="primary")
        else:
            f_cr = st.file_uploader("Importer Balance Impayés externe (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv"], key="up_rec_ext5")
            if f_cr is not None:
                df_cr_ext = lire_un_fichier(f_cr)
                if not df_cr_ext.empty:
                    st.dataframe(df_cr_ext, use_container_width=True)

    with sp5_2:
        st.subheader("🤖 Copilote IA Comptable & Audit SYSCOHADA")
        if st.button("🔍 Lancer l'Audit IA Complet du Dossier en Cours", type="primary", key="btn_audit_ia"):
            jc_ia = st.session_state["journal_central"]
            t_ia = st.session_state["titres_ouverts"]
            if jc_ia.empty:
                st.warning("⚠️ **Journal Central vide** : Importez une balance ou saisissez une pièce pour lancer l'audit.")
            else:
                ecart_j = jc_ia["Debit"].sum() - jc_ia["Credit"].sum()
                if abs(ecart_j) >= 1:
                    st.error(f"🔴 **Déséquilibre critique du Journal** : Écart Débit/Crédit de {ecart_j:,.0f} FCFA !".replace(",", " "))
                else:
                    st.success(f"✅ **Équilibre comptable parfait** : {len(jc_ia)} écritures contrôlées, Total Débit = Total Crédit.")
                caisse_ops = jc_ia[jc_ia["Compte"].astype(str).str.startswith("57")]
                solde_caisse = caisse_ops["Debit"].sum() - caisse_ops["Credit"].sum() if not caisse_ops.empty else 0.0
                if solde_caisse < 0:
                    st.error(f"🔴 **Anomalie fiscale majeure (Caisse créditrice)** : Solde 571 négatif de {solde_caisse:,.0f} FCFA (interdit OHADA).".replace(",", " "))
                else:
                    st.success(f"✅ **Contrôle Caisse (571) conforme** : Solde positif de {solde_caisse:,.0f} FCFA.".replace(",", " "))

            if not t_ia.empty:
                imp_cli_tot = t_ia[(t_ia["Type"] == "Client (411)") & (t_ia["Reste_A_Payer"] > 0)]["Reste_A_Payer"].sum()
                if imp_cli_tot > 0:
                    st.warning(f"🟠 **Alerte Cash / BFR** : {imp_cli_tot:,.0f} FCFA de créances clients restent ouverts. Éditez les mises en demeure dans l'onglet 5.1.".replace(",", " "))

        st.divider()
        question_ia = st.text_input("Posez une question comptable ou fiscale SYSCOHADA (ex: caution, précompte TVA, BRS, immobilisation) :", key="q_ia_sys")
        if question_ia:
            q_low = question_ia.lower()
            if "caution" in q_low:
                st.info("📘 **Règle SYSCOHADA (Cautions de marchés) :** Les dépôts et cautionnements versés s'enregistrent au **Débit du compte 275** par le **Crédit du compte 521** (Banque).")
            elif "precompte" in q_low or "précompte" in q_low or "ninea" in q_low:
                st.info("📘 **Règle Fiscale Précompte TVA (CGI Sénégal) :** Si le fournisseur est au régime CGU (code NINEA finissant par `1`) ou non assujetti, vous réglez **uniquement le montant HT** (`Crédit 401`) et retenez 100 % de la TVA au **Crédit du compte 4441** pour reversement sur `e-Tax`.")
            elif "brs" in q_low or "bnc" in q_low:
                st.info("📘 **Retenue à la Source :** Sénégal = **BRS 5 %** sur prestations individuelles / sans NINEA actif. Côte d'Ivoire = **BNC / Loyers 7,5 %**.")
            else:
                st.info("📘 **Conseil IA SYSCOHADA :** Utilisez le **Pôle 2** pour la saisie automatisée et le contrôle NINEA, puis le **Pôle 3** pour lier chaque règlement à la banque choisie.")

    with sp5_3:
        st.subheader("📈 Diagnostic Financier avec Courbes & Conseils de Gestion")
        moment_diag = st.selectbox("Phase de la mission :", [
            "🚀 Début de Collaboration (Diagnostic Initial & Assainissement)",
            "📊 Milieu d'Exercice (Pilotage Mensuel & Redressement Marge)",
            "🏁 Clôture Annuelle (Préparation Liasse & Visa ONECCA)"
        ], key="mom_diag5")

        jc_b = st.session_state["journal_central"]
        ca_a = sum(float(r["Credit"]) - float(r["Debit"]) for _, r in jc_b.iterrows() if str(r["Compte"]).startswith("70")) if not jc_b.empty else 0.0
        ch_a = sum(float(r["Debit"]) - float(r["Credit"]) for _, r in jc_b.iterrows() if str(r["Compte"]).startswith(("60", "61", "62", "63", "66"))) if not jc_b.empty else 0.0
        dot_a = sum(float(r["Debit"]) - float(r["Credit"]) for _, r in jc_b.iterrows() if str(r["Compte"]).startswith("68")) if not jc_b.empty else 0.0

        d1, d2 = st.columns(2)
        with d1:
            ca_s = st.number_input("Chiffre d'Affaires (Compte 70) :", value=float(max(15000000.0, ca_a)), step=500000.0, key="ca_b5")
            ch_s = st.number_input("Charges d'Exploitation & Personnel (60 à 66) :", value=float(max(10500000.0, ch_a)), step=500000.0, key="ch_b5")
            dot_s = st.number_input("Dotations aux Amortissements (68) :", value=float(max(1200000.0, dot_a)), step=100000.0, key="dot_b5")
            treso_s = st.number_input("Trésorerie Nette Disponible (Banques + Caisse) :", value=6500000.0, step=250000.0, key="tr_b5")
            imp_s = st.number_input("Créances Clients Impayées (411) :", value=4800000.0, step=250000.0, key="imp_b5")

        res_net_b = ca_s - ch_s - dot_s
        marge_nette = (res_net_b / ca_s * 100) if ca_s > 0 else 0.0
        poids_impayes = (imp_s / ca_s * 100) if ca_s > 0 else 0.0

        with d2:
            st.markdown("**📊 Visualisation Comparative de la Structure Financière**")
            df_chart = pd.DataFrame({
                "Indicateur (FCFA)": ["Chiffre d'Affaires", "Charges Exploit.", "Résultat Net", "Trésorerie Dispo", "Clients Impayés"],
                "Montant (FCFA)": [ca_s, ch_s, max(0.0, res_net_b), treso_s, imp_s]
            }).set_index("Indicateur (FCFA)")
            st.bar_chart(df_chart)

        m_k1, m_k2, m_k3 = st.columns(3)
        m_k1.metric("Résultat Net Estimé", f"{res_net_b:,.0f} FCFA".replace(",", " "))
        m_k2.metric("Taux de Marge Nette", f"{marge_nette:.1f} %")
        m_k3.metric("Poids des Impayés / CA", f"{poids_impayes:.1f} %")

        st.markdown("**🎯 Plan d'Actions & Correctifs Recommandés pour Atteindre un Bon Résultat :**")
        conseils = []
        if res_net_b <= 0:
            conseils.append("🔴 **Urgence Rentabilité (Résultat déficitaire)** : Réduire immédiatement les charges fixes non productives de 15 % et renégocier les contrats fournisseurs.")
        elif marge_nette < 10:
            conseils.append("🟠 **Marge Nette Faible (< 10 %)** : Revoir la grille tarifaire (+5 % à +8 %) et contrôler strictement les achats et frais généraux via un budget mensuel.")
        else:
            conseils.append("🟢 **Rentabilité Saine (> 10 %)** : Maintenir la discipline budgétaire et affecter 30 % de la CAFG en réserve de trésorerie.")

        if poids_impayes > 20:
            conseils.append(f"🔴 **Alerte Recouvrement ({poids_impayes:.1f} % du CA bloqué chez les clients)** : Lancer immédiatement les mises en demeure OHADA (Onglet 5.1) pour rapatrier au moins {round(imp_s*0.6):,.0f} FCFA sous 15 jours.".replace(",", " "))
        else:
            conseils.append("🟢 **Délais Clients Maîtrisés** : Continuer le suivi hebdomadaire des échéances.")

        if treso_s < (ch_s / 6):
            conseils.append("🟠 **Matelas de Sécurité Trésorerie Insuffisant** : Constituer une réserve équivalente à au moins 2 mois de charges fixes avant tout nouvel investissement.")

        for c_txt in conseils:
            st.markdown(c_txt)

        obs_dir = "\n".join([c.replace("**", "").replace("🔴 ", "- ").replace("🟠 ", "- ").replace("🟢 ", "- ") for c in conseils])
        pdf_dir = FPDF()
        pdf_dir.add_page()
        pdf_dir.set_font("Helvetica", "B", 14)
        pdf_dir.cell(0, 9, nettoyer_texte_pdf(f"DIAGNOSTIC FINANCIER & PLAN D'ACTION — {dos['raison_sociale']}"), ln=True, align="C")
        pdf_dir.set_font("Helvetica", "", 10)
        pdf_dir.cell(0, 6, nettoyer_texte_pdf(f"{moment_diag} | {pays_actif} | Date : {datetime.now().strftime('%d/%m/%Y')}"), ln=True, align="C")
        pdf_dir.ln(6)
        pdf_dir.set_font("Helvetica", "B", 11)
        pdf_dir.cell(0, 7, nettoyer_texte_pdf("1. SYNTHESE CHIFFREE"), ln=True)
        pdf_dir.set_font("Helvetica", "", 10)
        pdf_dir.cell(0, 6, nettoyer_texte_pdf(f"- Chiffre d'Affaires : {ca_s:,.0f} FCFA | Charges : {ch_s:,.0f} FCFA".replace(",", " ")), ln=True)
        pdf_dir.cell(0, 6, nettoyer_texte_pdf(f"- Resultat Net : {res_net_b:,.0f} FCFA (Marge : {marge_nette:.1f} %) | Tresorerie : {treso_s:,.0f} FCFA".replace(",", " ")), ln=True)
        pdf_dir.ln(5)
        pdf_dir.set_font("Helvetica", "B", 11)
        pdf_dir.cell(0, 7, nettoyer_texte_pdf("2. CORRECTIFS & CONSEILS DE GESTION"), ln=True)
        pdf_dir.set_font("Helvetica", "", 9.5)
        pdf_dir.multi_cell(0, 5.5, nettoyer_texte_pdf(obs_dir))
        st.download_button("📄 Télécharger le Diagnostic & Plan de Correctifs (PDF)", data=bytes(pdf_dir.output()), file_name=f"Diagnostic_Gestion_{dos['raison_sociale'].replace(' ', '_')}.pdf", mime="application/pdf", type="primary", key="dl_dir5")

    with sp5_4:
        st.subheader("🔔 Centre de Veille Réglementaire & Mises à Jour Sous Validation")
        st.info("🛡️ **Sécurité & Contrôle :** Aucune mise à jour fiscale, sociale ou comptable n'est appliquée à votre système sans votre validation explicite.")

        nouveautes = [
            {
                "id": "MAJ-2026-01",
                "titre": "Contrôle renforcé Précompte TVA & Code Fiscal NINEA (DGID Sénégal)",
                "detail": "Vérification systématique du 3e caractère du code fiscal NINEA (1=CGU paiement HT obligatoire, 3=Réel Normal TTC) et génération d'attestation de précompte.",
                "statut": "✅ Appliqué" if "MAJ-2026-01" in st.session_state["mises_a_jour_validees"] else "🟡 En attente de votre validation"
            },
            {
                "id": "MAJ-2026-02",
                "titre": "Plafonds Cotisations Sociales CSS (63 000 FCFA) & IPRES RG (432 000 FCFA) / CNPS",
                "detail": "Mise à jour des bases plafonnées mensuelles pour la Déclaration Sociale Nominative (DSN) et les OD de paie SYSCOHADA.",
                "statut": "✅ Appliqué" if "MAJ-2026-02" in st.session_state["mises_a_jour_validees"] else "🟡 En attente de votre validation"
            }
        ]

        for maj in nouveautes:
            with st.container(border=True):
                st.markdown(f"**{maj['id']} — {maj['titre']}** ({maj['statut']})")
                st.caption(maj["detail"])
                if maj["id"] not in st.session_state["mises_a_jour_validees"]:
                    if st.button(f"✅ Valider & Appliquer {maj['id']}", key=f"btn_{maj['id']}", type="primary"):
                        st.session_state["mises_a_jour_validees"].append(maj["id"])
                        st.success(f"Mise à jour {maj['id']} validée et activée !")
                        st.rerun()
