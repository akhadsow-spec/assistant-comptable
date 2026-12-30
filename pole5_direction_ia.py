import streamlit as st
import pandas as pd
from fpdf import FPDF
from datetime import datetime
import re

def fmt_fcfa(val):
    return f"{val:,.0f} FCFA".replace(",", " ")

def fmt_m_fcfa(val):
    if abs(val) >= 1_000_000:
        return f"{val / 1_000_000:,.2f} M FCFA".replace(",", " ").replace(".", ",")
    return fmt_fcfa(val)

def analyser_balance_importee(df, col_cpt, col_deb, col_cred, nettoyer_montant):
    masses = {
        "capitaux": 0.0, "dettes_fin": 0.0, "immo_brut": 0.0, "amort": 0.0,
        "stocks": 0.0, "clients": 0.0, "clients_cred": 0.0,
        "fournisseurs": 0.0, "fournisseurs_deb": 0.0, "etat_social": 0.0,
        "treso_actif": 0.0, "treso_passif": 0.0, "banque_solde": 0.0, "caisse": 0.0,
        "attente_47": 0.0, "virements_58": 0.0,
        "achats_60_61": 0.0, "services_62_65": 0.0, "achats_ext": 0.0,
        "charges_pers": 0.0, "dotations": 0.0, "frais_fin": 0.0,
        "impots_res": 0.0, "ca_ventes": 0.0, "autres_prod": 0.0,
        "tot_d": 0.0, "tot_c": 0.0
    }
    anomalies_tenue = []
    risques_fraude_bal = []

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

        if cpt.startswith(("10", "11", "12", "13", "14")):
            masses["capitaux"] += solde_c
        elif cpt.startswith(("16", "17", "18")):
            masses["dettes_fin"] += solde_c
        elif cpt.startswith("28"):
            masses["amort"] += solde_c
            if solde_d > 1:
                anomalies_tenue.append(
                    f"🔴 **Amortissement anormal (`{cpt}`)** : Solde débiteur de {fmt_fcfa(solde_d)} (sens inversé)."
                )
        elif cpt.startswith("2"):
            masses["immo_brut"] += solde_d
        elif cpt.startswith("3"):
            masses["stocks"] += solde_d
        elif cpt.startswith("41"):
            if solde_d >= 0:
                masses["clients"] += solde_d
            if solde_c > 1000:
                masses["clients_cred"] += solde_c
                anomalies_tenue.append(
                    f"🟠 **Client créditeur / Acompte non lettré (`{cpt}`)** : {fmt_fcfa(solde_c)} — Risque de TVA exigible non déclarée et de facture non émise."
                )
                risques_fraude_bal.append(
                    f"Compte client créditeur `{cpt}` ({fmt_fcfa(solde_c)}) : vérifier s'il s'agit d'un encaissement client non facturé ou d'une facture annulée après paiement."
                )
        elif cpt.startswith("40"):
            if solde_c >= 0:
                masses["fournisseurs"] += solde_c
            if solde_d > 1000:
                masses["fournisseurs_deb"] += solde_d
                anomalies_tenue.append(
                    f"🟠 **Fournisseur débiteur (`{cpt}`)** : {fmt_fcfa(solde_d)} — Risque de double règlement ou d'avoir non comptabilisé."
                )
                risques_fraude_bal.append(
                    f"Compte fournisseur débiteur `{cpt}` ({fmt_fcfa(solde_d)}) : contrôler l'existence d'un double paiement ou d'un fournisseur fictif."
                )
        elif cpt.startswith(("42", "43", "44")):
            masses["etat_social"] += solde_c
        elif cpt.startswith("47"):
            masses["attente_47"] += abs(solde_d)
        elif cpt.startswith("58"):
            masses["virements_58"] += abs(solde_d)
        elif cpt.startswith("57"):
            masses["caisse"] += solde_d
            if solde_d >= 0:
                masses["treso_actif"] += solde_d
            else:
                masses["treso_passif"] += abs(solde_d)
                anomalies_tenue.append(
                    f"🔴 **ANOMALIE FISCALE MAJEURE — Caisse créditrice (`{cpt}`)** : Solde créditeur de {fmt_fcfa(abs(solde_d))}. Une caisse ne peut jamais être négative en droit OHADA ; risque de rejet de comptabilité et taxation d'office par l'administration fiscale."
                )
                risques_fraude_bal.append(
                    f"Caisse créditrice sur `{cpt}` ({fmt_fcfa(abs(solde_d))}) : indice fort de recettes espèces non enregistrées (dissimulation de CA) ou de sorties fictives."
                )
        elif cpt.startswith(("52", "53", "54")):
            masses["banque_solde"] += solde_d
            if solde_d >= 0:
                masses["treso_actif"] += solde_d
            else:
                masses["treso_passif"] += abs(solde_d)
        elif cpt.startswith(("60", "61")):
            masses["achats_60_61"] += solde_d
            masses["achats_ext"] += solde_d
        elif cpt.startswith(("62", "63", "64", "65")):
            masses["services_62_65"] += solde_d
            masses["achats_ext"] += solde_d
        elif cpt.startswith("66"):
            masses["charges_pers"] += solde_d
        elif cpt.startswith("67"):
            masses["frais_fin"] += solde_d
        elif cpt.startswith("68"):
            masses["dotations"] += solde_d
        elif cpt.startswith("89"):
            masses["impots_res"] += solde_d
        elif cpt.startswith("70"):
            masses["ca_ventes"] += solde_c
        elif cpt.startswith(("71", "72", "73", "75", "77", "78")):
            masses["autres_prod"] += solde_c

    if abs(masses["tot_d"] - masses["tot_c"]) >= 1:
        anomalies_tenue.insert(
            0,
            f"🔴 **DÉSÉQUILIBRE CRITIQUE DE BALANCE** : Total Débit ({fmt_fcfa(masses['tot_d'])}) ≠ Total Crédit ({fmt_fcfa(masses['tot_c'])})."
        )
    if masses["attente_47"] > 0:
        anomalies_tenue.append(
            f"🟠 **Compte d'attente non soldé (`47`)** : {fmt_fcfa(masses['attente_47'])} en suspens — Doit obligatoirement être apuré avant clôture (risque de réintégration fiscale)."
        )
        risques_fraude_bal.append(
            f"Compte d'attente `47` non soldé ({fmt_fcfa(masses['attente_47'])}) : technique fréquente pour masquer temporairement un trou de trésorerie ou une dépense sans pièce."
        )
    if masses["virements_58"] > 1000:
        anomalies_tenue.append(
            f"🟠 **Virements internes non soldés (`58`)** : {fmt_fcfa(masses['virements_58'])} — Risque de cavalerie (kiting) entre comptes."
        )
        risques_fraude_bal.append(
            f"Virements internes `58` non apurés ({fmt_fcfa(masses['virements_58'])}) : vérifier que les fonds sortis d'un compte sont bien arrivés sur l'autre."
        )

    return masses, anomalies_tenue, risques_fraude_bal

def analyser_releves_forensique(df_rel, col_date, col_lib, col_deb, col_cred, nettoyer_montant):
    encaissements = 0.0
    decaissements = 0.0
    frais_bancaires = 0.0
    agios_decouvert = 0.0
    retraits_especes = 0.0
    prelevements_perso = 0.0
    cheques_divers_sans_nom = 0.0
    solde_final_detecte = None
    lignes_suspectes = []
    paiements_par_date = {}

    for _, r in df_rel.iterrows():
        dt = str(r[col_date]).strip() if col_date else ""
        lib = str(r[col_lib]).strip()
        lib_low = lib.lower()
        sortie = nettoyer_montant(r[col_deb])
        entree = nettoyer_montant(r[col_cred])

        if any(m in lib_low for m in ["solde final", "solde clôture", "solde cloture", "ending balance", "solde au"]):
            solde_final_detecte = entree - sortie if entree > 0 else -sortie
            continue
        if any(m in lib_low for m in ["solde initial", "solde ouverture", "report", "total mouvements"]):
            continue

        encaissements += entree
        decaissements += sortie

        if sortie > 0:
            if dt:
                paiements_par_date.setdefault(dt, []).append((lib, sortie))

            if any(m in lib_low for m in ["agio", "interet", "intérêt", "decouvert", "découvert"]):
                agios_decouvert += sortie
                frais_bancaires += sortie
                lignes_suspectes.append({
                    "Date": dt, "Type Risque": "Agios / Découvert",
                    "Libellé": lib, "Montant": sortie,
                    "Analyse": "Coût financier évitable lié à un défaut de pilotage de trésorerie."
                })
            elif any(m in lib_low for m in ["frais", "commission", "cion", "tob", "tenue", "cotisation", "carte"]):
                frais_bancaires += sortie
                lignes_suspectes.append({
                    "Date": dt, "Type Risque": "Frais & Taxes Bancaires",
                    "Libellé": lib, "Montant": sortie,
                    "Analyse": "Ponction bancaire directe réduisant la marge nette."
                })

            if any(m in lib_low for m in ["gerant", "gérant", "personnel", "perso", "famille", "avance", "salaire dirigeant"]):
                prelevements_perso += sortie
                lignes_suspectes.append({
                    "Date": dt, "Type Risque": "Prélèvement Personnel / Mélange Patrimonial",
                    "Libellé": lib, "Montant": sortie,
                    "Analyse": "Confusion entre la caisse de l'entreprise et le patrimoine personnel."
                })
            elif any(m in lib_low for m in ["espece", "espèces", "retrait", "sans justificatif", "mise a disposition", "gab", "dab"]):
                retraits_especes += sortie
                lignes_suspectes.append({
                    "Date": dt, "Type Risque": "Sortie Espèces / Sans Justificatif",
                    "Libellé": lib, "Montant": sortie,
                    "Analyse": "Risque élevé de coulage / détournement : aucune traçabilité du bénéficiaire final."
                })
            elif any(m in lib_low for m in ["divers", "sans lib", "au porteur", "cheque n", "chèque n"]) and not any(
                m in lib_low for m in ["frais", "agio", "commission"]
            ):
                cheques_divers_sans_nom += sortie
                lignes_suspectes.append({
                    "Date": dt, "Type Risque": "Chèque / Paiement Sans Bénéficiaire Nommé",
                    "Libellé": lib, "Montant": sortie,
                    "Analyse": "Opacité comptable et fiscale (rejet de déductibilité possible)."
                })

    fractionnements = []
    for dt_k, ops in paiements_par_date.items():
        if len(ops) >= 2:
            tot_j = sum(x[1] for x in ops)
            if tot_j >= 1_000_000:
                fractionnements.append(f"Date {dt_k} : {len(ops)} sorties cumulées pour {fmt_fcfa(tot_j)}")

    flux_net = encaissements - decaissements
    if solde_final_detecte is None:
        solde_final_detecte = flux_net

    total_fuites_opacite = frais_bancaires + retraits_especes + prelevements_perso + cheques_divers_sans_nom
    taux_opacite = (total_fuites_opacite / encaissements * 100.0) if encaissements > 0 else 0.0

    return {
        "encaissements": encaissements,
        "decaissements": decaissements,
        "flux_net": flux_net,
        "solde_final_detecte": solde_final_detecte,
        "frais_bancaires": frais_bancaires,
        "agios_decouvert": agios_decouvert,
        "retraits_especes": retraits_especes,
        "prelevements_perso": prelevements_perso,
        "cheques_divers_sans_nom": cheques_divers_sans_nom,
        "total_fuites_opacite": total_fuites_opacite,
        "taux_opacite": taux_opacite,
        "lignes_suspectes": lignes_suspectes,
        "fractionnements": fractionnements
    }

