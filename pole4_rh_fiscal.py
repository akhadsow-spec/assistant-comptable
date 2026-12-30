import streamlit as st
import pandas as pd
import os
from datetime import datetime
from fpdf import FPDF

def afficher(ctx):
    pays_actif = ctx["pays_actif"]
    enregistrer_operation_comptable = ctx["enregistrer_operation_comptable"]

    sp4_1, sp4_2, sp4_3, sp4_4 = st.tabs([
        "👥 4.1 Paie & OD Sociales",
        "🏛️ 4.2 Formulaire Officiel DGID (e-Tax) / DGI",
        "🏥 4.3 Bordereau Unifié CSS / IPRES (DSN) / CNPS",
        "🧾 4.4 Bulletin de Paie Individuel (PDF)"
    ])

    with sp4_1:
        st.subheader(f"👥 Calcul de Paie & OD Comptable Automatique — {pays_actif}")
        p1, p2 = st.columns(2)
        with p1:
            date_paie = st.text_input("Date de clôture de paie :", value=datetime.now().strftime("%d/%m/%Y"), key="dt_paie4")
            sal_brut = st.number_input("Masse Salariale Brute Totale (Compte 661) :", min_value=0.0, value=2500000.0, step=100000.0, key="sal_brut4")
            impots_sal = st.number_input("Retenues Fiscales Salariés (IR + TRIMF / ITS - Compte 447) :", min_value=0.0, value=220000.0, step=10000.0, key="imp_sal4")
        with p2:
            if "SN" in pays_actif:
                st.info("🇸🇳 **Barèmes Sénégal :** IPRES RG (5,6 % sal. / 8,4 % pat.), CSS PF & AT (~10 % pat.), CFCE (3 % pat.).")
                cot_sal = round(sal_brut * 0.056, 0)
                cot_pat = round(sal_brut * (0.084 + 0.10 + 0.03), 0)
                org_social = "IPRES / CSS / CFCE"
            else:
                st.info("🇨🇮 **Barèmes Côte d'Ivoire :** CNPS Retraite (6,3 % sal. / 7,7 % pat.), PF & AT (~8,75 % pat.), FDFP (1,6 % pat.).")
                cot_sal = round(sal_brut * 0.063, 0)
                cot_pat = round(sal_brut * (0.077 + 0.0875 + 0.016), 0)
                org_social = "CNPS / FDFP"

            sal_net_payer = sal_brut - cot_sal - impots_sal
            st.metric("Salaires Nets à Payer (Compte 422)", f"{sal_net_payer:,.0f} FCFA".replace(",", " "))
            st.metric(f"Charges Patronales ({org_social} - Compte 664)", f"{cot_pat:,.0f} FCFA".replace(",", " "))

        if st.button("✅ Comptabiliser l'OD de Paie dans le Journal Central", type="primary", key="btn_od_paie4"):
            lignes_paie = [
                {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "661000", "Libelle": "Rémunérations brutes du personnel", "Debit": sal_brut, "Credit": 0.0},
                {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "664000", "Libelle": f"Charges sociales patronales ({org_social})", "Debit": cot_pat, "Credit": 0.0},
                {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "422000", "Libelle": "Personnel, rémunérations dues (Net)", "Debit": 0.0, "Credit": sal_net_payer},
                {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "431000", "Libelle": f"Organismes sociaux ({org_social})", "Debit": 0.0, "Credit": cot_sal + cot_pat},
                {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "447000", "Libelle": "État, impôts retenus sur salaires", "Debit": 0.0, "Credit": impots_sal},
            ]
            enregistrer_operation_comptable(lignes_paie, "OD Paie Mensuelle")
            st.success("✅ OD de paie SYSCOHADA injectée dans le Journal Central !")

    with sp4_2:
        st.subheader(f"🏛️ Formulaire Officiel de Télédéclaration Mensuelle — {'DGID e-Tax (Sénégal)' if 'SN' in pays_actif else 'DGI e-Impôts (Côte d Ivoire)'}")

        jc_fisc = st.session_state["journal_central"]
        ca_auto, tva_ded_auto, tva_prec_auto, ir_sal_auto, cfce_auto = 0.0, 0.0, 0.0, 220000.0, 75000.0
        if not jc_fisc.empty:
            c_str = jc_fisc["Compte"].astype(str)
            ca_auto = float(jc_fisc.loc[c_str.str.startswith("70"), "Credit"].sum() - jc_fisc.loc[c_str.str.startswith("70"), "Debit"].sum())
            tva_ded_auto = float(jc_fisc.loc[c_str.str.startswith("445"), "Debit"].sum() - jc_fisc.loc[c_str.str.startswith("445"), "Credit"].sum())
            tva_prec_auto = float(jc_fisc.loc[c_str.str.startswith("4441"), "Credit"].sum() - jc_fisc.loc[c_str.str.startswith("4441"), "Debit"].sum())
            ir_j = float(jc_fisc.loc[c_str.str.startswith("447"), "Credit"].sum() - jc_fisc.loc[c_str.str.startswith("447"), "Debit"].sum())
            if ir_j > 0:
                ir_sal_auto = ir_j
            ms_j = float(jc_fisc.loc[c_str.str.startswith("661"), "Debit"].sum())
            if ms_j > 0:
                cfce_auto = round(ms_j * 0.03, 0)

        if st.button("⚡ Extraire & Pré-remplir automatiquement depuis le Journal Central", key="btn_autofill_etax"):
            st.session_state["l01_ca"] = max(0.0, ca_auto)
            st.session_state["l05_ded"] = max(0.0, tva_ded_auto)
            st.session_state["tva_pr_rev"] = max(0.0, tva_prec_auto)
            st.session_state["vrs_ir4"] = max(0.0, ir_sal_auto)
            st.session_state["vrs_cfce4"] = max(0.0, cfce_auto)
            st.success("✅ Déclaration pré-remplie à partir des comptes 70x, 445, 4441 et 447 du Journal Central !")

        periode_fisc = st.text_input("Période fiscale déclarée (Mois / Année) :", value=datetime.now().strftime("%m/%Y"), key="per_fisc4")
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            st.markdown("**Volet A : Déclaration TVA (18 %)**")
            l01_ca_tot = st.number_input("Ligne 01 - Chiffre d'Affaires Total HT du mois :", min_value=0.0, value=max(0.0, ca_auto), step=100000.0, key="l01_ca")
            l02_ca_exo = st.number_input("Ligne 02 - Chiffre d'Affaires Exonéré / Exportations :", min_value=0.0, step=50000.0, key="l02_exo")
            l03_base = max(0.0, l01_ca_tot - l02_ca_exo)
            l04_tva_brut = round(l03_base * 0.18, 0)
            l05_tva_ded = st.number_input("Ligne 05 - TVA Déductible sur achats & frais (445) :", min_value=0.0, value=max(0.0, tva_ded_auto), step=10000.0, key="l05_ded")
            l06_cred_ant = st.number_input("Ligne 06 - Crédit de TVA reporté (Mois M-1) :", min_value=0.0, step=10000.0, key="l06_cred")
            tva_precomp_rev = st.number_input("TVA Précomptée sur fournisseurs à reverser (4441) :", min_value=0.0, value=max(0.0, tva_prec_auto), step=10000.0, key="tva_pr_rev")
            tva_nette_a_payer = (l04_tva_brut - l05_tva_ded - l06_cred_ant) + tva_precomp_rev

        with f_col2:
            st.markdown("**Volet B & C : Retenues Salaires & Tiers (BRS / BNC)**")
            vrs_ir = st.number_input("Retenue IR / ITS sur Salaires (447) :", min_value=0.0, value=ir_sal_auto, step=10000.0, key="vrs_ir4")
            vrs_cfce = st.number_input("CFCE Employeur (3 %) / FDFP :", min_value=0.0, value=cfce_auto, step=5000.0, key="vrs_cfce4")
            base_ret_tiers = st.number_input("Base honoraires / prestations soumises à retenue (BRS 5 % SN / BNC 7,5 % CI) :", min_value=0.0, step=50000.0, key="base_ret4")
            taux_ret = 0.05 if "SN" in pays_actif else 0.075
            mnt_ret_tiers = round(base_ret_tiers * taux_ret, 0)

            tot_impots_etax = max(0.0, tva_nette_a_payer) + vrs_ir + vrs_cfce + mnt_ret_tiers
            st.metric("TVA Nette à Payer (ou Crédit si < 0)", f"{tva_nette_a_payer:,.0f} FCFA".replace(",", " "))
            st.metric("Retenue Tiers (BRS 5 % / BNC 7,5 %)", f"{mnt_ret_tiers:,.0f} FCFA".replace(",", " "))
            st.metric("💰 TOTAL GÉNÉRAL À PAYER SUR E-TAX / E-IMPÔTS", f"{tot_impots_etax:,.0f} FCFA".replace(",", " "))

    with sp4_3:
        st.subheader(f"🏥 Bordereau Unifié Cotisations Sociales — {'CSS & IPRES (DSN Sénégal)' if 'SN' in pays_actif else 'CNPS (Côte d Ivoire)'}")
        nb_sal = st.number_input("Effectif salarié déclaré :", min_value=1, max_value=500, value=5, key="eff_sal4")
        masse_brut_soc = st.number_input("Masse salariale brute totale (FCFA) :", min_value=0.0, value=2500000.0, step=100000.0, key="ms_soc4")
        if "SN" in pays_actif:
            plaf_css = min(masse_brut_soc, nb_sal * 63000.0)
            plaf_ipres_rg = min(masse_brut_soc, nb_sal * 432000.0)
            css_pf = round(plaf_css * 0.07, 0)
            css_at = round(plaf_css * 0.03, 0)
            ipres_rg_tot = round(plaf_ipres_rg * 0.14, 0)
            tot_dsn = css_pf + css_at + ipres_rg_tot
            df_dsn = pd.DataFrame([
                {"Organisme / Rubrique": "CSS - Prestations Familiales (7 % plafonné 63 000/sal.)", "Base Plafonnée": plaf_css, "Montant à Reverser (FCFA)": css_pf},
                {"Organisme / Rubrique": "CSS - Accidents du Travail (3 % taux moyen)", "Base Plafonnée": plaf_css, "Montant à Reverser (FCFA)": css_at},
                {"Organisme / Rubrique": "IPRES - Régime Général (14 % : 5,6 % sal. + 8,4 % pat.)", "Base Plafonnée": plaf_ipres_rg, "Montant à Reverser (FCFA)": ipres_rg_tot},
                {"Organisme / Rubrique": "TOTAL BORDEREAU UNIFIÉ DSN (CSS + IPRES)", "Base Plafonnée": masse_brut_soc, "Montant à Reverser (FCFA)": tot_dsn},
            ])
            st.dataframe(df_dsn, use_container_width=True)
        else:
            cnps_tot = round(masse_brut_soc * 0.2275, 0)
            st.metric("Total Cotisations CNPS à reverser (e-CNPS)", f"{cnps_tot:,.0f} FCFA".replace(",", " "))

    with sp4_4:
        st.subheader(f"🧾 Édition de Bulletin de Paie Individuel Officiel (PDF) — {pays_actif}")
        dos_rh = ctx["dos"]
        nettoyer_texte_pdf = ctx["nettoyer_texte_pdf"]

        b1, b2 = st.columns(2)
        with b1:
            emp_nom = st.text_input("Nom & Prénom du salarié :", value="DIOP Mamadou", key="bp_nom")
            emp_poste = st.text_input("Emploi / Qualification :", value="Comptable / Chef de Chantier", key="bp_poste")
            emp_mat = st.text_input("Matricule / N° IPRES ou CNPS :", value="MAT-001", key="bp_mat")
            bp_periode = st.text_input("Période de paie :", value=datetime.now().strftime("%m/%Y"), key="bp_per")
        with b2:
            sal_base_bp = st.number_input("Salaire de base mensuel (FCFA) :", min_value=0.0, value=350000.0, step=10000.0, key="bp_base")
            sursalaire_bp = st.number_input("Sursalaire / Primes imposables (FCFA) :", min_value=0.0, value=50000.0, step=5000.0, key="bp_sur")
            ind_transp_bp = st.number_input("Indemnité de transport exonérée (FCFA) :", min_value=0.0, value=26000.0, step=1000.0, key="bp_tr")
            ir_trimf_bp = st.number_input("Retenue IR + TRIMF / ITS (FCFA) :", min_value=0.0, value=32000.0, step=1000.0, key="bp_ir")

        brut_imp = sal_base_bp + sursalaire_bp
        taux_ret_sal = 0.056 if "SN" in pays_actif else 0.063
        plaf_ret = min(brut_imp, 432000.0) if "SN" in pays_actif else brut_imp
        ret_retraite = round(plaf_ret * taux_ret_sal, 0)
        net_a_payer_bp = (brut_imp + ind_transp_bp) - ret_retraite - ir_trimf_bp

        st.metric("💰 SALAIRE NET À PAYER AU SALARIÉ", f"{net_a_payer_bp:,.0f} FCFA".replace(",", " "))

        pdf_bp = FPDF()
        pdf_bp.add_page()
        pdf_bp.set_fill_color(15, 37, 55)
        pdf_bp.rect(10, 10, 190, 24, "F")
        if os.path.exists("logo_aksion_bleu.jpg"):
            pdf_bp.image("logo_aksion_bleu.jpg", x=175, y=11.5, w=20)
        pdf_bp.set_xy(14, 13)
        pdf_bp.set_font("Helvetica", "B", 12)
        pdf_bp.set_text_color(255, 255, 255)
        pdf_bp.cell(158, 6, nettoyer_texte_pdf(f"BULLETIN DE PAIE - PERIODE {bp_periode}"), ln=True)
        pdf_bp.set_x(14)
        pdf_bp.set_font("Helvetica", "", 8.5)
        pdf_bp.set_text_color(212, 172, 13)
        pdf_bp.cell(158, 5, nettoyer_texte_pdf(f"Cabinet AKSION FINEX | Gestion Sociale & Paie SYSCOHADA"), ln=True)
        pdf_bp.ln(10)
        pdf_bp.set_text_color(20, 20, 20)
        pdf_bp.set_font("Helvetica", "B", 10)
        pdf_bp.cell(95, 6, nettoyer_texte_pdf(f"Employeur : {dos_rh['raison_sociale']}"), border=1)
        pdf_bp.cell(95, 6, nettoyer_texte_pdf(f"Salarie : {emp_nom} ({emp_mat})"), border=1, ln=True)
        pdf_bp.set_font("Helvetica", "", 9.5)
        pdf_bp.cell(95, 6, nettoyer_texte_pdf(f"NINEA/NCC : {dos_rh.get('identifiant_fiscal') or 'En cours'}"), border=1)
        pdf_bp.cell(95, 6, nettoyer_texte_pdf(f"Poste : {emp_poste}"), border=1, ln=True)
        pdf_bp.ln(5)

        lignes_bp = [
            ("Salaire de base", f"{sal_base_bp:,.0f}", ""),
            ("Sursalaire & Primes imposables", f"{sursalaire_bp:,.0f}", ""),
            ("TOTAL BRUT IMPOSABLE", f"{brut_imp:,.0f}", ""),
            ("Cotisation Retraite (IPRES 5,6% / CNPS 6,3%)", "", f"{ret_retraite:,.0f}"),
            ("Impots retenus (IR + TRIMF / ITS)", "", f"{ir_trimf_bp:,.0f}"),
            ("Indemnite de transport (Non imposable)", f"{ind_transp_bp:,.0f}", ""),
            ("NET A PAYER (FCFA)", f"{net_a_payer_bp:,.0f}", "")
        ]
        pdf_bp.set_font("Helvetica", "B", 9.5)
        pdf_bp.cell(110, 6, "Rubriques", border=1)
        pdf_bp.cell(40, 6, "Gains (+)", border=1, align="R")
        pdf_bp.cell(40, 6, "Retenues (-)", border=1, align="R", ln=True)
        for rub, g_v, r_v in lignes_bp:
            pdf_bp.set_font("Helvetica", "B" if rub.isupper() else "", 9.5)
            pdf_bp.cell(110, 6, nettoyer_texte_pdf(rub), border=1)
            pdf_bp.cell(40, 6, g_v.replace(",", " "), border=1, align="R")
            pdf_bp.cell(40, 6, r_v.replace(",", " "), border=1, align="R", ln=True)

        st.download_button(
            "📥 Télécharger le Bulletin de Paie (PDF)",
            data=bytes(pdf_bp.output()),
            file_name=f"Bulletin_Paie_{emp_nom.replace(' ', '_')}_{bp_periode.replace('/', '-')}.pdf",
            mime="application/pdf",
            type="primary",
            key="dl_bp_pdf4"
        )
