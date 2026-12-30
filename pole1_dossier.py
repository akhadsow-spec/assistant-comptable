import streamlit as st
import pandas as pd
import io
import os
from datetime import datetime
from fpdf import FPDF
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

def fmt_fcfa(val):
    return f"{val:,.0f} FCFA".replace(",", " ")

def fmt_m_fcfa(val):
    if abs(val) >= 1_000_000:
        return f"{val / 1_000_000:,.2f} M FCFA".replace(",", " ").replace(".", ",")
    return fmt_fcfa(val)

def construire_etats_financiers_syscohada(jc_df):
    soldes_d = {}
    soldes_c = {}
    libelles_cpt = {}
    if not jc_df.empty:
        grp = jc_df.groupby("Compte", as_index=False).agg({"Libelle": "first", "Debit": "sum", "Credit": "sum"})
        for _, r in grp.iterrows():
            cpt = str(r["Compte"]).strip()
            if not cpt or not cpt[0].isdigit():
                continue
            libelles_cpt[cpt] = str(r["Libelle"]).strip()
            diff = float(r["Debit"]) - float(r["Credit"])
            if diff > 0:
                soldes_d[cpt] = diff
            elif diff < 0:
                soldes_c[cpt] = abs(diff)

    def sum_deb(prefixes):
        return sum(v for k, v in soldes_d.items() if k.startswith(prefixes))

    def sum_cred(prefixes):
        return sum(v for k, v in soldes_c.items() if k.startswith(prefixes))

    ventes_march = sum_cred(("701",))
    achats_march = sum_deb(("601", "6031"))
    marge_comm = ventes_march - achats_march

    prod_vendue = sum_cred(("702", "703", "704", "705", "706"))
    autres_prod_exp = sum_cred(("707", "71", "72", "73", "75", "78"))
    chiffre_affaires = ventes_march + prod_vendue + sum_cred(("707",))

    achats_mat_fourn = sum_deb(("602", "6032", "6033", "604", "605", "608"))
    transports = sum_deb(("61",))
    services_ext = sum_deb(("62", "63"))
    impots_taxes = sum_deb(("64",))
    autres_charges = sum_deb(("65",))

    valeur_ajoutee = (marge_comm + prod_vendue + autres_prod_exp) - (
        achats_mat_fourn + transports + services_ext + impots_taxes + autres_charges
    )
    charges_personnel = sum_deb(("66",))
    ebe = valeur_ajoutee - charges_personnel

    reprises_prov = sum_cred(("791", "798", "799"))
    dotations_amort = sum_deb(("681", "691"))
    resultat_exploitation = ebe + reprises_prov - dotations_amort

    revenus_fin = sum_cred(("77", "797"))
    frais_fin = sum_deb(("67", "697"))
    resultat_financier = revenus_fin - frais_fin
    rao = resultat_exploitation + resultat_financier

    prod_hao = sum_cred(("82", "84", "86", "88"))
    charges_hao = sum_deb(("81", "83", "85"))
    rhao = prod_hao - charges_hao

    impots_resultat = sum_deb(("89",))
    resultat_net = rao + rhao - impots_resultat

    immo_incorp_brut = sum_deb(("21",))
    immo_incorp_amort = sum_cred(("281", "291"))
    immo_corp_brut = sum_deb(("22", "23", "24"))
    immo_corp_amort = sum_cred(("282", "283", "284", "292", "293", "294"))
    immo_fin_brut = sum_deb(("25", "26", "27"))
    immo_fin_amort = sum_cred(("295", "296", "297"))

    actif_immo_brut = immo_incorp_brut + immo_corp_brut + immo_fin_brut
    actif_immo_amort = immo_incorp_amort + immo_corp_amort + immo_fin_amort
    actif_immo_net = actif_immo_brut - actif_immo_amort

    stocks_brut = sum_deb(("3",))
    stocks_deprec = sum_cred(("39",))
    stocks_net = stocks_brut - stocks_deprec

    clients_brut = sum_deb(("411", "412", "413", "414", "415", "416", "418"))
    clients_deprec = sum_cred(("491",))
    clients_net = clients_brut - clients_deprec

    autres_creances = sum_deb(("409", "42", "43", "44", "45", "46", "47", "48"))
    actif_circulant_net = stocks_net + clients_net + autres_creances

    banques_etab = sum_deb(("51", "52", "53", "54"))
    caisse_esp = sum_deb(("57", "58"))
    tresorerie_actif = banques_etab + caisse_esp

    total_actif_net = actif_immo_net + actif_circulant_net + tresorerie_actif

    capital = sum_cred(("101", "102", "103", "104")) - sum_deb(("109",))
    reserves_report = sum_cred(("11", "12")) - sum_deb(("12",))
    subventions_prov_reg = sum_cred(("14", "15"))
    capitaux_propres = capital + reserves_report + subventions_prov_reg + resultat_net

    emprunts_dettes_fin = sum_cred(("16", "17", "18"))
    provisions_risques = sum_cred(("19",))
    ressources_stables = capitaux_propres + emprunts_dettes_fin + provisions_risques

    fournisseurs_dettes = sum_cred(("401", "402", "404", "408"))
    dettes_fisc_soc = sum_cred(("42", "43", "44"))
    autres_dettes_circ = sum_cred(("419", "45", "46", "47", "48", "499"))
    passif_circulant = fournisseurs_dettes + dettes_fisc_soc + autres_dettes_circ

    tresorerie_passif = sum_cred(("52", "56"))
    total_passif = ressources_stables + passif_circulant + tresorerie_passif

    cafg = resultat_net + dotations_amort - reprises_prov
    bfr_total = actif_circulant_net - passif_circulant
    flux_activite = cafg - bfr_total
    flux_investissement = -actif_immo_brut
    flux_financement = max(0.0, capital) + emprunts_dettes_fin
    tresorerie_nette = tresorerie_actif - tresorerie_passif
    diagnostics_ia = []
    tot_d_brut = float(jc_df["Debit"].sum()) if not jc_df.empty else 0.0
    tot_c_brut = float(jc_df["Credit"].sum()) if not jc_df.empty else 0.0
    if abs(tot_d_brut - tot_c_brut) >= 1:
        diagnostics_ia.append({
            "type": "DESEQUILIBRE_JOURNAL",
            "severite": "🔴 BLOQUANT — ÉQUILIBRE COMPTABLE",
            "compte": "JOURNAL",
            "montant": abs(tot_d_brut - tot_c_brut),
            "titre": f"Déséquilibre brut du Journal Central ({fmt_fcfa(abs(tot_d_brut - tot_c_brut))})",
            "explication": f"Total Débit = {fmt_fcfa(tot_d_brut)} vs Total Crédit = {fmt_fcfa(tot_c_brut)}. Aucun état financier ne peut être édité tant que le Journal n'est pas équilibré.",
            "options_legales": ["471000 - Compte d'attente (en attente de la pièce manquante)"]
        })

    for cpt, mnt in soldes_c.items():
        if cpt.startswith("57") and mnt > 0:
            diagnostics_ia.append({
                "type": "CAISSE_CREDITRICE",
                "severite": "🔴 CRITIQUE — RISQUE REJET DE COMPTABILITÉ (DGID / CAC)",
                "compte": cpt,
                "montant": mnt,
                "titre": f"Caisse créditrice détectée sur le compte `{cpt}` ({fmt_fcfa(mnt)})",
                "explication": "Une caisse créditrice constitue une irrégularité grave entraînant le rejet de la comptabilité et une taxation d'office par l'administration fiscale. L'application refuse de masquer ce solde au passif. Sélectionnez l'origine réelle justifiée par pièces :",
                "options_legales": [
                    "462000 - Associés, comptes courants (Dépenses payées personnellement par le dirigeant sur justificatifs)",
                    "104000 - Compte de l'exploitant (Apport personnel en espèces de l'entrepreneur individuel)",
                    "411000 - Clients (Encaissements clients en espèces omis au brouillard de caisse - joindre reçus)"
                ]
            })
        elif cpt.startswith("411") and mnt > 0:
            diagnostics_ia.append({
                "type": "CLIENT_CREDITEUR",
                "severite": "🟠 NON-CONFORMITÉ SYSCOHADA — PRÉSENTATION BILAN",
                "compte": cpt,
                "montant": mnt,
                "titre": f"Solde créditeur anormal sur client ordinaire `{cpt}` ({fmt_fcfa(mnt)})",
                "explication": "En SYSCOHADA, un compte 411 ne doit pas rester créditeur à la clôture (ce qui crée un écart de présentation au bilan). S'il s'agit d'un acompte reçu sur commande non encore facturée, il doit être porté au compte 419100.",
                "options_legales": [
                    "419100 - Clients, avances et acomptes reçus sur commandes (Reclassement normatif SYSCOHADA)",
                    "706000 - Prestations de services / Ventes (Facture définitive omise - joindre facture client)"
                ]
            })

    for cpt, mnt in soldes_d.items():
        if cpt.startswith("47") and mnt > 0:
            diagnostics_ia.append({
                "type": "COMPTE_ATTENTE",
                "severite": "🟠 ALERTE CLÔTURE & FISCALE — COMPTE D'ATTENTE NON APURÉ",
                "compte": cpt,
                "montant": mnt,
                "titre": f"Compte d'attente `{cpt}` non soldé ({fmt_fcfa(mnt)})",
                "explication": "Tout compte 471 doit être apuré avant clôture sur la base de pièces justificatives probantes. Choisissez l'imputation réelle correspondant aux pièces retrouvées :",
                "options_legales": [
                    "601000 - Achats de marchandises / Matières (Facture fournisseur retrouvée)",
                    "622000 - Locations, entretien et services extérieurs (Facture prestataire retrouvée)",
                    "401000 - Fournisseurs (Règlement fournisseur non affecté)",
                    "462000 - Associés, comptes courants (Dépense sans justificatif fiscalement non déductible imputée au dirigeant)"
                ]
            })
        elif cpt.startswith("401") and mnt > 0:
            diagnostics_ia.append({
                "type": "FOURNISSEUR_DEBITEUR",
                "severite": "🟡 VIGILANCE SYSCOHADA — PRÉSENTATION TIERS",
                "compte": cpt,
                "montant": mnt,
                "titre": f"Solde débiteur sur fournisseur ordinaire `{cpt}` ({fmt_fcfa(mnt)})",
                "explication": "Les avances et acomptes versés aux fournisseurs doivent figurer au compte 409100 (Actif circulant) et non en moins des dettes fournisseurs 401.",
                "options_legales": [
                    "409100 - Fournisseurs, avances et acomptes versés sur commandes (Reclassement normatif SYSCOHADA)"
                ]
            })

    bilan_actif_rows = [
        ["ACTIF IMMOBILISÉ", "", "", ""],
        ["Immobilisations incorporelles (21)", immo_incorp_brut, immo_incorp_amort, immo_incorp_brut - immo_incorp_amort],
        ["Immobilisations corporelles (22 à 24)", immo_corp_brut, immo_corp_amort, immo_corp_brut - immo_corp_amort],
        ["Immobilisations financières (25 à 27)", immo_fin_brut, immo_fin_amort, immo_fin_brut - immo_fin_amort],
        ["TOTAL ACTIF IMMOBILISÉ (I)", actif_immo_brut, actif_immo_amort, actif_immo_net],
        ["ACTIF CIRCULANT", "", "", ""],
        ["Stocks et en-cours (Classe 3)", stocks_brut, stocks_deprec, stocks_net],
        ["Clients et comptes rattachés (411-418)", clients_brut, clients_deprec, clients_net],
        ["Fournisseurs débiteurs & autres créances (409, 42-48)", autres_creances, 0.0, autres_creances],
        ["TOTAL ACTIF CIRCULANT (II)", stocks_brut + clients_brut + autres_creances, stocks_deprec + clients_deprec, actif_circulant_net],
        ["TRÉSORERIE - ACTIF", "", "", ""],
        ["Banques, chèques postaux & assimilés (51-54)", banques_etab, 0.0, banques_etab],
        ["Caisse & régies d'avances (57-58)", caisse_esp, 0.0, caisse_esp],
        ["TOTAL TRÉSORERIE - ACTIF (III)", tresorerie_actif, 0.0, tresorerie_actif],
        ["TOTAL GÉNÉRAL ACTIF (I + II + III)", actif_immo_brut + stocks_brut + clients_brut + autres_creances + tresorerie_actif, actif_immo_amort + stocks_deprec + clients_deprec, total_actif_net]
    ]

    bilan_passif_rows = [
        ["CAPITAUX PROPRES ET RESSOURCES ASSIMILÉES", ""],
        ["Capital social / personnel (10)", capital],
        ["Réserves et Report à nouveau (11, 12)", reserves_report],
        ["Résultat net de l'exercice (13)", resultat_net],
        ["Subventions & provisions réglementées (14, 15)", subventions_prov_reg],
        ["TOTAL CAPITAUX PROPRES (I)", capitaux_propres],
        ["DETTES FINANCIÈRES ET RESSOURCES ASSIMILÉES", ""],
        ["Emprunts et dettes financières (16 à 18)", emprunts_dettes_fin],
        ["Provisions financières pour risques et charges (19)", provisions_risques],
        ["TOTAL RESSOURCES STABLES (I + II)", ressources_stables],
        ["PASSIF CIRCULANT", ""],
        ["Clients, avances et acomptes reçus (419)", sum_cred(("419",))],
        ["Fournisseurs et comptes rattachés (401-408)", fournisseurs_dettes],
        ["Dettes fiscales et sociales (42, 43, 44)", dettes_fisc_soc],
        ["Autres dettes & comptes courants associés (45-48)", sum_cred(("45", "46", "47", "48", "499"))],
        ["TOTAL PASSIF CIRCULANT (III)", passif_circulant],
        ["TRÉSORERIE - PASSIF", ""],
        ["Banques, crédits de trésorerie & découverts (52/56)", tresorerie_passif],
        ["TOTAL GÉNÉRAL PASSIF (I + II + III + IV)", total_passif]
    ]

    compte_resultat_rows = [
        ["Ventes de marchandises (701)", ventes_march],
        ["Achats de marchandises & variation stocks (601, 6031)", -achats_march],
        ["MARGE COMMERCIALE (A)", marge_comm],
        ["Production vendue & prestations (702 à 706)", prod_vendue],
        ["Autres produits d'exploitation (707, 71-75, 78)", autres_prod_exp],
        ["Achats de matières, fournitures & transports (602-608, 61)", -(achats_mat_fourn + transports)],
        ["Services extérieurs & impôts/taxes (62, 63, 64, 65)", -(services_ext + impots_taxes + autres_charges)],
        ["VALEUR AJOUTÉE (VA)", valeur_ajoutee],
        ["Charges de personnel (66)", -charges_personnel],
        ["EXCÉDENT BRUT D'EXPLOITATION (EBE)", ebe],
        ["Reprises d'amortissements et provisions (79)", reprises_prov],
        ["Dotations aux amortissements et provisions (68, 69)", -dotations_amort],
        ["RÉSULTAT D'EXPLOITATION (RE)", resultat_exploitation],
        ["Revenus financiers (77)", revenus_fin],
        ["Frais financiers et charges assimilées (67)", -frais_fin],
        ["RÉSULTAT FINANCIER (RF)", resultat_financier],
        ["RÉSULTAT DES ACTIVITÉS ORDINAIRES (RAO)", rao],
        ["Résultat Hors Activités Ordinaires (RHAO)", rhao],
        ["Impôts sur le résultat (89)", -impots_resultat],
        ["RÉSULTAT NET DE l'EXERCICE", resultat_net]
    ]

    tft_rows = [
        ["Capacité d'Autofinancement Globale (CAFG)", cafg],
        ["Variation / Niveau du Besoin en Fonds de Roulement (BFR)", -bfr_total],
        ["Flux de trésorerie provenant des activités opérationnelles (A)", flux_activite],
        ["Flux de trésorerie provenant des activités d'investissement (B)", flux_investissement],
        ["Flux de trésorerie provenant des activités de financement (C)", flux_financement],
        ["TRÉSORERIE NETTE DE CLÔTURE (Actif - Passif)", tresorerie_nette]
    ]

    return {
        "bilan_actif": bilan_actif_rows,
        "bilan_passif": bilan_passif_rows,
        "compte_resultat": compte_resultat_rows,
        "tft": tft_rows,
        "tot_actif": total_actif_net,
        "tot_passif": total_passif,
        "resultat_net": resultat_net,
        "chiffre_affaires": chiffre_affaires,
        "cafg": cafg,
        "tresorerie_nette": tresorerie_nette,
        "diagnostics_ia": diagnostics_ia,
        "tot_d_brut": tot_d_brut,
        "tot_c_brut": tot_c_brut
    }
