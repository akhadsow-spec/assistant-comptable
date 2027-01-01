import streamlit as st
import pandas as pd
import numpy as np
import os
from datetime import datetime
from fpdf import FPDF

def fmt_fcfa(val):
    return f"{val:,.0f} F CFA".replace(",", " ")

def fmt_m_fcfa(val):
    if abs(val) >= 1_000_000:
        return f"{val / 1_000_000:,.2f} M F CFA".replace(",", " ").replace(".", ",")
    return fmt_fcfa(val)

def nettoyer_texte_pdf(texte):
    if not texte:
        return ""
    remplacements = {
        "’": "'", "‘": "'", "“": '"', "”": '"',
        "–": "-", "—": "-", "…": "...", "•": "-",
        "€": "EUR", "œ": "oe", "Œ": "OE", "«": '"', "»": '"',
        "\u202f": " ", "\xa0": " "
    }
    for k, v in remplacements.items():
        texte = texte.replace(k, v)
    return texte.encode("latin-1", "replace").decode("latin-1")

class MemorandumPDF(FPDF):
    def header(self):
        self.set_fill_color(15, 37, 55)
        self.rect(0, 0, 210, 32, "F")
        if os.path.exists("logo_aksion_bleu.jpg"):
            self.image("logo_aksion_bleu.jpg", 10, 4, 24)
        self.set_xy(38, 7)
        self.set_font("Helvetica", "B", 14.5)
        self.set_text_color(212, 172, 13)
        self.cell(0, 7, "AKSION FINEX - DIRECTION ADMINISTRATIVE & FINANCIERE", ln=True)
        self.set_x(38)
        self.set_font("Helvetica", "", 8.2)
        self.set_text_color(255, 255, 255)
        self.cell(0, 5, "GOUVERNANCE OHADA  |  SCORING CREDIT BANQUE & MOBILE MONEY  |  INGENIERIE DE TRESORERIE", ln=True)
        self.set_x(38)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(212, 172, 13)
        self.cell(0, 5, f"Memorandum Executif & Bancaire Confidentiel - Edite le {datetime.now().strftime('%d/%m/%Y')}", ln=True)
        self.ln(8)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 110, 120)
        self.cell(0, 10, f"AKSION FINEX - DAF Externalisee & Corporate Finance - Page {self.page_no()}/{{nb}}", align="C")

def calculer_scoring_bancaire_momo(flux_momo_mois, flux_banque_mois, marge_nette_pct, anciennete_mois, incidents_paiement, dettes_existantes):
    ca_mensuel_tot = flux_momo_mois + flux_banque_mois
    ca_annuel = ca_mensuel_tot * 12.0
    ebe_estime_mois = ca_mensuel_tot * (marge_nette_pct / 100.0)

    pts_volume = min(25, int((ca_mensuel_tot / 15_000_000) * 25))
    pts_marge = min(25, int((marge_nette_pct / 25.0) * 25))
    pts_anciennete = min(20, int((anciennete_mois / 36.0) * 20))
    ratio_momo = (flux_momo_mois / max(1.0, ca_mensuel_tot)) * 100.0
    pts_digital = 15 if 20 <= ratio_momo <= 85 else 10
    penalite_inc = min(25, incidents_paiement * 8)

    score_global = max(15, min(98, 15 + pts_volume + pts_marge + pts_anciennete + pts_digital - penalite_inc))

    if score_global >= 85:
        notation = "AAA / AA (Prime Bancable)"
        taux_estime = 8.5
    elif score_global >= 70:
        notation = "A / BBB (Bancable Standard)"
        taux_estime = 10.5
    elif score_global >= 55:
        notation = "BB (Bancable avec Garantie / Nantissement Flux)"
        taux_estime = 12.5
    else:
        notation = "B / C (Structuration Prealable Requise)"
        taux_estime = 14.5

    capacite_remb_mensuelle = max(0.0, (ebe_estime_mois * 0.45) - (dettes_existantes / 12.0))
    enveloppe_credit_24m = round(capacite_remb_mensuelle * 20.5, -4)
    ligne_tresorerie_ct = round(ca_mensuel_tot * 0.35, -4)

    return {
        "score": score_global,
        "notation": notation,
        "ca_annuel": ca_annuel,
        "ebe_mois": ebe_estime_mois,
        "taux_estime": taux_estime,
        "capacite_mensuelle": capacite_remb_mensuelle,
        "enveloppe_24m": max(0.0, enveloppe_credit_24m),
        "ligne_ct": max(0.0, ligne_tresorerie_ct),
        "ratio_momo": ratio_momo
    }