def executer_audit_croise_fraude(masses, res_rel):
    alertes_fraude = []
    montant_a_risque = 0.0

    treso_compta = masses["treso_actif"] - masses["treso_passif"]
    treso_reelle = res_rel["solde_final_detecte"]
    ecart_treso = treso_compta - treso_reelle

    if abs(ecart_treso) > 5000:
        montant_a_risque += abs(ecart_treso)
        sens = (
            "la comptabilité affiche PLUS d'argent que ce qui existe réellement en banque/caisse (indice critique de détournement, d'encaissements fictifs ou de sorties dissimulées)"
            if ecart_treso > 0
            else "les relevés affichent PLUS d'argent que la comptabilité (indice de recettes non déclarées ou d'écritures non passées)"
        )
        alertes_fraude.append({
            "Gravité": "🔴 CRITIQUE",
            "Catégorie": "Écart Trésorerie Comptable vs Réelle",
            "Montant à Risque": abs(ecart_treso),
            "Constat": f"Balance = {fmt_fcfa(treso_compta)} vs Relevés = {fmt_fcfa(treso_reelle)} (Écart de {fmt_fcfa(abs(ecart_treso))}). {sens.capitalize()}."
        })

    if masses["caisse"] < 0 or res_rel["retraits_especes"] > 0:
        m_esp = abs(min(0.0, masses["caisse"])) + res_rel["retraits_especes"]
        montant_a_risque += m_esp
        alertes_fraude.append({
            "Gravité": "🔴 CRITIQUE",
            "Catégorie": "Détournement / Coulage sur Espèces",
            "Montant à Risque": m_esp,
            "Constat": f"Caisse comptable à {fmt_fcfa(masses['caisse'])} cumulée à {fmt_fcfa(res_rel['retraits_especes'])} de retraits espèces sans justificatif sur relevés."
        })

    m_opac = res_rel["prelevements_perso"] + res_rel["cheques_divers_sans_nom"]
    if m_opac > 0:
        montant_a_risque += m_opac
        alertes_fraude.append({
            "Gravité": "🟠 ÉLEVÉE",
            "Catégorie": "Sorties Opaques & Abus de Biens Sociaux",
            "Montant à Risque": m_opac,
            "Constat": f"{fmt_fcfa(res_rel['prelevements_perso'])} de prélèvements personnels + {fmt_fcfa(res_rel['cheques_divers_sans_nom'])} de chèques 'Divers' sans fournisseur nommé."
        })

    m_suspens = masses["attente_47"] + masses["clients_cred"] + masses["fournisseurs_deb"]
    if m_suspens > 0:
        montant_a_risque += m_suspens
        alertes_fraude.append({
            "Gravité": "🟠 ÉLEVÉE",
            "Catégorie": "Masquage Comptable (471 / Tiers Anormaux)",
            "Montant à Risque": m_suspens,
            "Constat": f"Compte d'attente 471 ({fmt_fcfa(masses['attente_47'])}), clients créditeurs ({fmt_fcfa(masses['clients_cred'])}) et fournisseurs débiteurs ({fmt_fcfa(masses['fournisseurs_deb'])}) non justifiés."
        })

    ca_tot = masses["ca_ventes"] + masses["autres_prod"]
    if ca_tot > 0 and res_rel["encaissements"] > 0:
        ratio_enc = (res_rel["encaissements"] / ca_tot) * 100.0
        if ratio_enc < 40.0 and masses["clients"] < (ca_tot * 0.4):
            alertes_fraude.append({
                "Gravité": "🟡 VIGILANCE",
                "Catégorie": "Écrémage des Encaissements (Skimming)",
                "Montant à Risque": max(0.0, ca_tot - res_rel["encaissements"] - masses["clients"]),
                "Constat": f"Les encaissements bancaires ({fmt_fcfa(res_rel['encaissements'])}) ne représentent que {ratio_enc:.1f}% du CA alors que les créances clients ne suffisent pas à expliquer l'écart (risque d'encaissement sur compte parallèle)."
            })

    return alertes_fraude, montant_a_risque
def generer_pdf_comite(
    nom_cabinet, beneficiaire, objet_mission, ninea_benef, rccm_benef, adresse_benef,
    mode_libelle, score_audit, kpis_dict, tableau_sig, anomalies_liste, alertes_fraude_liste,
    discours_sections, tableau_prev, nettoyer_texte_pdf
):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_fill_color(15, 37, 55)
    pdf.rect(10, 10, 190, 24, "F")
    try:
        pdf.image("logo_aksion_bleu.jpg", x=174, y=11.5, w=21)
    except Exception:
        pass
    pdf.set_xy(14, 13)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 7, nettoyer_texte_pdf(nom_cabinet.upper()), ln=True)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(212, 172, 13)
    pdf.cell(0, 5, nettoyer_texte_pdf("AUDIT FINANCIER & COMPTABLE SYSCOHADA • DIAGNOSTIC EXÉCUTIF • AUDIT ANTI-FRAUDE"), ln=True)

    pdf.ln(8)
    pdf.set_fill_color(244, 247, 251)
    pdf.set_draw_color(27, 79, 114)
    pdf.rect(10, 38, 190, 28, "DF")
    pdf.set_xy(14, 40)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 6, nettoyer_texte_pdf(f"ENTITÉ ANALYSÉE : {beneficiaire}"), ln=True)
    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(40, 40, 40)
    pdf.cell(0, 5, nettoyer_texte_pdf(f"Objet : {objet_mission} | Date : {datetime.now().strftime('%d/%m/%Y')}"), ln=True)
    pdf.set_x(14)
    pdf.cell(0, 5, nettoyer_texte_pdf(f"Identifiants : NINEA/NCC {ninea_benef or 'Non renseigné'} | RCCM {rccm_benef or 'Non renseigné'}"), ln=True)
    pdf.set_x(14)
    pdf.cell(0, 5, nettoyer_texte_pdf(f"Adresse : {adresse_benef or 'Non renseignée'} | Périmètre : {mode_libelle}"), ln=True)

    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 7, nettoyer_texte_pdf(f"1. SYNTHÈSE EXÉCUTIVE & INDICE DE FIABILITÉ ({score_audit}/100)"), ln=True)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(20, 20, 20)
    for idx_k, (k_nom, k_val) in enumerate(kpis_dict.items()):
        pdf.cell(95, 6, nettoyer_texte_pdf(f"- {k_nom} : {k_val}"), border=1)
        if idx_k % 2 == 1:
            pdf.ln()
    if len(kpis_dict) % 2 == 1:
        pdf.ln()

    if tableau_sig:
        pdf.ln(5)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 37, 55)
        pdf.cell(0, 7, nettoyer_texte_pdf("2. SOLDES INTERMÉDIAIRES DE GESTION (SIG) & RATIOS CLÉS"), ln=True)
        pdf.set_fill_color(27, 79, 114)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(95, 6, nettoyer_texte_pdf("Agrégat / Indicateur"), border=1, fill=True)
        pdf.cell(50, 6, nettoyer_texte_pdf("Montant (FCFA)"), border=1, fill=True, align="R")
        pdf.cell(45, 6, nettoyer_texte_pdf("Ratio / Norme"), border=1, fill=True, align="R")
        pdf.ln()
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(20, 20, 20)
        for row_s in tableau_sig:
            pdf.cell(95, 6, nettoyer_texte_pdf(str(row_s[0])), border=1)
            pdf.cell(50, 6, nettoyer_texte_pdf(str(row_s[1])), border=1, align="R")
            pdf.cell(45, 6, nettoyer_texte_pdf(str(row_s[2])), border=1, align="R")
            pdf.ln()

    if alertes_fraude_liste or anomalies_liste:
        pdf.ln(5)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(153, 27, 27)
        pdf.cell(0, 7, nettoyer_texte_pdf("3. ALERTES AUDIT, RISQUES FISCAUX OHADA & DÉTECTION DE FRAUDE"), ln=True)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(30, 30, 30)
        for af in alertes_fraude_liste:
            txt_af = f"[{af['Gravité']} - {af['Catégorie']}] ({fmt_fcfa(af['Montant à Risque'])}) : {af['Constat']}"
            pdf.multi_cell(0, 5.5, nettoyer_texte_pdf(txt_af))
            pdf.ln(1)
        for an in anomalies_liste:
            clean_an = re.sub(r'\*\*|`', '', an)
            pdf.multi_cell(0, 5.5, nettoyer_texte_pdf(clean_an))
            pdf.ln(1)

    pdf.add_page()
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(15, 37, 55)
    pdf.cell(0, 8, nettoyer_texte_pdf("4. NOTE D'ANALYSE EXÉCUTIVE & RECOMMANDATIONS (COMITÉ DE DIRECTION)"), ln=True)
    pdf.ln(2)
    for titre_sec, corps_sec in discours_sections:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(27, 79, 114)
        pdf.cell(0, 6, nettoyer_texte_pdf(titre_sec), ln=True)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(25, 25, 25)
        pdf.multi_cell(0, 5.5, nettoyer_texte_pdf(corps_sec))
        pdf.ln(3)

    if tableau_prev:
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 37, 55)
        pdf.cell(0, 7, nettoyer_texte_pdf("5. TRAJECTOIRE PRÉVISIONNELLE SUR 3 ANS"), ln=True)
        pdf.set_fill_color(27, 79, 114)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 9)
        for h_col in ["Période", "Chiffre d'Affaires", "EBE Estimé", "Résultat Net / Impact"]:
            pdf.cell(47.5, 6, nettoyer_texte_pdf(h_col), border=1, fill=True, align="C")
        pdf.ln()
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(20, 20, 20)
        for r_p in tableau_prev:
            for val_p in r_p:
                pdf.cell(47.5, 6, nettoyer_texte_pdf(str(val_p)), border=1, align="R")
            pdf.ln()

    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 5, nettoyer_texte_pdf(f"Document émis par {nom_cabinet} — Confidentiel Comité de Direction."), align="R")

    return bytes(pdf.output())