def exporter_etats_syscohada_excel(dos, etats):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        if "Sheet" in writer.book.sheetnames:
            del writer.book["Sheet"]

        fill_hdr = PatternFill(start_color="0F2537", end_color="0F2537", fill_type="solid")
        fill_sub = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
        font_hdr = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        font_sub = Font(name="Calibri", size=10, bold=True, color="0F2537")
        thin = Side(border_style="thin", color="BFBFBF")
        med = Side(border_style="medium", color="0F2537")
        b_cell = Border(left=thin, right=thin, top=thin, bottom=thin)
        b_tot = Border(left=thin, right=thin, top=med, bottom=med)
        fmt_xof = '#,##0 "FCFA"'

        ws_a = writer.book.create_sheet(title="1_Bilan_Actif_SYSCOHADA")
        ws_a.merge_cells("A1:D1")
        ws_a["A1"] = f"BILAN ACTIF SYSCOHADA - {dos['raison_sociale']} (Exercice {dos['exercice']})"
        ws_a["A1"].font = font_hdr
        ws_a["A1"].fill = fill_hdr
        ws_a["A1"].alignment = Alignment(horizontal="center")
        ws_a.append(["Rubriques de l'Actif", "Brut (FCFA)", "Amort. / Deprec.", "Net (FCFA)"])
        for c in range(1, 5):
            ws_a.cell(2, c).font = font_hdr
            ws_a.cell(2, c).fill = fill_hdr
        for r_a in etats["bilan_actif"]:
            ws_a.append(r_a)
            mr = ws_a.max_row
            is_tot = str(r_a[0]).startswith("TOTAL") or r_a[1] == ""
            for c in range(1, 5):
                cell = ws_a.cell(mr, c)
                cell.border = b_tot if str(r_a[0]).startswith("TOTAL") else b_cell
                if is_tot:
                    cell.font = font_sub
                    cell.fill = fill_sub
                if c >= 2 and isinstance(r_a[c - 1], (int, float)):
                    cell.number_format = fmt_xof
        ws_a.column_dimensions["A"].width = 48
        for col_l in ["B", "C", "D"]:
            ws_a.column_dimensions[col_l].width = 22

        ws_p = writer.book.create_sheet(title="2_Bilan_Passif_SYSCOHADA")
        ws_p.merge_cells("A1:B1")
        ws_p["A1"] = f"BILAN PASSIF SYSCOHADA - {dos['raison_sociale']} (Exercice {dos['exercice']})"
        ws_p["A1"].font = font_hdr
        ws_p["A1"].fill = fill_hdr
        ws_p["A1"].alignment = Alignment(horizontal="center")
        ws_p.append(["Rubriques du Passif", "Net (FCFA)"])
        for c in range(1, 3):
            ws_p.cell(2, c).font = font_hdr
            ws_p.cell(2, c).fill = fill_hdr
        for r_p in etats["bilan_passif"]:
            ws_p.append(r_p)
            mr = ws_p.max_row
            is_tot = str(r_p[0]).startswith("TOTAL") or r_p[1] == ""
            for c in range(1, 3):
                cell = ws_p.cell(mr, c)
                cell.border = b_tot if str(r_p[0]).startswith("TOTAL") else b_cell
                if is_tot:
                    cell.font = font_sub
                    cell.fill = fill_sub
                if c == 2 and isinstance(r_p[1], (int, float)):
                    cell.number_format = fmt_xof
        ws_p.column_dimensions["A"].width = 56
        ws_p.column_dimensions["B"].width = 24

        ws_r = writer.book.create_sheet(title="3_Compte_Resultat")
        ws_r.merge_cells("A1:B1")
        ws_r["A1"] = f"COMPTE DE RESULTAT SYSCOHADA - {dos['raison_sociale']} (Exercice {dos['exercice']})"
        ws_r["A1"].font = font_hdr
        ws_r["A1"].fill = fill_hdr
        ws_r["A1"].alignment = Alignment(horizontal="center")
        ws_r.append(["Libelles des Produits, Charges & Soldes", "Montant (FCFA)"])
        for c in range(1, 3):
            ws_r.cell(2, c).font = font_hdr
            ws_r.cell(2, c).fill = fill_hdr
        for r_c in etats["compte_resultat"]:
            ws_r.append(r_c)
            mr = ws_r.max_row
            is_solde = str(r_c[0]).isupper()
            for c in range(1, 3):
                cell = ws_r.cell(mr, c)
                cell.border = b_tot if is_solde else b_cell
                if is_solde:
                    cell.font = font_sub
                    cell.fill = fill_sub
                if c == 2:
                    cell.number_format = fmt_xof
        ws_r.column_dimensions["A"].width = 56
        ws_r.column_dimensions["B"].width = 24

        ws_t = writer.book.create_sheet(title="4_Flux_Tresorerie_TFT")
        ws_t.merge_cells("A1:B1")
        ws_t["A1"] = f"TABLEAU DES FLUX DE TRESORERIE (TFT) - {dos['raison_sociale']}"
        ws_t["A1"].font = font_hdr
        ws_t["A1"].fill = fill_hdr
        ws_t.append(["Rubriques de Flux", "Montant (FCFA)"])
        for r_t in etats["tft"]:
            ws_t.append(r_t)
            mr = ws_t.max_row
            ws_t.cell(mr, 2).number_format = fmt_xof
            for c in range(1, 3):
                ws_t.cell(mr, c).border = b_cell
        ws_t.column_dimensions["A"].width = 56
        ws_t.column_dimensions["B"].width = 24

    return buf.getvalue()