def generer_memorandum_bancaire_pdf(dos, scoring, allocation_treso, monte_carlo_res, score_gouvernance):
    pdf = MemorandumPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=18)

    pdf.set_fill_color(244, 246, 249)
    pdf.set_draw_color(15, 37, 55)
    pdf.rect(10, 38, 190, 26, "FD")
    pdf.set_xy(14, 41)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(182, 6, nettoyer_texte_pdf(f"MEMORANDUM FINANCIER, GOUVERNANCE & DOSSIER BANQUE : {dos['raison_sociale'].upper()}")[:88], ln=True)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(35, 35, 35)
    pdf.cell(182, 5.5, nettoyer_texte_pdf(f"Secteur : {dos['secteur']} | Juridiction : {dos['pays'].split('(')[0].strip()} | Exercice : {dos['exercice']}"), ln=True)
    pdf.set_x(14)
    pdf.cell(182, 5.5, nettoyer_texte_pdf(f"NINEA : {dos.get('identifiant_fiscal') or 'En cours'} | RCCM : {dos.get('rccm') or 'En cours'} | Indice Gouvernance DAF : {score_gouvernance} %"), ln=True)

    pdf.ln(7)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "1. NOTATION CREDIT ALTERNATIVE (FLUX BANCAIRES + MOBILE MONEY)", ln=True)

    lignes_sc = [
        ("Score de Solvabilite & Notation", f"{scoring['score']} / 100 - {scoring['notation']}"),
        ("Chiffre d'Affaires Annuel Reconstitue", fmt_fcfa(scoring["ca_annuel"])),
        ("Part des Flux Digitaux (Wave / Orange Money)", f"{scoring['ratio_momo']:.1f} % du volume total"),
        ("Capacite Mensuelle de Remboursement", fmt_fcfa(scoring["capacite_mensuelle"])),
        ("Enveloppe Moyen Terme (24 mois) Eligible", f"{fmt_fcfa(scoring['enveloppe_24m'])} (Taux indicatif {scoring['taux_estime']} %)"),
        ("Ligne de Tresorerie / Decouvert Autorise", fmt_fcfa(scoring["ligne_ct"]))
    ]
    pdf.set_font("Helvetica", "", 9.2)
    pdf.set_text_color(20, 20, 20)
    for k_s, v_s in lignes_sc:
        pdf.cell(105, 6.5, nettoyer_texte_pdf(k_s), border=1)
        pdf.set_font("Helvetica", "B", 9.2)
        pdf.cell(85, 6.5, nettoyer_texte_pdf(v_s), border=1, align="R", ln=True)
        pdf.set_font("Helvetica", "", 9.2)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "2. STRESS-TEST MONTE CARLO (1 000 SCENARIOS) & MATELAS DE SECURITE", ln=True)
    pdf.set_font("Helvetica", "", 9.2)
    pdf.set_text_color(25, 25, 25)
    pdf.multi_cell(190, 5.2, nettoyer_texte_pdf(
        f"Simulation quantitative realisee sur 1 000 scenarios de chocs d'exploitation (retards clients, variation achats) : "
        f"Tresorerie mediane projetee a 6 mois = {fmt_fcfa(monte_carlo_res['mediane'])} | "
        f"Scenario de stress extreme (Cash-Flow at Risk 95 %) = {fmt_fcfa(monte_carlo_res['cfar_95'])} | "
        f"Probabilite de tension de tresorerie = {monte_carlo_res['proba_negatif']:.1f} %."
    ))

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, "3. STRATEGIE DE PLACEMENT DE LA TRESORERIE EXCEDENTAIRE (UEMOA)", ln=True)
    pdf.set_font("Helvetica", "", 9.2)
    pdf.set_text_color(25, 25, 25)
    pdf.multi_cell(190, 5.2, nettoyer_texte_pdf(
        f"Tresorerie investissable (hors matelas de securite) : {fmt_fcfa(allocation_treso['capital_investi'])} | "
        f"Rendement annuel moyen pondere : {allocation_treso['rendement_moyen']:.2f} % | "
        f"Gains financiers nets estimes sur 12 mois : +{fmt_fcfa(allocation_treso['gain_12m'])}."
    ))

    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(90, 90, 90)
    pdf.multi_cell(190, 4.5, nettoyer_texte_pdf(
        "Avertissement : Les simulations financieres et allocations indicatives (DAT bancaires, Titres Publics UMOA-Titres, OPCVM) sont etablies a titre d'aide a la decision financiere."
    ))
    return bytes(pdf.output())