def afficher(ctx):
    dos = ctx["dos"]
    lire_un_fichier = ctx["lire_un_fichier"]
    lire_plusieurs_fichiers = ctx["lire_plusieurs_fichiers"]
    trouver_index_colonne = ctx["trouver_index_colonne"]
    nettoyer_montant = ctx["nettoyer_montant"]
    nettoyer_texte_pdf = ctx["nettoyer_texte_pdf"]

    sp5_1, sp5_2, sp5_3, sp5_4 = st.tabs([
        "📊 5.1 Audit Financier, Détection Fraude & Note Comité",
        "📞 5.2 Recouvrement Universel (OHADA / CIMA)",
        "📚 5.3 Encyclopédie 30 Opérations SYSCOHADA / Sénégal",
        "🔔 5.4 Veille & Mises à Jour (Validation)"
    ])

    with sp5_1:
        st.subheader("📊 Audit Financier SYSCOHADA, Audit Anti-Fraude & Note Exécutive Comité")

        prop_act = st.session_state.get("proposition_nouveau_dossier")
        nom_defaut = prop_act["nom"] if prop_act else dos.get("raison_sociale", "Entreprise Analysée")
        ninea_defaut = prop_act["ninea"] if prop_act else dos.get("identifiant_fiscal", "")
        rccm_defaut = prop_act["rccm"] if prop_act else dos.get("rccm", "")
        adr_defaut = prop_act["adresse"] if prop_act else dos.get("adresse", "")

        with st.expander("🪪 Identification du Bénéficiaire de l'Analyse & Signataire du Rapport (Modifiable en direct)", expanded=True):
            id1, id2, id3 = st.columns(3)
            with id1:
                beneficiaire_nom = st.text_input("Entité / Client bénéficiaire de l'analyse :", value=nom_defaut, key="ana_benef_nom")
                objet_mission = st.text_input("Objet de la mission / Document analysé :", value="Diagnostic Financier, Audit SYSCOHADA & Contrôle de Trésorerie", key="ana_objet_miss")
            with id2:
                ninea_benef = st.text_input("NINEA / NCC :", value=ninea_defaut, key="ana_ninea")
                rccm_benef = st.text_input("RCCM / RC :", value=rccm_defaut, key="ana_rccm")
            with id3:
                adresse_benef = st.text_input("Adresse / Ville :", value=adr_defaut, key="ana_adr")
                nom_cabinet = st.text_input("Cabinet / Analyste signataire (PDF) :", value="AKSION FINEX — Audit • Finance • Conseil", key="ana_cabinet")

        st.divider()

        mode_src_ana = st.radio("Choisissez le périmètre d'audit :", [
            "🕵️ Mode 1 : Audit Complet Croisé (Balance + Relevés Bancaires / Mobile Money — Détection Détournement)",
            "📂 Mode 2 : Audit Comptable SYSCOHADA Seul (Balance Générale / Bilan / Résultat)",
            "🚨 Mode 3 : Audit Trésorerie Seule — Spécial Informel (Relevés Bancaires / Wave / OM — Argumentaire Électrochoc)"
        ])

        masses = None
        anomalies_tenue = []
        risques_fraude_bal = []
        res_rel = None
        df_et = pd.DataFrame()
        c_cpt_e, c_deb_e, c_cred_e = None, None, None
        f_etats = None

        if "Mode 1" in mode_src_ana:
            st.info("🛡️ **Audit Forensique & Financier Croisé :** Chargez simultanément la **Balance Générale** et les **Relevés Bancaires / Wave / Orange Money** pour croiser les soldes, contrôler les encaissements et détecter tout détournement de fonds.")
            m1_c1, m1_c2 = st.columns(2)
            with m1_c1:
                f_etats = st.file_uploader("1️⃣ Balance Générale / Bilan (Excel, CSV, PDF) :", type=["xlsx", "xls", "csv", "pdf"], key="up_bal_m1")
            with m1_c2:
                f_rels = st.file_uploader("2️⃣ Relevé(s) Bancaire(s) / Wave / OM (PDF, Excel, CSV) :", type=["pdf", "xlsx", "xls", "csv", "txt"], accept_multiple_files=True, key="up_rel_m1")

            if f_etats is not None:
                df_et = lire_un_fichier(f_etats)
                if not df_et.empty:
                    cols_e = list(df_et.columns)
                    ec1, ec2, ec3 = st.columns(3)
                    with ec1:
                        c_cpt_e = st.selectbox("Balance — Colonne Compte :", cols_e, index=trouver_index_colonne(cols_e, ["compte", "account", "num"], 0), key="m1_cpt")
                    with ec2:
                        c_deb_e = st.selectbox("Balance — Colonne Débit :", cols_e, index=trouver_index_colonne(cols_e, ["debit", "débit", "actif"], 2), key="m1_deb")
                    with ec3:
                        c_cred_e = st.selectbox("Balance — Colonne Crédit :", cols_e, index=trouver_index_colonne(cols_e, ["credit", "crédit", "passif"], 3), key="m1_cred")
                    masses, anomalies_tenue, risques_fraude_bal = analyser_balance_importee(df_et, c_cpt_e, c_deb_e, c_cred_e, nettoyer_montant)

            if f_rels:
                df_rels = lire_plusieurs_fichiers(f_rels)
                if not df_rels.empty:
                    cr_i = list(df_rels.columns)
                    rc1, rc2, rc3, rc4 = st.columns(4)
                    with rc1:
                        c_dt_r = st.selectbox("Relevé — Date :", cr_i, index=trouver_index_colonne(cr_i, ["date"], 0), key="m1_rdt")
                    with rc2:
                        c_lib_r = st.selectbox("Relevé — Libellé :", cr_i, index=trouver_index_colonne(cr_i, ["libelle", "libellé", "description"], 1), key="m1_rlib")
                    with rc3:
                        c_deb_r = st.selectbox("Relevé — Sortie / Débit :", cr_i, index=trouver_index_colonne(cr_i, ["debit", "débit", "sortie"], 2), key="m1_rdeb")
                    with rc4:
                        c_cred_r = st.selectbox("Relevé — Entrée / Crédit :", cr_i, index=trouver_index_colonne(cr_i, ["credit", "crédit", "entree"], 3), key="m1_rcrd")
                    res_rel = analyser_releves_forensique(df_rels, c_dt_r, c_lib_r, c_deb_r, c_cred_r, nettoyer_montant)

        elif "Mode 2" in mode_src_ana:
            src_m2 = st.radio("Source comptable :", ["Importer un fichier Balance Générale (Excel, CSV, PDF)", "Utiliser le Journal Central en cours dans l'application"], horizontal=True)
            if "Importer" in src_m2:
                f_etats = st.file_uploader("Charger la Balance Générale / Bilan (Excel, CSV, PDF) :", type=["xlsx", "xls", "csv", "pdf"], key="up_etats_m2")
                if f_etats is not None:
                    df_et = lire_un_fichier(f_etats)
                    if not df_et.empty:
                        cols_e = list(df_et.columns)
                        ec1, ec2, ec3 = st.columns(3)
                        with ec1:
                            c_cpt_e = st.selectbox("Colonne Compte SYSCOHADA :", cols_e, index=trouver_index_colonne(cols_e, ["compte", "account", "num"], 0), key="m2_cpt")
                        with ec2:
                            c_deb_e = st.selectbox("Colonne Débit / Actif :", cols_e, index=trouver_index_colonne(cols_e, ["debit", "débit", "actif"], 2), key="m2_deb")
                        with ec3:
                            c_cred_e = st.selectbox("Colonne Crédit / Passif :", cols_e, index=trouver_index_colonne(cols_e, ["credit", "crédit", "passif"], 3), key="m2_cred")
                        masses, anomalies_tenue, risques_fraude_bal = analyser_balance_importee(df_et, c_cpt_e, c_deb_e, c_cred_e, nettoyer_montant)
            else:
                jc_cur = st.session_state["journal_central"]
                if not jc_cur.empty:
                    masses, anomalies_tenue, risques_fraude_bal = analyser_balance_importee(jc_cur, "Compte", "Debit", "Credit", nettoyer_montant)
                else:
                    st.info("Le Journal Central est vide.")

        elif "Mode 3" in mode_src_ana:
            st.warning("💡 **Mode Électrochoc Commercial (Informel → Formel) :** Importez les relevés bancaires, Wave ou Orange Money du dirigeant. L'outil chiffre immédiatement **l'hémorragie financière (frais cachés, retraits sans pièce, prélèvements perso, risque fiscal)** pour le convaincre de structurer son entreprise avec vous.")
            sc1, sc2 = st.columns(2)
            with sc1:
                f_rels_m3 = st.file_uploader("1. Relevé(s) Bancaire(s) / Wave / Orange Money (PDF, Excel, CSV) :", type=["pdf", "xlsx", "xls", "csv", "txt"], accept_multiple_files=True, key="up_rel_m3")
            with sc2:
                tot_fact_cli_inf = st.number_input("2. Estimation Ventes / Carnets Clients sur la période (FCFA) :", min_value=0.0, value=0.0, step=500000.0, key="fc_m3", help="Laissez à 0 si vous analysez uniquement les flux du relevé.")
                tot_fact_frn_inf = st.number_input("3. Factures Achats Fournisseurs retrouvées (FCFA) :", min_value=0.0, value=0.0, step=500000.0, key="ff_m3")

            if f_rels_m3:
                df_rels_m3 = lire_plusieurs_fichiers(f_rels_m3)
                if not df_rels_m3.empty:
                    cr_i = list(df_rels_m3.columns)
                    ic1, ic2, ic3, ic4 = st.columns(4)
                    with ic1:
                        c_dt_i = st.selectbox("Colonne Date :", cr_i, index=trouver_index_colonne(cr_i, ["date"], 0), key="m3_dt")
                    with ic2:
                        c_lib_i = st.selectbox("Colonne Libellé :", cr_i, index=trouver_index_colonne(cr_i, ["libelle", "libellé", "description"], 1), key="m3_lib")
                    with ic3:
                        c_deb_i = st.selectbox("Colonne Sortie / Débit :", cr_i, index=trouver_index_colonne(cr_i, ["debit", "débit", "sortie"], 2), key="m3_deb")
                    with ic4:
                        c_cred_i = st.selectbox("Colonne Entrée / Crédit :", cr_i, index=trouver_index_colonne(cr_i, ["credit", "crédit", "entree"], 3), key="m3_crd")
                    res_rel = analyser_releves_forensique(df_rels_m3, c_dt_i, c_lib_i, c_deb_i, c_cred_i, nettoyer_montant)

        if masses is not None:
            if f_etats is not None and not df_et.empty:
                if st.button("✅ Le client signe avec nous : Injecter cette Balance dans le Journal Central (AN)", type="primary", key="btn_sign_client"):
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
                        if masses["clients"] > 0:
                            ctx["creer_titre_ouvert"]("Client (411)", "REP-CLI", "Clients Repris", dt_rep, 30, masses["clients"])
                        if masses["fournisseurs"] > 0:
                            ctx["creer_titre_ouvert"]("Fournisseur (401)", "REP-FRN", "Fournisseurs Repris", dt_rep, 30, masses["fournisseurs"])
                        st.success(f"🎉 Dossier activé ! {len(lignes_inj)} comptes injectés dans le Journal Central.")

            ca_tot = masses["ca_ventes"] + masses["autres_prod"]
            marge_brute = ca_tot - masses["achats_60_61"]
            taux_mb = (marge_brute / ca_tot * 100.0) if ca_tot > 0 else 0.0
            valeur_ajoutee = marge_brute - masses["services_62_65"]
            taux_va = (valeur_ajoutee / ca_tot * 100.0) if ca_tot > 0 else 0.0
            poids_sal_va = (masses["charges_pers"] / valeur_ajoutee * 100.0) if valeur_ajoutee > 0 else 0.0
            ebe = valeur_ajoutee - masses["charges_pers"]
            taux_ebe = (ebe / ca_tot * 100.0) if ca_tot > 0 else 0.0
            res_exploit = ebe - masses["dotations"]
            res_net = res_exploit - masses["frais_fin"] - masses["impots_res"]
            taux_rn = (res_net / ca_tot * 100.0) if ca_tot > 0 else 0.0
            cafg = res_net + masses["dotations"]

            immo_nettes = max(0.0, masses["immo_brut"] - masses["amort"])
            ressources_stables = masses["capitaux"] + masses["dettes_fin"] + res_net
            fr = ressources_stables - immo_nettes
            actif_circ = masses["stocks"] + masses["clients"] + masses["attente_47"] + masses["fournisseurs_deb"]
            passif_circ = masses["fournisseurs"] + masses["clients_cred"] + masses["etat_social"]
            bfr = actif_circ - passif_circ
            bfr_jours = (bfr / ca_tot * 360.0) if ca_tot > 0 else 0.0
            tn = fr - bfr
            ratio_endettement = (masses["dettes_fin"] / max(1.0, masses["capitaux"] + res_net) * 100.0)
            liquidite_gen = (actif_circ + masses["treso_actif"]) / max(1.0, passif_circ + masses["treso_passif"])

            alertes_fraude = []
            montant_fraude_risque = 0.0
            if res_rel is not None:
                alertes_fraude, montant_fraude_risque = executer_audit_croise_fraude(masses, res_rel)

            penalite_fraude = len(alertes_fraude) * 15
            score_compta = max(0, 100 - len(anomalies_tenue) * 15 - penalite_fraude)

            st.divider()
            st.markdown(f"### 🩺 Verdict d'Audit & Fiabilité Financière : **{score_compta} / 100**")

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Chiffre d'Affaires", fmt_m_fcfa(ca_tot), fmt_fcfa(ca_tot))
            k2.metric("Excédent Brut (EBE)", fmt_m_fcfa(ebe), f"{taux_ebe:.1f}% du CA ({fmt_fcfa(ebe)})")
            k3.metric("Résultat Net", fmt_m_fcfa(res_net), f"Marge nette : {taux_rn:.1f}% ({fmt_fcfa(res_net)})")
            k4.metric("Trésorerie Nette", fmt_m_fcfa(tn), f"FR {fmt_m_fcfa(fr)} - BFR {fmt_m_fcfa(bfr)}")

            k5, k6, k7, k8 = st.columns(4)
            k5.metric("Valeur Ajoutée (VA)", fmt_m_fcfa(valeur_ajoutee), f"{taux_va:.1f}% du CA")
            k6.metric("Capacité Autofin. (CAFG)", fmt_m_fcfa(cafg), fmt_fcfa(cafg))
            k7.metric("BFR en Jours de CA", f"{bfr_jours:.0f} jours", f"BFR : {fmt_m_fcfa(bfr)}")
            k8.metric("Liquidité Générale", f"{liquidite_gen:.2f} x", f"Endettement : {ratio_endettement:.1f}%")

            if res_rel is not None or alertes_fraude:
                st.divider()
                st.markdown("### 🕵️ Cartographie Audit Forensique & Détection de Détournement de Fonds")
                if alertes_fraude:
                    st.error(f"🚨 **ALERTE AUDIT : {len(alertes_fraude)} zone(s) de risque de détournement ou d'irrégularité détectée(s) pour un montant cumulé exposé de {fmt_fcfa(montant_fraude_risque)} !**")
                    st.dataframe(pd.DataFrame(alertes_fraude), use_container_width=True)
                else:
                    st.success("✅ **Aucun écart majeur de trésorerie détecté entre la Balance et les Relevés Bancaires.**")

                if res_rel is not None and res_rel["lignes_suspectes"]:
                    with st.expander(f"🔍 Détail des {len(res_rel['lignes_suspectes'])} opérations bancaires sensibles / sans justificatif relevées"):
                        st.dataframe(pd.DataFrame(res_rel["lignes_suspectes"]), use_container_width=True)

            st.divider()
            st.markdown("### ⚖️ Contrôle de Régularité Comptable & Risques Fiscaux SYSCOHADA")
            if not anomalies_tenue:
                st.success("✅ **Tenue comptable régulière et équilibrée.**")
            else:
                for an in anomalies_tenue:
                    st.markdown(an)

            st.divider()
            st.markdown("### 📑 Tableau des Soldes Intermédiaires de Gestion (SIG) & Équilibre Bilan")
            sig_rows = [
                ["Chiffre d'Affaires & Produits d'Exploitation", fmt_fcfa(ca_tot), "100,0 %"],
                ["Marge Brute sur Achats & Matières", fmt_fcfa(marge_brute), f"{taux_mb:.1f} % du CA"],
                ["Valeur Ajoutée (VA)", fmt_fcfa(valeur_ajoutee), f"{taux_va:.1f} % du CA"],
                ["Charges de Personnel (Classe 66)", fmt_fcfa(masses["charges_pers"]), f"{poids_sal_va:.1f} % de la VA"],
                ["Excédent Brut d'Exploitation (EBE)", fmt_fcfa(ebe), f"{taux_ebe:.1f} % du CA"],
                ["Résultat d'Exploitation (RE)", fmt_fcfa(res_exploit), f"{(res_exploit / ca_tot * 100 if ca_tot else 0):.1f} % du CA"],
                ["Charges Financières (Classe 67)", fmt_fcfa(masses["frais_fin"]), f"{(masses['frais_fin'] / ca_tot * 100 if ca_tot else 0):.1f} % du CA"],
                ["Résultat Net de l'Exercice", fmt_fcfa(res_net), f"{taux_rn:.1f} % du CA"],
                ["Capacité d'Autofinancement Globale (CAFG)", fmt_fcfa(cafg), "Cash potentiel généré"],
                ["Fonds de Roulement (FR)", fmt_fcfa(fr), "Ressources stables - Immo nettes"],
                ["Besoin en Fonds de Roulement (BFR)", fmt_fcfa(bfr), f"{bfr_jours:.0f} jours de CA"],
                ["Trésorerie Nette (FR - BFR)", fmt_fcfa(tn), f"Liquidité : {liquidite_gen:.2f} x"]
            ]
            st.dataframe(pd.DataFrame(sig_rows, columns=["Indicateur SYSCOHADA", "Montant", "Ratio / Référence"]), use_container_width=True)

            st.divider()
            st.markdown("### 📈 Simulation & Trajectoire Prévisionnelle sur 3 Ans")
            croiss_ca = st.slider("Hypothèse de croissance annuelle du Chiffre d'Affaires (%) :", -10, 40, 15, key="sl_ca5")
            annees = ["Exercice N", "Année N+1", "Année N+2", "Année N+3"]
            prev_ca, prev_ebe, prev_res = [ca_tot], [ebe], [res_net]
            prev_tab = [["Exercice N", fmt_fcfa(ca_tot), fmt_fcfa(ebe), fmt_fcfa(res_net)]]
            ca_c, ach_c, serv_c, pers_c = ca_tot, masses["achats_60_61"], masses["services_62_65"], masses["charges_pers"]
            for idx_y in range(1, 4):
                ca_c *= (1 + croiss_ca / 100.0)
                ach_c *= (1 + (croiss_ca - 2) / 100.0)
                serv_c *= (1 + max(0, croiss_ca - 5) / 100.0)
                pers_c *= 1.04
                ebe_c = ca_c - ach_c - serv_c - pers_c
                rn_c = ebe_c - masses["dotations"] - masses["frais_fin"] - masses["impots_res"]
                prev_ca.append(round(ca_c, 0))
                prev_ebe.append(round(ebe_c, 0))
                prev_res.append(round(rn_c, 0))
                prev_tab.append([f"Année N+{idx_y}", fmt_fcfa(ca_c), fmt_fcfa(ebe_c), fmt_fcfa(rn_c)])

            st.line_chart(pd.DataFrame({"Période": annees, "CA Prévisionnel": prev_ca, "EBE Prévisionnel": prev_ebe, "Résultat Net": prev_res}).set_index("Période"))
            diag_salaires = (
                f"Les charges de personnel ({fmt_fcfa(masses['charges_pers'])}) absorbent {poids_sal_va:.1f}% de la Valeur Ajoutée, ce qui dépasse le seuil prudentiel de 65% et comprime fortement la rentabilité opérationnelle."
                if poids_sal_va > 65
                else f"La masse salariale ({fmt_fcfa(masses['charges_pers'])}) reste maîtrisée à {poids_sal_va:.1f}% de la Valeur Ajoutée."
            )
            diag_bfr = (
                f"Bien que l'entreprise dispose d'un Fonds de Roulement positif de {fmt_fcfa(fr)}, son Besoin en Fonds de Roulement atteint {fmt_fcfa(bfr)}, soit {bfr_jours:.0f} jours de chiffre d'affaires immobilisés dans les stocks ({fmt_fcfa(masses['stocks'])}) et les créances clients ({fmt_fcfa(masses['clients'])}). Un recouvrement accéléré de 30% des créances clients libérerait immédiatement {fmt_fcfa(masses['clients'] * 0.3)} de trésorerie."
                if bfr > 0
                else f"L'entreprise bénéficie d'une ressource en fonds de roulement favorable (BFR négatif de {fmt_fcfa(bfr)}), finançant naturellement son cycle d'exploitation."
            )
            diag_fraude_txt = (
                f"L'audit croisé entre la balance et les relevés révèle {len(alertes_fraude)} alerte(s) majeure(s) représentant un montant exposé de {fmt_fcfa(montant_fraude_risque)}. "
                + " ".join([a["Constat"] for a in alertes_fraude])
                if alertes_fraude
                else "Le rapprochement entre les soldes comptables et les relevés bancaires n'a pas mis en évidence d'écart de trésorerie suspect."
            )
            diag_fiscal_txt = (
                f"Sur le plan de la conformité SYSCOHADA et fiscale, {len(anomalies_tenue)} irrégularité(s) critique(s) doivent être régularisées avant toute présentation aux tiers ou contrôle fiscal : "
                + " ; ".join([re.sub(r'\*\*|`|🔴|🟠', '', x).strip() for x in anomalies_tenue])
                if anomalies_tenue
                else "La balance présentée est équilibrée et ne comporte pas d'anomalie comptable bloquante."
            )

            discours_comite = [
                (
                    "1. Synthèse Générale & Verdict de l'Auditeur",
                    f"Messieurs les membres du Comité, l'audit financier et comptable de {beneficiaire_nom} fait ressortir un Chiffre d'Affaires de {fmt_fcfa(ca_tot)} pour un Résultat Net de {fmt_fcfa(res_net)}, soit une marge nette de {taux_rn:.1f}%. L'indice global de fiabilité comptable et de contrôle interne s'établit à {score_compta}/100. Si l'activité commerciale démontre une réelle capacité de génération de revenus, l'analyse approfondie met en lumière des tensions sur les coûts opérationnels, une immobilisation importante du cash dans le cycle d'exploitation et des irrégularités comptables nécessitant une action immédiate."
                ),
                (
                    "2. Analyse de la Performance & Formation des Marges",
                    f"L'entreprise dégage une Marge Brute de {fmt_fcfa(marge_brute)} ({taux_mb:.1f}% du CA) et une Valeur Ajoutée de {fmt_fcfa(valeur_ajoutee)} ({taux_va:.1f}% du CA). {diag_salaires} Après dotations aux amortissements ({fmt_fcfa(masses['dotations'])}) et charges financières ({fmt_fcfa(masses['frais_fin'])}), la Capacité d'Autofinancement Globale (CAFG) s'élève à {fmt_fcfa(cafg)}, permettant de couvrir les remboursements d'emprunts à condition de maîtriser le BFR."
                ),
                (
                    "3. Structure Financière, BFR & Trésorerie",
                    f"La Trésorerie Nette s'établit à {fmt_fcfa(tn)}. {diag_bfr} Par ailleurs, le ratio de liquidité générale ressort à {liquidite_gen:.2f}x pour un taux d'endettement financier de {ratio_endettement:.1f}%."
                ),
                (
                    "4. Contrôle Interne, Risques Fiscaux OHADA & Audit Anti-Fraude",
                    f"{diag_fiscal_txt} {diag_fraude_txt}"
                ),
                (
                    "5. Plan d'Action Prioritaire & Perspectives à 3 Ans",
                    f"Nous recommandons quatre décisions immédiates : (1) régulariser sous 15 jours les écritures de caisse, comptes d'attente 471 et lettrages clients pour sécuriser l'entreprise face à l'administration fiscale ; (2) lancer un plan de recouvrement offensif sur les {fmt_fcfa(masses['clients'])} de créances clients ; (3) instaurer une double validation sur toute sortie de trésorerie ; (4) piloter la croissance visée de {croiss_ca}% par an qui permettrait de porter le Chiffre d'Affaires à {prev_tab[-1][1]} et le Résultat Net à {prev_tab[-1][3]} à l'horizon N+3."
                )
            ]

            st.divider()
            st.markdown("### 🎙️ Note de Synthèse Exécutive « Prête à Lire en Comité de Direction »")
            for t_sec, c_sec in discours_comite:
                with st.container(border=True):
                    st.markdown(f"**{t_sec}**")
                    st.write(c_sec)

            kpis_pdf = {
                "Chiffre d'Affaires": fmt_fcfa(ca_tot),
                "Excédent Brut (EBE)": f"{fmt_fcfa(ebe)} ({taux_ebe:.1f}%)",
                "Résultat Net": f"{fmt_fcfa(res_net)} ({taux_rn:.1f}%)",
                "Capacité Autofin. (CAFG)": fmt_fcfa(cafg),
                "Fonds de Roulement (FR)": fmt_fcfa(fr),
                "Besoin en Fonds de Roulement": f"{fmt_fcfa(bfr)} ({bfr_jours:.0f} j)",
                "Trésorerie Nette": fmt_fcfa(tn),
                "Montant Exposé / Risque Fraude": fmt_fcfa(montant_fraude_risque)
            }

            pdf_bytes = generer_pdf_comite(
                nom_cabinet, beneficiaire_nom, objet_mission, ninea_benef, rccm_benef, adresse_benef,
                mode_src_ana, score_compta, kpis_pdf, sig_rows, anomalies_tenue, alertes_fraude,
                discours_comite, prev_tab, nettoyer_texte_pdf
            )
            st.download_button(
                label="📥 Télécharger la Note de Synthèse & Rapport d'Audit Comité (PDF)",
                data=pdf_bytes,
                file_name=f"Rapport_Audit_Comite_{beneficiaire_nom.replace(' ', '_')}.pdf",
                mime="application/pdf",
                type="primary",
                key="dl_pdf_comite_m12"
            )

        elif "Mode 3" in mode_src_ana and res_rel is not None:
            creances_dehors = max(0.0, tot_fact_cli_inf - res_rel["encaissements"]) if tot_fact_cli_inf > 0 else 0.0
            projection_annuelle_fuites = res_rel["total_fuites_opacite"] * 12.0
            score_informel = max(10, int(100 - res_rel["taux_opacite"] * 1.8 - len(res_rel["fractionnements"]) * 10))

            st.divider()
            st.error(
                f"🚨 **ÉLECTROCHOC FINANCIER : {fmt_fcfa(res_rel['total_fuites_opacite'])} ({res_rel['taux_opacite']:.1f}% de vos encaissements) se sont évaporés en frais, retraits sans pièce ou prélèvements non contrôlés sur la période — soit {fmt_fcfa(projection_annuelle_fuites)} par an !**"
            )

            ik1, ik2, ik3, ik4 = st.columns(4)
            ik1.metric("Encaissements Relevés", fmt_m_fcfa(res_rel["encaissements"]), fmt_fcfa(res_rel["encaissements"]))
            ik2.metric("Frais & Agios Bancaires", fmt_m_fcfa(res_rel["frais_bancaires"]), f"Soit {fmt_fcfa(res_rel['frais_bancaires'] * 12)} / an")
            ik3.metric("Sorties Espèces Sans Pièce", fmt_m_fcfa(res_rel["retraits_especes"] + res_rel["cheques_divers_sans_nom"]), "Risque vol / coulage")
            ik4.metric("Prélèvements Perso Gérant", fmt_m_fcfa(res_rel["prelevements_perso"]), f"Soit {fmt_fcfa(res_rel['prelevements_perso'] * 12)} / an")

            ik5, ik6, ik7, ik8 = st.columns(4)
            ik5.metric("Total Décaissements", fmt_m_fcfa(res_rel["decaissements"]), fmt_fcfa(res_rel["decaissements"]))
            ik6.metric("Solde Final Détecté", fmt_m_fcfa(res_rel["solde_final_detecte"]), "Ce n'est PAS le bénéfice !")
            ik7.metric("Indice d'Opacité / Coulage", f"{res_rel['taux_opacite']:.1f} %", "Seuil toléré : < 3 %")
            ik8.metric("Hémorragie Projetée (12 mois)", fmt_m_fcfa(projection_annuelle_fuites), fmt_fcfa(projection_annuelle_fuites))

            df_pertes_chart = pd.DataFrame({
                "Source d'Hémorragie": [
                    "1. Frais & Agios Bancaires",
                    "2. Retraits Espèces Sans Justificatif",
                    "3. Prélèvements Perso Gérant",
                    "4. Chèques Divers Sans Nom",
                    "5. Ventes Non Encaissées"
                ],
                "Montant (FCFA)": [
                    res_rel["frais_bancaires"],
                    res_rel["retraits_especes"],
                    res_rel["prelevements_perso"],
                    res_rel["cheques_divers_sans_nom"],
                    creances_dehors
                ]
            }).set_index("Source d'Hémorragie")
            st.bar_chart(df_pertes_chart)

            if res_rel["lignes_suspectes"]:
                st.markdown("### 🔍 Preuves Relevées sur vos Comptes (Opérations à Risque & Fuites)")
                st.dataframe(pd.DataFrame(res_rel["lignes_suspectes"]), use_container_width=True)

            if res_rel["fractionnements"]:
                st.warning("⚠️ **Signaux de fractionnement / sorties groupées détectés :** " + " | ".join(res_rel["fractionnements"]))
            discours_informel = [
                (
                    "1. Le Constat Brut : Vous Encaissez Beaucoup, Mais Votre Argent S'Évapore",
                    f"Monsieur le Directeur ({beneficiaire_nom}), l'analyse objective de vos relevés bancaires et Mobile Money montre que votre activité génère un volume d'encaissements solide de {fmt_fcfa(res_rel['encaissements'])}. Cependant, {fmt_fcfa(res_rel['total_fuites_opacite'])} — soit {res_rel['taux_opacite']:.1f}% de tout l'argent qui rentre — sort sans contrôle comptable ni justificatif exploitable. Rapporté sur 12 mois, cela représente une hémorragie silencieuse de {fmt_fcfa(projection_annuelle_fuites)}."
                ),
                (
                    "2. Les 4 Fuites Concrètes qui Vous Font Perdre de l'Argent Aujourd'hui",
                    f"Premièrement, les frais bancaires, commissions et agios de découvert vous ont coûté {fmt_fcfa(res_rel['frais_bancaires'])} sur cette seule période (soit {fmt_fcfa(res_rel['frais_bancaires'] * 12)} par an) faute de pilotage de trésorerie. Deuxièmement, {fmt_fcfa(res_rel['retraits_especes'])} ont été retirés en espèces sans pièce justificative : sans brouillard de caisse numéroté, vous êtes exposé à un risque permanent de coulage ou de détournement interne sans aucune preuve juridique. Troisièmement, {fmt_fcfa(res_rel['cheques_divers_sans_nom'])} ont été payés par chèques 'Divers' sans fournisseur identifié. Quatrièmement, les prélèvements personnels de {fmt_fcfa(res_rel['prelevements_perso'])} mélangent votre patrimoine privé et la trésorerie de l'entreprise."
                ),
                (
                    "3. L'Illusion du Solde Bancaire & Le Danger Fiscal Imminent",
                    f"Le solde affiché de {fmt_fcfa(res_rel['solde_final_detecte'])} n'est pas votre bénéfice net : vous devez encore payer vos fournisseurs, renouveler votre stock et couvrir vos charges fixes. De plus, au Sénégal comme dans toute la zone UEMOA, les flux bancaires, Wave et Orange Money sont désormais tracés par l'administration fiscale. Encaisser plusieurs millions par mois sans comptabilité SYSCOHADA ni déclarations régulières vous expose à une taxation d'office avec des pénalités pouvant atteindre 100% des droits, tout en vous bloquant l'accès aux crédits bancaires et aux gros marchés."
                ),
                (
                    "4. Notre Plan de Sauvetage en 30 Jours (Rentabilisé dès le 1er Mois)",
                    f"En structurant immédiatement votre gestion avec {nom_cabinet}, nous mettons en place : (1) la séparation stricte entre votre rémunération de dirigeant et la trésorerie de l'entreprise ; (2) un contrôle hebdomadaire de caisse et de banque éliminant tout retrait sans justificatif ; (3) le suivi des créances clients et dettes fournisseurs ; (4) l'établissement de vos états financiers SYSCOHADA pour négocier des lignes de crédit bancaire à taux réduit et supprimer les agios de découvert. Les économies réalisées sur les fuites et frais bancaires couvrent largement le coût de notre accompagnement."
                )
            ]

            st.divider()
            st.markdown("### 🎙️ Argumentaire Commercial « Prêt à Lire Face au Dirigeant »")
            for t_inf, c_inf in discours_informel:
                with st.container(border=True):
                    st.markdown(f"**{t_inf}**")
                    st.write(c_inf)

            prev_inf_tab = [
                ["Situation Actuelle (12m)", fmt_fcfa(res_rel["encaissements"] * 12), fmt_fcfa(projection_annuelle_fuites), "Risque élevé"],
                ["Année 1 (Structurée)", fmt_fcfa(res_rel["encaissements"] * 12 * 1.15), fmt_fcfa(projection_annuelle_fuites * 0.25), "Gain +75% fuites"],
                ["Année 2 (Croissance)", fmt_fcfa(res_rel["encaissements"] * 12 * 1.35), fmt_fcfa(projection_annuelle_fuites * 0.10), "Accès Crédit"],
                ["Année 3 (Maturité)", fmt_fcfa(res_rel["encaissements"] * 12 * 1.60), fmt_fcfa(projection_annuelle_fuites * 0.05), "PME Bancable"]
            ]

            sig_inf_rows = [
                ["Total Encaissements Constatés (Période)", fmt_fcfa(res_rel["encaissements"]), "100,0 %"],
                ["Total Décaissements Constatés (Période)", fmt_fcfa(res_rel["decaissements"]), f"{(res_rel['decaissements'] / res_rel['encaissements'] * 100 if res_rel['encaissements'] else 0):.1f} %"],
                ["Frais, Commissions & Agios Bancaires", fmt_fcfa(res_rel["frais_bancaires"]), f"{fmt_fcfa(res_rel['frais_bancaires'] * 12)} / an"],
                ["Sorties Espèces Sans Justificatif", fmt_fcfa(res_rel["retraits_especes"]), "Risque vol/coulage"],
                ["Chèques / Paiements Divers Sans Nom", fmt_fcfa(res_rel["cheques_divers_sans_nom"]), "Opacité totale"],
                ["Prélèvements Personnels Dirigeant", fmt_fcfa(res_rel["prelevements_perso"]), f"{fmt_fcfa(res_rel['prelevements_perso'] * 12)} / an"],
                ["Total Hémorragie / Fuites Détectées", fmt_fcfa(res_rel["total_fuites_opacite"]), f"{res_rel['taux_opacite']:.1f} % des entrées"],
                ["Hémorragie Financière Projetée (12 mois)", fmt_fcfa(projection_annuelle_fuites), "Coût de l'informel"]
            ]

            kpis_inf_pdf = {
                "Encaissements Période": fmt_fcfa(res_rel["encaissements"]),
                "Décaissements Période": fmt_fcfa(res_rel["decaissements"]),
                "Frais & Agios Cachés": fmt_fcfa(res_rel["frais_bancaires"]),
                "Sorties Espèces Sans Pièce": fmt_fcfa(res_rel["retraits_especes"]),
                "Prélèvements Perso Gérant": fmt_fcfa(res_rel["prelevements_perso"]),
                "Chèques Divers Sans Nom": fmt_fcfa(res_rel["cheques_divers_sans_nom"]),
                "Fuites Période (Taux Opacité)": f"{fmt_fcfa(res_rel['total_fuites_opacite'])} ({res_rel['taux_opacite']:.1f}%)",
                "Perte Annuelle Projetée (12m)": fmt_fcfa(projection_annuelle_fuites)
            }

            b_inf1, b_inf2 = st.columns(2)
            with b_inf1:
                if st.button("✅ Le dirigeant signe avec nous : Ouvrir sa Comptabilité (Journal AN)", type="primary", key="btn_conv_inf5"):
                    dt_op = dos.get("date_reprise", datetime.today().strftime("%Y-%m-%d"))
                    solde_tr_inf = max(0.0, res_rel["solde_final_detecte"])
                    cap_inf = solde_tr_inf + creances_dehors
                    if solde_tr_inf > 0:
                        ctx["enregistrer_operation_comptable"]([{"Date": dt_op, "Journal": "AN", "Piece": "INIT-INF", "Compte": "52101", "Libelle": "Trésorerie initiale reconstituée", "Debit": solde_tr_inf, "Credit": 0.0}], "52101 - BOA (Bank of Africa)")
                    if creances_dehors > 0:
                        ctx["enregistrer_operation_comptable"]([{"Date": dt_op, "Journal": "AN", "Piece": "INIT-INF", "Compte": "411000", "Libelle": "Créances clients à recouvrer", "Debit": creances_dehors, "Credit": 0.0}], "Ouverture")
                        ctx["creer_titre_ouvert"]("Client (411)", "INIT-CLI", "Créances Reconstituées", dt_op, 15, creances_dehors)
                    if cap_inf > 0:
                        ctx["enregistrer_operation_comptable"]([{"Date": dt_op, "Journal": "AN", "Piece": "INIT-INF", "Compte": "103000", "Libelle": "Capital initial reconstitué", "Debit": 0.0, "Credit": cap_inf}], "Ouverture")
                    st.success("🎉 Comptabilité initialisée dans le Journal Central et créances envoyées au Recouvrement !")

            with b_inf2:
                pdf_inf_bytes = generer_pdf_comite(
                    nom_cabinet, beneficiaire_nom, objet_mission, ninea_benef, rccm_benef, adresse_benef,
                    "Diagnostic Trésorerie & Hémorragie Financière (Sans Comptabilité)", score_informel,
                    kpis_inf_pdf, sig_inf_rows, list(), list(), discours_informel, prev_inf_tab, nettoyer_texte_pdf
                )
                st.download_button(
                    label="📥 Télécharger le Diagnostic Électrochoc & Offre (PDF)",
                    data=pdf_inf_bytes,
                    file_name=f"Diagnostic_Electrochoc_{beneficiaire_nom.replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    type="primary",
                    key="dl_pdf_inf_m3"
                )
    with sp5_2:
        st.subheader(f"📞 Suivi des Impayés Clients, Dettes Fournisseurs & Relances — {dos['secteur']}")
        t_ouv = st.session_state["titres_ouverts"]
        if t_ouv.empty:
            st.info("Aucun titre ouvert pour le moment. Saisissez une facture en Pôle 2 ou activez un dossier en Pôle 5.1.")
        else:
            cli_imp = t_ouv[(t_ouv["Type"] == "Client (411)") & (t_ouv["Reste_A_Payer"] > 0)].copy()
            frn_imp = t_ouv[(t_ouv["Type"] == "Fournisseur (401)") & (t_ouv["Reste_A_Payer"] > 0)].copy()
            mr1, mr2 = st.columns(2)
            mr1.metric("💰 Créances Clients Impayées", fmt_fcfa(cli_imp["Reste_A_Payer"].sum()))
            mr2.metric("📤 Dettes Fournisseurs à Payer", fmt_fcfa(frn_imp["Reste_A_Payer"].sum()))
            st.dataframe(cli_imp, use_container_width=True)
            st.dataframe(frn_imp, use_container_width=True)

            if not cli_imp.empty:
                cli_rel = st.selectbox("Client à relancer :", sorted(cli_imp["Tiers"].unique().tolist()), key="sel_cli_oh5")
                tot_c_rel = cli_imp[cli_imp["Tiers"] == cli_rel]["Reste_A_Payer"].sum()
                txt_md = f"Objet : MISE EN DEMEURE DE PAYER ({'Article 13 Code CIMA' if 'CIMA' in dos['secteur'] else 'Droit OHADA AUDCG/AUPSRVE'})\n\nMadame, Monsieur ({cli_rel}),\n\nVotre compte présente un solde impayé de {fmt_fcfa(tot_c_rel)}. Merci de régulariser sous 8 jours.\n\nDirection Financière — {dos['raison_sociale']}"
                st.text_area("Courrier :", value=txt_md, height=150, key="ar_md5")
                pdf_md = FPDF()
                pdf_md.add_page()
                pdf_md.set_font("Helvetica", "", 11)
                pdf_md.multi_cell(0, 6, nettoyer_texte_pdf(txt_md))
                st.download_button("📄 Télécharger Mise en Demeure PDF", data=bytes(pdf_md.output()), file_name=f"Relance_{cli_rel.replace(' ', '_')}.pdf", mime="application/pdf")

    with sp5_3:
        st.subheader("📚 Encyclopédie Pratique des 30 Opérations Courantes (SYSCOHADA Révisé / Sénégal)")
        st.caption("Sélectionnez une catégorie puis une opération pour voir immédiatement les numéros de comptes Débit / Crédit et le réflexe fiscal DGID / CAC.")

        encyclopedie_30 = {
            "🛒 A. Achats, Ventes & TVA (Opérations 1 à 8)": {
                "01. Achat de marchandises (Négoce) à crédit avec TVA 18 %": (
                    "**Journal AC :**\n"
                    "- **DÉBIT `601100`** (Achats de marchandises) : Montant HT\n"
                    "- **DÉBIT `445200`** (TVA récupérable sur achats) : TVA 18 %\n"
                    "- **CRÉDIT `401100`** (Fournisseurs ordinaires) : Montant TTC."
                ),
                "02. Achat de matériaux de construction / matières premières (BTP / Production)": (
                    "**Journal AC :**\n"
                    "- **DÉBIT `602100`** (Achats de matières premières et fournitures liées) : Montant HT\n"
                    "- **DÉBIT `445200`** (TVA récupérable) : TVA 18 %\n"
                    "- **CRÉDIT `401100`** (Fournisseurs) : Montant TTC.\n"
                    "💡 *Ne jamais mettre les matériaux BTP en `601` pour ne pas fausser la marge commerciale.*"
                ),
                "03. Achat avec Précompte TVA (Fournisseur NINEA finissant par 1 — Régime CGU)": (
                    "**Journal AC :**\n"
                    "- **DÉBIT `601/602/605`** : Montant HT\n"
                    "- **DÉBIT `445200`** (TVA déductible) : TVA 18 %\n"
                    "- **CRÉDIT `401100`** (Fournisseur) : **Montant HT uniquement** (net à payer au fournisseur)\n"
                    "- **CRÉDIT `444100`** (État, TVA précomptée à reverser) : Montant de la TVA.\n"
                    "⚠️ *Délivrer obligatoirement l'Attestation de Précompte TVA au fournisseur.*"
                ),
                "04. Vente de marchandises ou prestation de services avec TVA 18 %": (
                    "**Journal VE :**\n"
                    "- **DÉBIT `411100`** (Clients ordinaires) : Montant TTC\n"
                    "- **CRÉDIT `701100`** (Ventes marchandises) ou **`704000`** (Travaux BTP) ou **`706000`** (Services) : Montant HT\n"
                    "- **CRÉDIT `443100`** (TVA facturée sur ventes) : TVA 18 %."
                ),
                "05. Retenue de Garantie BTP (5 % bloqué par le client pendant 12 mois)": (
                    "**Journal VE (à la facturation) :**\n"
                    "- **DÉBIT `411100`** (Clients ordinaires) : 95 % du TTC\n"
                    "- **DÉBIT `411700`** (Clients, retenues de garantie) : 5 % du TTC\n"
                    "- **CRÉDIT `704000`** (Travaux facturés) : 100 % du HT\n"
                    "- **CRÉDIT `443100`** (TVA facturée) : 100 % de la TVA.\n"
                    "💡 *À la réception définitive (12 mois après) : Débit `521` Banque / Crédit `411700`.*"
                ),
                "06. Acompte versé à un fournisseur avant livraison (Commande en cours)": (
                    "**Journal BQ / CA :**\n"
                    "- **DÉBIT `409100`** (Fournisseurs, avances et acomptes versés) : Montant versé\n"
                    "- **CRÉDIT `521000`** (Banque) ou **`57100`** (Caisse).\n"
                    "💡 *À réception de la facture finale : Solder `409100` au crédit par le débit de `401100`.*"
                ),
                "07. Acompte reçu d'un client avant facturation définitive": (
                    "**Journal BQ / CA :**\n"
                    "- **DÉBIT `521000`** (Banque) : Montant encaissé\n"
                    "- **CRÉDIT `419100`** (Clients, avances et acomptes reçus) : Montant encaissé.\n"
                    "💡 *Pour une prestation de services, la TVA sur l'acompte encaissé est exigible dès l'encaissement.*"
                ),
                "08. Facture d'avoir / Rabais, Remise, Ristourne (RRR) accordé à un client": (
                    "**Journal VE (Avoir) :**\n"
                    "- **DÉBIT `709100`** (RRR accordés par l'entreprise) : Montant HT de la remise\n"
                    "- **DÉBIT `443100`** (TVA facturée — régularisation) : TVA 18 %\n"
                    "- **CRÉDIT `411100`** (Clients) : Montant TTC de l'avoir."
                ),
            },
            "🏢 B. Charges Externes, Loyers & Retenues Fiscales (Opérations 9 à 15)": {
                "09. Prestataire / Consultant sans NINEA réel (Retenue BRS 5 % SN / BNC 7,5 % CI)": (
                    "**Journal AC :**\n"
                    "- **DÉBIT `632400`** (Honoraires / Prestations extérieures) : Montant Brut\n"
                    "- **CRÉDIT `401100`** (Fournisseur) : 95 % (SN) ou 92,5 % (CI)\n"
                    "- **CRÉDIT `447800`** (État, retenues à la source BRS/BNC) : 5 % (SN) ou 7,5 % (CI).\n"
                    "⚠️ *Sans cette retenue, la DGID rejette la déductibilité de la charge en contrôle fiscal.*"
                ),
                "10. Loyer commercial versé à un propriétaire bailleur personne physique (Retenue 5 % SN)": (
                    "**Journal AC :**\n"
                    "- **DÉBIT `622200`** (Locations de bâtiments) : Loyer Brut\n"
                    "- **CRÉDIT `401100`** (Bailleur) : 95 % du loyer (si loyer mensuel >= seuil légal CGI Sénégal)\n"
                    "- **CRÉDIT `447800`** (État, retenue sur loyers) : 5 % à reverser sur e-Tax."
                ),
                "11. Facture SENELEC, SDE/SEN'EAU, Carburant & Fournitures de bureau": (
                    "**Journal AC :**\n"
                    "- **DÉBIT `605100`** (Eau), **`605200`** (Électricité), **`605300`** (Carburant) ou **`605500`** (Fournitures bureau) : HT\n"
                    "- **DÉBIT `445200`** (TVA récupérable — attention : TVA non récupérable sur véhicules de tourisme)\n"
                    "- **CRÉDIT `401100`** (Fournisseur) : TTC."
                ),
                "12. Frais de télécommunications & Internet (Orange, Sonatel, Free)": (
                    "**Journal AC :**\n"
                    "- **DÉBIT `628100`** (Frais de téléphone) ou **`628800`** (Internet / Fibre) : Montant HT\n"
                    "- **DÉBIT `445400`** (TVA récupérable sur services) : TVA 18 %\n"
                    "- **CRÉDIT `401100`** (Opérateur) : Montant TTC."
                ),
                "13. Prime d'assurance annuelle (Véhicules utilitaires, locaux, RC Pro)": (
                    "**Journal AC :**\n"
                    "- **DÉBIT `625100`** (Assurances multirisques) ou **`625200`** (Assurances matériel de transport) : Prime totale (exonérée de TVA, soumise à taxe sur conventions d'assurance incluse)\n"
                    "- **CRÉDIT `401100`** (Compagnie / Courtier) : Montant total."
                ),
                "14. Entretien, vidange et réparation d'un véhicule ou local": (
                    "**Journal AC :**\n"
                    "- **DÉBIT `624100`** (Entretien biens immobiliers) ou **`624200`** (Entretien matériel transport) : HT\n"
                    "- **DÉBIT `445400`** (TVA récupérable sur services) : TVA 18 %\n"
                    "- **CRÉDIT `401100`** (Garage / Prestataire) : TTC."
                ),
                "15. Paiement de la Patente / Contribution Économique Locale (CEL) & Droits de timbre": (
                    "**Journal OD / BQ :**\n"
                    "- **DÉBIT `641200`** (Patentes, licences et taxes annexes) ou **`646200`** (Droits de timbre) : Montant payé\n"
                    "- **CRÉDIT `521000`** (Banque) ou **`442000`** (État, autres impôts et taxes)."
                ),
            },
            "🏦 C. Trésorerie, Banques & Cautions (Opérations 16 à 21)": {
                "16. Frais bancaires, commissions de tenue de compte & TOB (17 % Sénégal)": (
                    "**Journal BQ (Avis de débit) :**\n"
                    "- **DÉBIT `631800`** (Autres frais bancaires) : Montant HT\n"
                    "- **DÉBIT `445400`** (TVA / TOB récupérable) : TOB 17 %\n"
                    "- **CRÉDIT `521000`** (Banque) : Total TTC prélevé."
                ),
                "17. Agios et intérêts débiteurs sur découvert bancaire": (
                    "**Journal BQ :**\n"
                    "- **DÉBIT `674500`** (Intérêts bancaires et sur opérations de financement) : Montant HT\n"
                    "- **DÉBIT `445400`** (TOB 17 % si applicable) : Taxe\n"
                    "- **CRÉDIT `521000`** (Banque) : Total prélevé."
                ),
                "18. Caution de soumission ou de bonne exécution bloquée par la banque": (
                    "**Journal BQ :**\n"
                    "- **DÉBIT `275100`** (Dépôts et cautionnements versés) : Montant bloqué\n"
                    "- **CRÉDIT `521000`** (Banque) : Montant bloqué.\n"
                    "💡 *À la mainlevée du marché : Débit `521000` / Crédit `275100`.*"
                ),
                "19. Approvisionnement de la Caisse depuis la Banque (Retrait d'espèces)": (
                    "**Journal BQ / CA (via compte de virement interne `585000`) :**\n"
                    "- Étape 1 (Banque) : **DÉBIT `585000`** / **CRÉDIT `521000`**\n"
                    "- Étape 2 (Caisse) : **DÉBIT `57100`** / **CRÉDIT `585000`**.\n"
                    "💡 *Le compte `585000` doit toujours revenir à 0 FCFA.*"
                ),
                "20. Encaissement client par Wave ou Orange Money": (
                    "**Journal BQ (Mobile Money) :**\n"
                    "- **DÉBIT `52199`** (Mobile Money Wave / OM) : Montant encaissé\n"
                    "- **CRÉDIT `411100`** (Clients) : Montant encaissé.\n"
                    "💡 *Les frais de transfert Wave/OM prélevés vont au débit du `631800`.*"
                ),
                "21. Régularisation d'une Caisse créditrice (57100 négative) sur justificatifs du gérant": (
                    "**Journal OD :**\n"
                    "- **DÉBIT `57100`** (Caisse) : Montant de l'écart\n"
                    "- **CRÉDIT `462100`** (Associés, comptes courants — en SARL/SA) ou **`104100`** (Compte de l'exploitant — en Entreprise Individuelle)."
                ),
            },
            "🏗️ D. Immobilisations, Paie & Clôture Annuelle (Opérations 22 à 30)": {
                "22. Acquisition d'un véhicule utilitaire, ordinateur ou machine (> 500 000 FCFA)": (
                    "**Journal OD / AC :**\n"
                    "- **DÉBIT `244100`** (Matériel de transport) ou **`241100`** (Matériel & outillage) : Coût d'acquisition HT\n"
                    "- **DÉBIT `445100`** (TVA récupérable sur immobilisations — non récupérable sur véhicule de tourisme) : TVA 18 %\n"
                    "- **CRÉDIT `481200`** (Fournisseurs d'investissements) : Montant TTC."
                ),
                "23. Dotation annuelle aux amortissements (Clôture 31/12)": (
                    "**Journal OD :**\n"
                    "- **DÉBIT `681300`** (Dotations aux amortissements des immobilisations corporelles) : Annuité\n"
                    "- **CRÉDIT `284400`** (Amortissement matériel de transport) ou **`284100`** (Matériel & outillage) : Annuité."
                ),
                "24. Cession (vente) d'un véhicule ou matériel immobilisé": (
                    "**Journal OD (3 étapes SYSCOHADA Révisé) :**\n"
                    "- 1. Dotation complémentaire jusqu'au jour de vente : **DÉBIT `681300`** / **CRÉDIT `284xxx`**\n"
                    "- 2. Facture de vente : **DÉBIT `485100`** (Créances sur cessions d'immo) / **CRÉDIT `822000`** (Produits des cessions) + **`443100`** (TVA)\n"
                    "- 3. Sortie du bien : **DÉBIT `812000`** (Valeur comptable des cessions) + **DÉBIT `284xxx`** (Cumul amort.) / **CRÉDIT `24xxxx`** (Valeur brute)."
                ),
                "25. Avance ou acompte sur salaire versé à un employé en cours de mois": (
                    "**Journal CA / BQ :**\n"
                    "- **DÉBIT `421100`** (Personnel, avances et acomptes) : Montant versé\n"
                    "- **CRÉDIT `57100`** ou **`521000`** : Montant versé (à déduire du salaire net en fin de mois)."
                ),
                "26. Comptabilisation de la Paie mensuelle (OD de Paie Sénégal / UEMOA)": (
                    "**Journal OD :**\n"
                    "- **DÉBIT `661100`** (Salaires bruts) + **DÉBIT `664100`** (Charges sociales patronales IPRES/CSS/CFCE)\n"
                    "- **CRÉDIT `422000`** (Salaires nets à payer)\n"
                    "- **CRÉDIT `431000`** (Cotisations sociales IPRES + CSS à reverser)\n"
                    "- **CRÉDIT `447200`** (Impôts retenus sur salaires IR + TRIMF)."
                ),
                "27. Cut-Off 31/12 : Facture fournisseur non encore reçue (Marchandise livrée ou service fait)": (
                    "**Journal OD au 31/12 :**\n"
                    "- **DÉBIT `601/62x`** : Montant HT\n"
                    "- **DÉBIT `445500`** (TVA récupérable sur factures non parvenues) : TVA 18 %\n"
                    "- **CRÉDIT `408100`** (Fournisseurs, factures non parvenues) : Montant TTC."
                ),
                "28. Cut-Off 31/12 : Travaux ou prestations achevés mais facture client non encore émise": (
                    "**Journal OD au 31/12 :**\n"
                    "- **DÉBIT `418100`** (Clients, factures à établir) : Montant TTC\n"
                    "- **CRÉDIT `704/706`** (Travaux / Services) : Montant HT\n"
                    "- **CRÉDIT `443500`** (TVA sur factures à établir) : TVA 18 %."
                ),
                "29. Constatation d'une créance client douteuse et dépréciation": (
                    "**Journal OD :**\n"
                    "- Reclassement : **DÉBIT `416200`** (Créances douteuses) / **CRÉDIT `411100`** (Clients ordinaires) pour le TTC\n"
                    "- Dépréciation (sur le HT) : **DÉBIT `659400`** (Charges pour dépréciations sur créances) / **CRÉDIT `491200`** (Dépréciations des créances douteuses)."
                ),
                "30. Impôt sur les Sociétés (IS 30 % Sénégal) ou IMF de fin d'exercice": (
                    "**Journal OD :**\n"
                    "- **DÉBIT `891100`** (Impôts sur les bénéfices de l'exercice) : Montant IS ou IMF\n"
                    "- **CRÉDIT `441100`** (État, impôt sur les bénéfices) : Montant dû (après imputation des acomptes provisionnels)."
                ),
            }
        }

        cat_choisie = st.selectbox("1. Choisissez le domaine comptable :", list(encyclopedie_30.keys()), key="sel_cat_30")
        ops_cat = encyclopedie_30[cat_choisie]
        op_choisie = st.selectbox("2. Choisissez l'opération précise :", list(ops_cat.keys()), key="sel_op_30")
        st.info(ops_cat[op_choisie])

    with sp5_4:
        st.subheader("🔔 Centre de Veille Continue & Mises à Jour Sous Validation")
        st.info("🛡️ Aucune mise à jour n'est appliquée sans votre clic de validation. Vous pouvez aussi enregistrer ici toute nouvelle règle fiscale ou sociale.")

        if "catalogue_veille" not in st.session_state:
            st.session_state["catalogue_veille"] = [
                {"id": "MAJ-2026-01", "titre": "Contrôle Précompte TVA & Code Fiscal NINEA (DGID)", "detail": "Paiement HT obligatoire sur code fiscal 1 (CGU) + attestation de précompte PDF."},
                {"id": "MAJ-2026-02", "titre": "Plafonds DSN CSS (63 000 FCFA) & IPRES RG (432 000 FCFA)", "detail": "Application des plafonds sociaux mensuels Sénégal & CNPS Côte d'Ivoire."},
                {"id": "MAJ-2026-03", "titre": "Audit Croisé Anti-Fraude & Diagnostic Électrochoc Informel", "detail": "Rapprochement Balance/Relevés (détection détournement) et analyse d'hémorragie financière sans compta."}
            ]

        with st.expander("➕ Ajouter une nouvelle mise à jour réglementaire / nouveauté métier"):
            nv_id = st.text_input("Code MAJ :", value=f"MAJ-2026-0{len(st.session_state['catalogue_veille']) + 1}", key="nv_id_maj")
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