def exporter_etats_syscohada_pdf(dos, etats, nettoyer_texte_pdf):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    pdf.set_fill_color(15, 37, 55)
    pdf.rect(10, 10, 190, 24, "F")
    if os.path.exists("logo_aksion_bleu.jpg"):
        pdf.image("logo_aksion_bleu.jpg", x=174, y=11.5, w=21)
    pdf.set_xy(14, 13)
    pdf.set_font("Helvetica", "B", 11.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(158, 6, nettoyer_texte_pdf(f"ETATS FINANCIERS ANNUELS SYSCOHADA - {dos['raison_sociale'].upper()}"), ln=True)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(212, 172, 13)
    pdf.cell(158, 5, nettoyer_texte_pdf(f"Cabinet AKSION FINEX | Exercice : {dos['exercice']} | NINEA : {dos.get('identifiant_fiscal') or 'En cours'} | {datetime.now().strftime('%d/%m/%Y')}"), ln=True)

    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, nettoyer_texte_pdf("1. BILAN ACTIF (EN FCFA)"), ln=True)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_fill_color(27, 79, 114)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(85, 6, "Rubrique", border=1, fill=True)
    pdf.cell(35, 6, "Brut", border=1, fill=True, align="R")
    pdf.cell(35, 6, "Amort./Deprec.", border=1, fill=True, align="R")
    pdf.cell(35, 6, "Net", border=1, fill=True, align="R")
    pdf.ln()
    pdf.set_text_color(20, 20, 20)
    for r in etats["bilan_actif"]:
        is_b = str(r[0]).startswith("TOTAL") or r[1] == ""
        pdf.set_font("Helvetica", "B" if is_b else "", 8.5)
        pdf.cell(85, 5.5, nettoyer_texte_pdf(str(r[0])), border=1)
        for idx_c in range(1, 4):
            val_s = f"{r[idx_c]:,.0f}".replace(",", " ") if isinstance(r[idx_c], (int, float)) else ""
            pdf.cell(35, 5.5, val_s, border=1, align="R")
        pdf.ln()

    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, nettoyer_texte_pdf("2. BILAN PASSIF (EN FCFA)"), ln=True)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_fill_color(27, 79, 114)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(140, 6, "Rubrique", border=1, fill=True)
    pdf.cell(50, 6, "Net (FCFA)", border=1, fill=True, align="R")
    pdf.ln()
    pdf.set_text_color(20, 20, 20)
    for r in etats["bilan_passif"]:
        is_b = str(r[0]).startswith("TOTAL") or r[1] == ""
        pdf.set_font("Helvetica", "B" if is_b else "", 8.5)
        pdf.cell(140, 5.5, nettoyer_texte_pdf(str(r[0])), border=1)
        val_s = f"{r[1]:,.0f}".replace(",", " ") if isinstance(r[1], (int, float)) else ""
        pdf.cell(50, 5.5, val_s, border=1, align="R")
        pdf.ln()

    pdf.add_page()
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, nettoyer_texte_pdf("3. COMPTE DE RESULTAT EN CASCADE (EN FCFA)"), ln=True)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_fill_color(27, 79, 114)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(140, 6, "Soldes Intermediaires & Postes", border=1, fill=True)
    pdf.cell(50, 6, "Montant (FCFA)", border=1, fill=True, align="R")
    pdf.ln()
    pdf.set_text_color(20, 20, 20)
    for r in etats["compte_resultat"]:
        is_b = str(r[0]).isupper()
        pdf.set_font("Helvetica", "B" if is_b else "", 8.5)
        pdf.cell(140, 5.5, nettoyer_texte_pdf(str(r[0])), border=1)
        pdf.cell(50, 5.5, f"{r[1]:,.0f}".replace(",", " "), border=1, align="R")
        pdf.ln()

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, nettoyer_texte_pdf("4. TABLEAU DES FLUX DE TRESORERIE (TFT)"), ln=True)
    pdf.set_text_color(20, 20, 20)
    for r in etats["tft"]:
        pdf.set_font("Helvetica", "B" if "TRESORERIE" in nettoyer_texte_pdf(str(r[0])) else "", 8.5)
        pdf.cell(140, 5.5, nettoyer_texte_pdf(str(r[0])), border=1)
        pdf.cell(50, 5.5, f"{r[1]:,.0f}".replace(",", " "), border=1, align="R")
        pdf.ln()

    return bytes(pdf.output())