def afficher(ctx):
    dos = ctx["dos"]
    st.subheader(f"🏦 Direction Administrative & Financière (DAF) & Ingénierie Financière — {dos['raison_sociale']}")
    st.caption("Pilotage administratif OHADA, Scoring Crédit Banque & Mobile Money, Salle des Marchés UEMOA (DAT / UMOA-Titres / BRVM) et Stress-Tests Monte Carlo.")

    sp7_1, sp7_2, sp7_3, sp7_4 = st.tabs([
        "🏛️ 7.1 Direction Administrative & Gouvernance DAF",
        "💳 7.2 Scoring Crédit (Banque & Mobile Money)",
        "📈 7.3 Salle des Marchés & Placements UEMOA",
        "🎲 7.4 Simulation Monte Carlo & Mémorandum PDF"
    ])

    with sp7_1:
        st.subheader("🏛️ Secrétariat Général, Gouvernance OHADA & ROI de la DAF Externalisée")
        st.info("💼 **Positionnement Cabinet :** Pilotez l'administration complète de vos clients (contrats, assurances, obligations juridiques OHADA, PV d'Assemblée Générale) et démontrez-leur l'économie massive face au recrutement d'un DAF salarié.")

        if "gouvernance_daf" not in st.session_state:
            st.session_state["gouvernance_daf"] = {
                "1. Tenue à jour des registres légaux (RCCM, NINEA, Statuts, Registre du personnel)": True,
                "2. Contrôle et archivage des contrats clés (Baux commerciaux, Fournisseurs, Clients)": True,
                "3. Couverture Assurances obligatoires (RC Pro, Multirisque locaux, Flotte auto)": False,
                "4. Séparation stricte des pouvoirs (Double validation paiements & caisse)": True,
                "5. Arrêté annuel des comptes & convocation AGO d'approbation (< 6 mois après clôture)": False,
                "6. Tableau de bord mensuel Direction (Trésorerie, Marges, DSO Clients, Fiscalité)": True
            }

        c_gov1, c_gov2 = st.columns([3, 2])
        with c_gov1:
            st.markdown("**📋 Audit de Conformité Administrative & Gouvernance (Acte Uniforme OHADA) :**")
            nb_gov_ok = 0
            for item_g, val_g in st.session_state["gouvernance_daf"].items():
                st.session_state["gouvernance_daf"][item_g] = st.checkbox(item_g, value=val_g, key=f"gov_{item_g[:3]}")
                if st.session_state["gouvernance_daf"][item_g]:
                    nb_gov_ok += 1
            score_gov = int((nb_gov_ok / len(st.session_state["gouvernance_daf"])) * 100)
            st.session_state["score_gouvernance_p7"] = score_gov
            st.progress(score_gov / 100.0)
            st.metric("Indice de Maturité Administrative & Gouvernance", f"{score_gov} %", f"{nb_gov_ok} / {len(st.session_state['gouvernance_daf'])} piliers conformes")

        with c_gov2:
            st.markdown("**💰 Simulateur ROI : DAF Salarié vs DAF Externalisée AKSION FINEX**")
            salaire_daf_interne = st.number_input("Coût mensuel d'un DAF salarié (Brut + Charges ~1,3M à 2,5M) :", min_value=500000.0, value=1500000.0, step=100000.0, key="sal_daf7")
            forfait_aksion_daf = float(dos.get("honoraires_mensuels", 250000.0)) or 250000.0
            forfait_aksion_daf = st.number_input("Forfait mensuel DAF Externalisée AKSION FINEX :", min_value=50000.0, value=forfait_aksion_daf, step=25000.0, key="hon_daf7")
            eco_annuelle_daf = max(0.0, (salaire_daf_interne - forfait_aksion_daf) * 12)
            st.metric("Économie Annuelle Nette pour l'Entreprise", fmt_fcfa(eco_annuelle_daf), f"-{((salaire_daf_interne - forfait_aksion_daf)/salaire_daf_interne*100):.0f} % de coûts fixes")

        st.divider()
        st.markdown("**📅 Échéancier Administratif & Contractuel (Baux, Assurances, Agréments, AGO) :**")
        if "echeancier_admin_p7" not in st.session_state:
            st.session_state["echeancier_admin_p7"] = [
                {"Catégorie": "Juridique OHADA", "Document / Obligation": "Assemblée Générale Ordinaire d'approbation des comptes", "Échéance": "30/06/2027", "Statut": "🟡 À préparer"},
                {"Catégorie": "Assurance", "Document / Obligation": "Renouvellement Police Multirisque & RC Professionnelle", "Échéance": "31/03/2027", "Statut": "🟢 Actif"},
                {"Catégorie": "Immobilier", "Document / Obligation": "Révision / Renouvellement Bail Commercial Siège", "Échéance": "31/12/2027", "Statut": "🟢 Actif"},
            ]
        st.session_state["echeancier_admin_p7"] = st.data_editor(
            pd.DataFrame(st.session_state["echeancier_admin_p7"]),
            num_rows="dynamic",
            use_container_width=True,
            key="ed_admin_p7"
        ).to_dict(orient="records")

    with sp7_2:
        st.subheader("💳 Scoring Crédit Alternatif (Flux Bancaires + Mobile Money Wave / Orange Money)")
        st.caption("Modèle quantitatif conçu pour valoriser les flux Mobile Money des PME peu bancarisées auprès des banques partenaires (BOA, CBAO, Ecobank, SGBS) et institutions de financement.")

        jc_p7 = st.session_state.get("journal_central", pd.DataFrame())
        flux_bq_auto = 0.0
        flux_mm_auto = 0.0
        if not jc_p7.empty:
            c_s = jc_p7["Compte"].astype(str)
            flux_mm_auto = float(jc_p7.loc[c_s.str.startswith("52199"), "Debit"].sum())
            flux_bq_auto = float(jc_p7.loc[c_s.str.startswith("521") & (~c_s.str.startswith("52199")), "Debit"].sum())

        sc1, sc2, sc3 = st.columns(3)
        with sc1:
            flux_momo = st.number_input("Encaissements mensuels moyens Wave / Orange Money :", min_value=0.0, value=flux_mm_auto if flux_mm_auto > 0 else 6500000.0, step=250000.0, key="sc_mm7")
            flux_bq = st.number_input("Encaissements mensuels moyens Comptes Bancaires :", min_value=0.0, value=flux_bq_auto if flux_bq_auto > 0 else 4500000.0, step=250000.0, key="sc_bq7")
        with sc2:
            marge_nette_sc = st.slider("Marge nette d'exploitation estimée (%) :", 2, 45, 16, key="sc_mg7")
            anciennete_m = st.number_input("Ancienneté d'activité vérifiée (mois) :", min_value=1, max_value=240, value=24, step=3, key="sc_anc7")
        with sc3:
            incidents_p = st.number_input("Incidents de paiement / Chèques rejetés (12m) :", min_value=0, max_value=10, value=0, step=1, key="sc_inc7")
            dettes_exist = st.number_input("Échéances annuelles crédits en cours (F CFA) :", min_value=0.0, value=0.0, step=100000.0, key="sc_det7")

        res_sc = calculer_scoring_bancaire_momo(flux_momo, flux_bq, marge_nette_sc, anciennete_m, incidents_p, dettes_exist)
        st.session_state["scoring_p7"] = res_sc

        sm1, sm2, sm3, sm4 = st.columns(4)
        sm1.metric("Notation Crédit AKSION", f"{res_sc['score']} / 100", res_sc["notation"])
        sm2.metric("Capacité Remboursement / Mois", fmt_fcfa(res_sc["capacite_mensuelle"]))
        sm3.metric("Crédit Moyen Terme (24 mois)", fmt_m_fcfa(res_sc["enveloppe_24m"]), f"Taux estimé : {res_sc['taux_estime']} %")
        sm4.metric("Ligne Trésorerie Court Terme", fmt_m_fcfa(res_sc["ligne_ct"]), f"Part Mobile Money : {res_sc['ratio_momo']:.0f} %")
    with sp7_3:
        st.subheader("📈 Salle des Marchés & Gestion de Trésorerie Excédentaire (Zone UEMOA / BRVM)")
        st.caption("Optimisation du rendement de la trésorerie oisive (au-delà du matelas de sécurité) sur les instruments financiers de l'espace UEMOA (DAT bancaires, Titres Publics UMOA-Titres exonérés d'IRVM, OPCVM / BRVM).")

        t1, t2 = st.columns(2)
        with t1:
            treso_totale_pl = st.number_input("Trésorerie disponible totale (Banques + Wave/OM) :", min_value=0.0, value=25000000.0, step=1000000.0, key="tr_tot7")
            matelas_secu_pl = st.number_input("Matelas de sécurité intouchable (45 jours de charges fixes) :", min_value=0.0, value=10000000.0, step=500000.0, key="mat_sec7")
            capital_investi = max(0.0, treso_totale_pl - matelas_secu_pl)
            st.metric("Trésorerie Excédentaire Investissable", fmt_fcfa(capital_investi))

        with t2:
            pct_dat = st.slider("% Dépôts à Terme Bancaires (DAT — ~5,5 % net) :", 0, 100, 40, key="p_dat7")
            pct_umoa = st.slider("% Bons & Obligations du Trésor (UMOA-Titres — ~7,2 % net sans IRVM) :", 0, 100 - pct_dat, 45, key="p_umoa7")
            pct_brvm = max(0, 100 - pct_dat - pct_umoa)
            st.info(f"📊 Allocation automatique : **{pct_dat} % DAT Bancaires** | **{pct_umoa} % Titres Publics UMOA** | **{pct_brvm} % OPCVM / Actions BRVM (~9,5 %)**")

        rend_moyen = (pct_dat * 5.5 + pct_umoa * 7.2 + pct_brvm * 9.5) / 100.0
        gain_3m = round(capital_investi * (rend_moyen / 100.0) * (3 / 12), 0)
        gain_6m = round(capital_investi * (rend_moyen / 100.0) * (6 / 12), 0)
        gain_12m = round(capital_investi * (rend_moyen / 100.0), 0)
        gain_36m = round(capital_investi * ((1 + rend_moyen / 100.0) ** 3 - 1), 0)

        st.session_state["alloc_treso_p7"] = {
            "capital_investi": capital_investi,
            "rendement_moyen": rend_moyen,
            "gain_12m": gain_12m
        }

        pm1, pm2, pm3, pm4 = st.columns(4)
        pm1.metric("Rendement Annuel Pondéré", f"{rend_moyen:.2f} % / an")
        pm2.metric("Intérêts Nets à 3 Mois", f"+ {fmt_fcfa(gain_3m)}")
        pm3.metric("Intérêts Nets à 12 Mois", f"+ {fmt_fcfa(gain_12m)}")
        pm4.metric("Intérêts Composés à 36 Mois", f"+ {fmt_fcfa(gain_36m)}")

        df_alloc = pd.DataFrame([
            {"Instrument Financier UEMOA": "Dépôts à Terme (DAT) — Banques Sénégal / UEMOA", "Part (%)": pct_dat, "Montant Alloué (F CFA)": capital_investi * pct_dat / 100, "Taux Net Est.": "5,50 %", "Gain 12 Mois": capital_investi * (pct_dat / 100) * 0.055},
            {"Instrument Financier UEMOA": "Bons & Obligations du Trésor (UMOA-Titres — Exonéré IRVM)", "Part (%)": pct_umoa, "Montant Alloué (F CFA)": capital_investi * pct_umoa / 100, "Taux Net Est.": "7,20 %", "Gain 12 Mois": capital_investi * (pct_umoa / 100) * 0.072},
            {"Instrument Financier UEMOA": "OPCVM Obligataires & Valeurs Dividende BRVM", "Part (%)": pct_brvm, "Montant Alloué (F CFA)": capital_investi * pct_brvm / 100, "Taux Net Est.": "9,50 %", "Gain 12 Mois": capital_investi * (pct_brvm / 100) * 0.095},
        ])
        st.dataframe(df_alloc, use_container_width=True)

    with sp7_4:
        st.subheader("🎲 Simulation Quantitative Monte Carlo (1 000 Scénarios) & Mémorandum Banque")
        st.caption("Modélisation stochastique inspirée des desks de risque de Wall Street : teste la résistance de la trésorerie face à 1 000 scénarios aléatoires de retards d'encaissement et de hausse des coûts.")

        mc1, mc2, mc3 = st.columns(3)
        with mc1:
            treso_dep_mc = st.number_input("Trésorerie initiale (F CFA) :", min_value=0.0, value=15000000.0, step=500000.0, key="mc_tr7")
            enc_moy_mc = st.number_input("Encaissements mensuels moyens (F CFA) :", min_value=0.0, value=12000000.0, step=500000.0, key="mc_enc7")
        with mc2:
            dec_moy_mc = st.number_input("Décaissements mensuels moyens (F CFA) :", min_value=0.0, value=10200000.0, step=500000.0, key="mc_dec7")
            volat_enc = st.slider("Volatilité des encaissements clients (%) :", 5, 45, 20, key="mc_vol7")
        with mc3:
            horizon_mc = st.selectbox("Horizon du stress-test :", [6, 12], index=0, key="mc_hor7")

        rng = np.random.default_rng(seed=42)
        n_sim = 1000
        flux_ent = rng.normal(enc_moy_mc, enc_moy_mc * (volat_enc / 100.0), size=(n_sim, horizon_mc))
        flux_sor = rng.normal(dec_moy_mc, dec_moy_mc * 0.08, size=(n_sim, horizon_mc))
        trajectoires = treso_dep_mc + np.cumsum(flux_ent - flux_sor, axis=1)
        finaux = trajectoires[:, -1]

        mediane_mc = float(np.median(finaux))
        cfar_95 = float(np.percentile(finaux, 5))
        optimiste_95 = float(np.percentile(finaux, 95))
        proba_neg = float(np.mean(np.min(trajectoires, axis=1) < 0) * 100.0)

        st.session_state["mc_res_p7"] = {
            "mediane": mediane_mc,
            "cfar_95": cfar_95,
            "proba_negatif": proba_neg
        }

        mk1, mk2, mk3, mk4 = st.columns(4)
        mk1.metric(f"Trésorerie Médiane (M+{horizon_mc})", fmt_m_fcfa(mediane_mc))
        mk2.metric("Cash-Flow at Risk (Stress 95 %)", fmt_m_fcfa(cfar_95), "Scénario pessimiste extrême")
        mk3.metric("Scénario Favorable (Top 5 %)", fmt_m_fcfa(optimiste_95))
        mk4.metric("Probabilité Tension Trésorerie", f"{proba_neg:.1f} %", "Risque de découvert sur la période")

        df_mc_chart = pd.DataFrame({
            "Mois": [f"M+{i+1}" for i in range(horizon_mc)],
            "Scénario Optimiste (95%)": np.percentile(trajectoires, 95, axis=0),
            "Trajectoire Médiane (50%)": np.median(trajectoires, axis=0),
            "Cash-Flow at Risk / Stress (5%)": np.percentile(trajectoires, 5, axis=0)
        }).set_index("Mois")
        st.line_chart(df_mc_chart)

        st.divider()
        sc_cur = st.session_state.get("scoring_p7", calculer_scoring_bancaire_momo(6500000.0, 4500000.0, 16, 24, 0, 0.0))
        al_cur = st.session_state.get("alloc_treso_p7", {"capital_investi": capital_investi, "rendement_moyen": rend_moyen, "gain_12m": gain_12m})
        mc_cur = st.session_state["mc_res_p7"]
        gov_cur = st.session_state.get("score_gouvernance_p7", 67)

        memo_bytes = generer_memorandum_bancaire_pdf(dos, sc_cur, al_cur, mc_cur, gov_cur)
        st.download_button(
            "🏛️ Télécharger le Mémorandum Financier, Gouvernance & Dossier Banque (PDF)",
            data=memo_bytes,
            file_name=f"Memorandum_DAF_Banque_{dos['raison_sociale'].replace(' ', '_')}.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True
        )