def afficher(ctx):
    dos = ctx["dos"]
    lire_un_fichier = ctx["lire_un_fichier"]
    trouver_index_colonne = ctx["trouver_index_colonne"]
    nettoyer_montant = ctx["nettoyer_montant"]
    nettoyer_texte_pdf = ctx["nettoyer_texte_pdf"]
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

    sp1_1, sp1_2, sp1_3, sp1_4 = st.tabs([
        "🚀 1.1 Ouverture / Reprise Exercice",
        "📒 1.2 Journal Central & Classement CAC",
        "✅ 1.3 Checklist Contrôle Mensuel (10 pts)",
        "📑 1.4 États Financiers Officiels SYSCOHADA (Bilan & Résultat)"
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

                st.metric("Total Actif Inventorié", fmt_fcfa(tot_actif_init))
                st.metric("Capital Initial Calculé (Actif - Dettes)", fmt_fcfa(capital_calcule))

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
                    lignes_ouv = []
                    for cpt, lib, deb, cred, mt in postes:
                        if deb > 0 or cred > 0:
                            lignes_ouv.append({"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": cpt, "Libelle": lib, "Debit": deb, "Credit": cred})
                    if capital_calcule >= 0:
                        lignes_ouv.append({"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": f"{num_cap}000", "Libelle": "Capital initial d'ouverture (Inventaire)", "Debit": 0.0, "Credit": capital_calcule})
                    else:
                        lignes_ouv.append({"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": f"{num_cap}000", "Libelle": "Situation nette initiale débitrice", "Debit": abs(capital_calcule), "Credit": 0.0})
                    chrono_ouv = enregistrer_operation_comptable(lignes_ouv, "Ouverture")
                    if val_creances > 0:
                        creer_titre_ouvert("Client (411)", "OUV-CLI-001", "Clients Repris à l'Ouverture", dt_op, 30, val_creances)
                    if val_fourn > 0:
                        creer_titre_ouvert("Fournisseur (401)", "OUV-FRN-001", "Fournisseurs Repris à l'Ouverture", dt_op, 30, val_fourn)
                    st.success(f"✅ Bilan d'ouverture (Journal AN) généré sous le Chrono `{chrono_ouv}` !")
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
                            chrono_rep = enregistrer_operation_comptable(lignes_rep, "Reprise AN")
                            st.success(f"✅ {len(lignes_rep)} lignes d'à-nouveaux injectées sous le Chrono `{chrono_rep}` !")

    with sp1_2:
        st.subheader("📒 Journal Général Central, Balance Générale & Bordereau de Classement CAC")
        jc = st.session_state["journal_central"]
        if jc.empty:
            st.warning("Le Journal Central de ce dossier est vide pour l'instant.")
        else:
            filtre_mode = st.selectbox("Filtrer les écritures par Banque / Caisse / Journal :", ["Toutes les écritures"] + sorted(jc["Mode_Tresorerie"].dropna().unique().tolist()))
            jc_view = jc if filtre_mode == "Toutes les écritures" else jc[jc["Mode_Tresorerie"] == filtre_mode]

            tot_d_jc = jc_view["Debit"].sum()
            tot_c_jc = jc_view["Credit"].sum()
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Débit Affiché", fmt_m_fcfa(tot_d_jc), fmt_fcfa(tot_d_jc))
            m2.metric("Total Crédit Affiché", fmt_m_fcfa(tot_c_jc), fmt_fcfa(tot_c_jc))
            m3.metric("Contrôle Équilibre (Écart)", fmt_fcfa(tot_d_jc - tot_c_jc))

            t_jc, t_bg, t_cac = st.tabs(["📜 Journal Général Central", "⚖️ Balance Générale SYSCOHADA", "🗂️ Bordereau Classement CAC"])
            with t_jc:
                st.dataframe(jc_view, use_container_width=True)
                if st.button("🗑️ Vider le Journal Central", key="btn_clear_jc"):
                    st.session_state["journal_central"] = pd.DataFrame(columns=["Chrono_Classement", "Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit", "Mode_Tresorerie"])
                    st.rerun()
            with t_bg:
                bg = jc.groupby("Compte", as_index=False).agg({"Libelle": "first", "Debit": "sum", "Credit": "sum"})
                bg["Solde Debiteur"] = (bg["Debit"] - bg["Credit"]).clip(lower=0)
                bg["Solde Crediteur"] = (bg["Credit"] - bg["Debit"]).clip(lower=0)
                st.dataframe(bg, use_container_width=True)
            with t_cac:
                st.markdown("**🗂️ Index Officiel de Classement des Pièces Comptables (À imprimer en tête des classeurs pour le Commissaire aux Comptes)**")
                st.caption("Codification : `AN-00` (À-Nouveaux) | `AC-10` (Achats) | `VE-20` (Ventes) | `BQ-30` (Banques) | `CA-40` (Caisse) | `OD-50` (Opérations Diverses)")
                if "Chrono_Classement" in jc.columns:
                    bordereau_cac = jc.groupby("Chrono_Classement", as_index=False).agg({
                        "Date": "first",
                        "Journal": "first",
                        "Piece": "first",
                        "Libelle": "first",
                        "Debit": "sum",
                        "Mode_Tresorerie": "first"
                    }).rename(columns={
                        "Chrono_Classement": "N° Chrono Classeur",
                        "Piece": "Réf. Facture / Pièce",
                        "Debit": "Montant Total (FCFA)",
                        "Mode_Tresorerie": "Origine / Fichier Archivé"
                    })
                    st.dataframe(bordereau_cac, use_container_width=True)
                    pdf_cac = FPDF()
                    pdf_cac.add_page()
                    pdf_cac.set_fill_color(15, 37, 55)
                    pdf_cac.rect(10, 10, 190, 22, "F")
                    if os.path.exists("logo_aksion_bleu.jpg"):
                        pdf_cac.image("logo_aksion_bleu.jpg", x=176, y=11.5, w=19)
                    pdf_cac.set_xy(14, 13)
                    pdf_cac.set_font("Helvetica", "B", 11)
                    pdf_cac.set_text_color(255, 255, 255)
                    pdf_cac.cell(160, 6, nettoyer_texte_pdf(f"BORDEREAU DE CLASSEMENT CAC - {dos['raison_sociale']}"), ln=True)
                    pdf_cac.set_x(14)
                    pdf_cac.set_font("Helvetica", "", 8.5)
                    pdf_cac.set_text_color(212, 172, 13)
                    pdf_cac.cell(160, 5, nettoyer_texte_pdf(f"Cabinet AKSION FINEX | Exercice {dos['exercice']} | Edite le {datetime.now().strftime('%d/%m/%Y')}"), ln=True)
                    pdf_cac.ln(8)
                    pdf_cac.set_text_color(20, 20, 20)
                    pdf_cac.set_font("Helvetica", "B", 8.5)
                    pdf_cac.cell(28, 6, "Chrono", border=1)
                    pdf_cac.cell(24, 6, "Date", border=1)
                    pdf_cac.cell(35, 6, "Ref. Piece", border=1)
                    pdf_cac.cell(73, 6, "Libelle / Tiers", border=1)
                    pdf_cac.cell(30, 6, "Montant", border=1, align="R", ln=True)
                    pdf_cac.set_font("Helvetica", "", 8)
                    for _, rb_c in bordereau_cac.iterrows():
                        pdf_cac.cell(28, 5.5, nettoyer_texte_pdf(str(rb_c["N° Chrono Classeur"])), border=1)
                        pdf_cac.cell(24, 5.5, nettoyer_texte_pdf(str(rb_c["Date"])), border=1)
                        pdf_cac.cell(35, 5.5, nettoyer_texte_pdf(str(rb_c["Réf. Facture / Pièce"])[:18]), border=1)
                        pdf_cac.cell(73, 5.5, nettoyer_texte_pdf(str(rb_c["Libelle"])[:40]), border=1)
                        pdf_cac.cell(30, 5.5, f"{rb_c['Montant Total (FCFA)']:,.0f}".replace(",", " "), border=1, align="R", ln=True)
                    st.download_button(
                        "📄 Télécharger l'Index de Classement CAC (PDF à imprimer pour les classeurs)",
                        data=bytes(pdf_cac.output()),
                        file_name=f"Bordereau_Classement_CAC_{dos['raison_sociale'].replace(' ', '_')}.pdf",
                        mime="application/pdf",
                        type="primary",
                        key="dl_bordereau_cac"
                    )
    with sp1_3:
        st.subheader("✅ Checklist de Contrôle Mensuel Senior (SYSCOHADA)")
        nb_ok_chk = 0
        for item_chk, val_chk in st.session_state["checklist_mensuelle"].items():
            st.session_state["checklist_mensuelle"][item_chk] = st.checkbox(item_chk, value=val_chk, key=f"chk_{item_chk[:3]}")
            if st.session_state["checklist_mensuelle"][item_chk]:
                nb_ok_chk += 1
        st.progress(nb_ok_chk / 10.0)
        st.info(f"Progression de la clôture mensuelle : **{nb_ok_chk} / 10 contrôles validés**.")

    with sp1_4:
        st.subheader(f"📑 Liasse & États Financiers Officiels SYSCOHADA Révisé — {dos['raison_sociale']} ({dos['exercice']})")
        jc_etats = st.session_state["journal_central"]
        if jc_etats.empty:
            st.info("Saisissez des écritures ou importez une balance (en Pôle 1.1 ou Pôle 5.1) pour générer automatiquement le Bilan Actif/Passif, le Compte de Résultat et le Tableau des Flux de Trésorerie.")
        else:
            etats = construire_etats_financiers_syscohada(jc_etats)
            ecart_bilan = etats["tot_actif"] - etats["tot_passif"]

            if abs(ecart_bilan) < 1 and not etats["diagnostics_ia"]:
                st.success(f"✅ **ÉQUILIBRE BILANTIEL PARFAIT & CONFORMITÉ CERTIFIÉE (Actif Net = Passif Net = {fmt_fcfa(etats['tot_actif'])})** — États conformes pour présentation au Commissaire aux Comptes, aux banques et à l'administration fiscale.")
            else:
                st.error(f"⚠️ **ALERTE CONTRÔLE BILAN & AUDIT CAC/DGID (Écart de présentation : {fmt_fcfa(ecart_bilan)})** — L'application refuse de masquer ou compenser les soldes anormaux. Traitez les anomalies identifiées ci-dessous sur la base de vos pièces justificatives :")

            if etats["diagnostics_ia"]:
                with st.expander(f"🤖 Copilote IA de Révision Comptable : {len(etats['diagnostics_ia'])} anomalie(s) à régulariser sur pièces justificatives", expanded=True):
                    dt_reg_ia = datetime.today().strftime("%d/%m/%Y")
                    for idx_d, diag in enumerate(etats["diagnostics_ia"]):
                        with st.container(border=True):
                            st.markdown(f"**{diag['severite']} — {diag['titre']}**")
                            st.write(diag["explication"])

                            r_c1, r_c2, r_c3 = st.columns([2, 2, 2])
                            with r_c1:
                                choix_cpt_reg = st.selectbox(
                                    "1. Imputation SYSCOHADA conforme :",
                                    diag["options_legales"],
                                    key=f"sel_opt_ia_{idx_d}_{diag['compte']}"
                                )
                            with r_c2:
                                pj_files = st.file_uploader(
                                    "2. Joindre pièce(s) justificative(s) :",
                                    type=["pdf", "jpg", "jpeg", "png", "xlsx", "csv"],
                                    accept_multiple_files=True,
                                    key=f"up_pj_ia_{idx_d}_{diag['compte']}"
                                )
                            with r_c3:
                                ref_auto = ", ".join([f.name for f in pj_files]) if pj_files else ""
                                ref_piece_justif = st.text_input(
                                    "3. Réf. Pièce Justificative :",
                                    value=ref_auto,
                                    placeholder="Ex: Facture N°..., Reçu..., PV...",
                                    key=f"ref_pj_ia_{idx_d}_{diag['compte']}"
                                )

                            if st.button(f"✅ Valider l'OD de Régularisation ({fmt_fcfa(diag['montant'])})", key=f"btn_fix_ia_{idx_d}_{diag['compte']}", type="primary"):
                                if not ref_piece_justif.strip() and not pj_files:
                                    st.warning("⛔ Exigence Commissaire aux Comptes / DGID : Veuillez joindre le document justificatif ou saisir sa référence exacte avant de passer l'écriture.")
                                else:
                                    mnt_fix = diag["montant"]
                                    cpt_fix = diag["compte"]
                                    cpt_cible = choix_cpt_reg.split(" - ")[0].strip()
                                    lib_cible = choix_cpt_reg.split(" - ")[1].split("(")[0].strip()
                                    ref_finale = ref_piece_justif.strip() or ref_auto
                                    piece_od = f"OD-REG-{ref_finale[:15]}"

                                    if diag["type"] in ["CAISSE_CREDITRICE", "CLIENT_CREDITEUR"]:
                                        chrono_reg = enregistrer_operation_comptable([
                                            {"Date": dt_reg_ia, "Journal": "OD", "Piece": piece_od, "Compte": cpt_fix, "Libelle": f"Régul. {cpt_fix} -> {lib_cible} (PJ: {ref_finale})", "Debit": mnt_fix, "Credit": 0.0},
                                            {"Date": dt_reg_ia, "Journal": "OD", "Piece": piece_od, "Compte": cpt_cible, "Libelle": f"{lib_cible} (PJ: {ref_finale})", "Debit": 0.0, "Credit": mnt_fix},
                                        ], f"OD Révision ({ref_finale})")
                                    elif diag["type"] in ["COMPTE_ATTENTE", "FOURNISSEUR_DEBITEUR"]:
                                        chrono_reg = enregistrer_operation_comptable([
                                            {"Date": dt_reg_ia, "Journal": "OD", "Piece": piece_od, "Compte": cpt_cible, "Libelle": f"{lib_cible} (PJ: {ref_finale})", "Debit": mnt_fix, "Credit": 0.0},
                                            {"Date": dt_reg_ia, "Journal": "OD", "Piece": piece_od, "Compte": cpt_fix, "Libelle": f"Apurement {cpt_fix} (PJ: {ref_finale})", "Debit": 0.0, "Credit": mnt_fix},
                                        ], f"OD Révision ({ref_finale})")
                                    elif diag["type"] == "DESEQUILIBRE_JOURNAL":
                                        if etats["tot_d_brut"] > etats["tot_c_brut"]:
                                            chrono_reg = enregistrer_operation_comptable([{"Date": dt_reg_ia, "Journal": "OD", "Piece": piece_od, "Compte": cpt_cible, "Libelle": f"Équilibrage sur PJ: {ref_finale}", "Debit": 0.0, "Credit": mnt_fix}], "OD Révision")
                                        else:
                                            chrono_reg = enregistrer_operation_comptable([{"Date": dt_reg_ia, "Journal": "OD", "Piece": piece_od, "Compte": cpt_cible, "Libelle": f"Équilibrage sur PJ: {ref_finale}", "Debit": mnt_fix, "Credit": 0.0}], "OD Révision")
                                    st.success(f"✅ Écriture d'OD enregistrée sous Chrono `{chrono_reg}` avec pièce justificative `{ref_finale}` !")
                                    st.rerun()

            ek1, ek2, ek3, ek4 = st.columns(4)
            ek1.metric("Total Bilan Actif Net", fmt_m_fcfa(etats["tot_actif"]), fmt_fcfa(etats["tot_actif"]))
            ek2.metric("Chiffre d'Affaires", fmt_m_fcfa(etats["chiffre_affaires"]), fmt_fcfa(etats["chiffre_affaires"]))
            ek3.metric("Résultat Net (Compte 13)", fmt_m_fcfa(etats["resultat_net"]), fmt_fcfa(etats["resultat_net"]))
            ek4.metric("Capacité Autofin. (CAFG)", fmt_m_fcfa(etats["cafg"]), fmt_fcfa(etats["cafg"]))

            tab_act, tab_pas, tab_res, tab_tft = st.tabs([
                "🏛️ Bilan Actif",
                "🏦 Bilan Passif",
                "📊 Compte de Résultat",
                "💧 Tableau Flux Trésorerie (TFT)"
            ])

            with tab_act:
                df_a_show = pd.DataFrame(etats["bilan_actif"], columns=["Rubriques de l'Actif", "Brut", "Amort. / Dépréc.", "Net"])
                st.dataframe(df_a_show, use_container_width=True)
            with tab_pas:
                df_p_show = pd.DataFrame(etats["bilan_passif"], columns=["Rubriques du Passif", "Net"])
                st.dataframe(df_p_show, use_container_width=True)
            with tab_res:
                df_r_show = pd.DataFrame(etats["compte_resultat"], columns=["Soldes Intermédiaires & Postes", "Montant (FCFA)"])
                st.dataframe(df_r_show, use_container_width=True)
            with tab_tft:
                df_t_show = pd.DataFrame(etats["tft"], columns=["Flux de Trésorerie SYSCOHADA", "Montant (FCFA)"])
                st.dataframe(df_t_show, use_container_width=True)

            ex_b1, ex_b2 = st.columns(2)
            with ex_b1:
                xl_etats_bytes = exporter_etats_syscohada_excel(dos, etats)
                st.download_button(
                    label="📥 Télécharger la Liasse Complète SYSCOHADA (.xlsx)",
                    data=xl_etats_bytes,
                    file_name=f"Etats_Financiers_SYSCOHADA_{dos['raison_sociale'].replace(' ', '_')}_{dos['exercice']}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="primary",
                    key="dl_xl_etats_syscohada"
                )
            with ex_b2:
                pdf_etats_bytes = exporter_etats_syscohada_pdf(dos, etats, nettoyer_texte_pdf)
                st.download_button(
                    label="📄 Télécharger les États Financiers Officiels (PDF)",
                    data=pdf_etats_bytes,
                    file_name=f"Etats_Financiers_SYSCOHADA_{dos['raison_sociale'].replace(' ', '_')}_{dos['exercice']}.pdf",
                    mime="application/pdf",
                    type="primary",
                    key="dl_pdf_etats_syscohada"
                )
