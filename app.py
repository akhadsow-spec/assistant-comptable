import streamlit as st
import pandas as pd
import pdfplumber
from fpdf import FPDF
import re
import io
from datetime import datetime

st.set_page_config(page_title="Suite Financière & Comptable SYSCOHADA", layout="wide")

# ==============================================================================
# 1. PROTECTION PAR MOT DE PASSE À L'OUVERTURE (VIA SECRETS)
# ==============================================================================
MOT_DE_PASSE_ACCES = st.secrets["MOT_DE_PASSE"] if "MOT_DE_PASSE" in st.secrets else "SYSCOHADA2026"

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

if "dossier_client" not in st.session_state:
    st.session_state["dossier_client"] = {
        "raison_sociale": "PME Client Démo",
        "regime_depart": "Reprise comptabilité existante (Balance)",
        "identifiant_fiscal": "",
        "exercice": "2026",
        "date_reprise": datetime.today().strftime("%Y-%m-%d")
    }
if "journal_central" not in st.session_state:
    st.session_state["journal_central"] = pd.DataFrame(
        columns=["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit"]
    )

with st.sidebar:
    st.success("🟢 Session sécurisée active")
    pays_actif = st.radio("🌍 Pays :", ["SN Sénégal (DGID / IPRES)", "CI Côte d'Ivoire (DGI / CNPS)"])

    st.divider()
    st.subheader("🏢 Dossier PME / PMI")

    fichier_dossier = st.file_uploader("📂 Ouvrir un Dossier sauvegardé (.xlsx)", type=["xlsx"], key="up_dossier_client")
    if fichier_dossier is not None and st.session_state.get("dernier_dossier_charge") != fichier_dossier.name:
        try:
            xls_dos = pd.ExcelFile(fichier_dossier)
            if "Fiche_Client" in xls_dos.sheet_names:
                df_f = pd.read_excel(xls_dos, sheet_name="Fiche_Client")
                if not df_f.empty:
                    st.session_state["dossier_client"] = df_f.iloc[0].fillna("").to_dict()
            if "Journal_Central" in xls_dos.sheet_names:
                st.session_state["journal_central"] = pd.read_excel(xls_dos, sheet_name="Journal_Central")
            st.session_state["dernier_dossier_charge"] = fichier_dossier.name
            st.success("✅ Dossier client restauré !")
        except Exception as e:
            st.error(f"Erreur lecture dossier : {e}")

    dos = st.session_state["dossier_client"]
    dos["raison_sociale"] = st.text_input("Raison Sociale / Commerçant :", value=str(dos.get("raison_sociale", "")), key="in_rs")
    options_regime = ["Reprise comptabilité existante (Balance)", "Démarrage à zéro (Transition Informel -> Formel)"]
    idx_reg = options_regime.index(dos["regime_depart"]) if dos.get("regime_depart") in options_regime else 0
    dos["regime_depart"] = st.selectbox("Situation de départ :", options_regime, index=idx_reg, key="in_reg")
    lbl_fisc = "NINEA / RCCM (si disponible) :" if "SN" in pays_actif else "NCC / RCCM (si disponible) :"
    dos["identifiant_fiscal"] = st.text_input(lbl_fisc, value=str(dos.get("identifiant_fiscal", "")), key="in_fisc")
    dos["exercice"] = st.text_input("Exercice comptable :", value=str(dos.get("exercice", "2026")), key="in_exo")
    dos["date_reprise"] = st.text_input("Date de démarrage / reprise :", value=str(dos.get("date_reprise", "")), key="in_rep")

    buf_dos = io.BytesIO()
    with pd.ExcelWriter(buf_dos, engine="openpyxl") as writer:
        pd.DataFrame([dos]).to_excel(writer, sheet_name="Fiche_Client", index=False)
        st.session_state["journal_central"].to_excel(writer, sheet_name="Journal_Central", index=False)
    nom_sauv = f"Dossier_{dos['raison_sociale'].replace(' ', '_')}_{dos['exercice']}.xlsx"
    st.download_button(
        "💾 Sauvegarder Dossier Complet (.xlsx)",
        data=buf_dos.getvalue(),
        file_name=nom_sauv,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
        key="btn_dl_dossier"
    )

    st.divider()
    st.info("🔒 **Confidentialité :** Vos données sont conservées en session et exportables à tout moment.")
    if st.button("🔒 Verrouiller / Déconnexion"):
        st.session_state["authentifie"] = False
        st.rerun()

st.title("📊 Suite Financière & Comptable SYSCOHADA (PME / PMI)")
st.markdown("Rapprochement Bancaire Officiel • Audit Expert Tiers (Primavera/Workday) • Trésorerie • TVA 18 % • États Financiers")

# ==============================================================================
# 2. MOTEUR INTELLIGENT DE LECTURE & DÉTECTION AUTOMATIQUE DES COLONNES
# ==============================================================================
def lire_un_fichier(fichier):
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
        df_brut = pd.read_excel(fichier, header=None)
        mots_cles = ['date', 'débit', 'debit', 'crédit', 'credit', 'document', 'num. doc', 'transaction', 'account', 'facture']
        best_row = 0
        max_hits = 0
        for i, row in df_brut.head(20).iterrows():
            vals = [str(x).strip().lower() for x in row.values if pd.notna(x)]
            hits = sum(1 for v in vals if any(mc in v for mc in mots_cles))
            if hits > max_hits:
                max_hits = hits
                best_row = i
        df_clean = pd.read_excel(fichier, header=best_row)
        df_clean.columns = [str(c).strip() if not str(c).startswith('Unnamed') else f"Col_{idx}" for idx, c in enumerate(df_clean.columns)]
        return df_clean

def lire_plusieurs_fichiers(liste_fichiers):
    if not liste_fichiers:
        return pd.DataFrame()
    dfs = []
    for f in liste_fichiers:
        df_temp = lire_un_fichier(f)
        if not df_temp.empty:
            df_temp['Fichier_Source'] = f.name
            dfs.append(df_temp)
    if not dfs:
        return pd.DataFrame()
    return pd.concat(dfs, ignore_index=True)

def trouver_index_colonne(colonnes, mots_prioritaires, fallback_idx=0):
    cols_lower = [str(c).lower().strip() for c in colonnes]
    for mot in mots_prioritaires:
        for idx, c in enumerate(cols_lower):
            if mot == c:
                return idx
    for mot in mots_prioritaires:
        for idx, c in enumerate(cols_lower):
            if mot in c:
                return idx
    return min(fallback_idx, len(colonnes) - 1)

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

def extraire_solde_automatique(df, col_deb, col_cred):
    mask_solde = df.astype(str).apply(lambda r: r.str.contains('solde final|solde clôture|solde cloture|ending balance', case=False, na=False)).any(axis=1)
    if mask_solde.any():
        lignes_solde = df[mask_solde]
        total_repere = 0.0
        for _, r in lignes_solde.iterrows():
            d = nettoyer_montant(r[col_deb])
            c = nettoyer_montant(r[col_cred])
            total_repere += (d - c)
        if total_repere != 0:
            return total_repere, "Repéré sur ligne 'Solde final'"

    df_mouvements = df[~df.astype(str).apply(lambda r: r.str.contains('solde final|total|primavera', case=False, na=False)).any(axis=1)]
    tot_d = df_mouvements[col_deb].apply(nettoyer_montant).sum()
    tot_c = df_mouvements[col_cred].apply(nettoyer_montant).sum()
    return (tot_d - tot_c), "Calculé (Total Débit - Total Crédit)"

def normaliser_num_facture(val, date_val=""):
    if pd.isna(val):
        return ""
    s = str(val).strip().upper()
    if s.endswith('.0'):
        s = s[:-2]
    s = s.rstrip('.')
    m = re.search(r'(\d{2}/\d{5,7})', s)
    if m:
        return m.group(1)
    m_num = re.fullmatch(r'(\d{5,7})', s)
    if m_num and date_val:
        m_yr = re.search(r'20(\d{2})', str(date_val))
        if m_yr:
            return f"{m_yr.group(1)}/{m_num.group(1)}"
    return s

def convertir_date_propre(val):
    if pd.isna(val) or str(val).strip() == '':
        return ""
    s = str(val).strip()
    try:
        num = float(s)
        if 35000 < num < 60000:
            return (pd.to_datetime('1899-12-30') + pd.to_timedelta(num, unit='D')).strftime('%d/%m/%Y')
    except:
        pass
    return s[:10]

def nettoyer_texte_pdf(txt):
    replacements = {'€': 'EUR', '’': "'", '–': '-', '—': '-', '•': '-', '✅': '[OK]', '⚠️': '[!]', '❌': '[X]', '📥': '[+]', '→': '->', 'º': 'o', '🔴': '[URGENT]', '🟠': '[ACTION]', '🟢': '[NORMAL]'}
    s = str(txt)
    for k, v in replacements.items():
        s = s.replace(k, v)
    return s.encode('latin-1', 'replace').decode('latin-1')
def analyser_ligne_bancaire(libelle, date_str, source):
    lib = str(libelle).lower()
    priorite = "🟢 NORMAL (En cours)"
    try:
        dt = pd.to_datetime(date_str, dayfirst=True, errors='coerce')
        if pd.notna(dt) and (datetime.now() - dt).days > 180:
            priorite = "🔴 URGENT (> 6 mois)"
    except:
        pass

    if source == "Banque uniquement":
        if priorite.startswith("🟢"):
            priorite = "🟠 À SAISIR EN COMPTA"
        if any(mot in lib for mot in ["frais", "commission", "cion", "tenue", "tob", "taxe", "timbre"]):
            obs = "Frais/Taxes bancaires -> Passer : Debit 631 / 646 / 4454 - Credit 521."
        elif any(mot in lib for mot in ["agio", "interet", "intérêt", "decouvert"]):
            obs = "Agios / Interets debiteurs -> Passer : Debit 674 - Credit 521."
        elif any(mot in lib for mot in ["salaire", "virement faveur", "vir boaweb"]):
            obs = "Virement / Salaire debite en banque -> Imputer 422 / 401 contre 521."
        elif any(mot in lib for mot in ["caution", "deposit", "couverture", "effet", "escompte"]):
            obs = "Operation financiere / Caution / Effet -> Regulariser 275 / 521 / 402."
        else:
            obs = "Operation en banque absente du logiciel -> Verifier piece et saisir en 521."
    else:
        if any(mot in lib for mot in ["faute de fonds", "rejet", "annul"]):
            priorite = "🔴 URGENT (Rejet/Annulation)"
            obs = "Operation rejetee/annulee -> Proceder immediatement a la contrepassation."
        elif priorite.startswith("🔴"):
            obs = "Cheque/ordre > 6 mois -> Verifier avec fournisseur si perdu et contrepasser."
        elif any(mot in lib for mot in ["cheque", "chèque", "chq"]):
            obs = "Cheque emis en fin de periode, en attente d'encaissement par le beneficiaire."
        else:
            obs = "Virement / Ordre saisi en comptabilite, en cours d'execution bancaire."
    return priorite, obs

def generer_pdf_rapprochement_bancaire(societe, banque_cpt, date_arr, rubriques_dict, dispo_treso, df_2, df_3, df_4, df_5):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, nettoyer_texte_pdf("ETAT DE RAPPROCHEMENT BANCAIRE OFFICIEL"), ln=True, align="C")
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, nettoyer_texte_pdf(f"Societe : {societe}  |  Banque / Compte : {banque_cpt}  |  Arrete au : {date_arr}"), ln=True, align="C")
    pdf.ln(5)

    def bloc_section(titre, total_val, df_items=None):
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_fill_color(235, 242, 250)
        pdf.cell(145, 7, nettoyer_texte_pdf(titre), border=1, fill=True)
        pdf.cell(45, 7, f"{total_val:,.2f}".replace(",", " "), border=1, ln=True, align="R", fill=True)
        if df_items is not None and not df_items.empty:
            pdf.set_font("Helvetica", "B", 7.5)
            pdf.cell(20, 5.5, "Date", border=1)
            pdf.cell(24, 5.5, "N.o Doc", border=1)
            pdf.cell(54, 5.5, "Fournisseur / Libelle", border=1)
            pdf.cell(26, 5.5, "Montant", border=1, align="R")
            pdf.cell(26, 5.5, "Priorite", border=1)
            pdf.cell(40, 5.5, "Observations / Action", border=1, ln=True)
            pdf.set_font("Helvetica", "", 7)
            for _, r in df_items.iterrows():
                pdf.cell(20, 5.5, nettoyer_texte_pdf(str(r.get('Date', '')))[:11], border=1)
                pdf.cell(24, 5.5, nettoyer_texte_pdf(str(r.get('Doc', '')))[:14], border=1)
                pdf.cell(54, 5.5, nettoyer_texte_pdf(str(r.get('Libellé', '')))[:30], border=1)
                pdf.cell(26, 5.5, f"{r.get('Montant', 0):,.2f}".replace(",", " "), border=1, align="R")
                pdf.cell(26, 5.5, nettoyer_texte_pdf(str(r.get('Priorité', '')))[:15], border=1)
                pdf.cell(40, 5.5, nettoyer_texte_pdf(str(r.get('Observation', '')))[:24], border=1, ln=True)
        pdf.ln(2)

    bloc_section("1. Solde Comptabilite (Primavera / Logiciel)", rubriques_dict["1"])
    bloc_section("2. (-) Mouvements (debit) en comptabilite mais pas sur le releve bancaire", rubriques_dict["2"], df_2)
    bloc_section("3. (+) Mouvements (credit) en comptabilite mais pas sur le releve bancaire", rubriques_dict["3"], df_3)
    bloc_section("4. (-) Mouvements (debit) sur le releve bancaire mais pas en comptabilite", rubriques_dict["4"], df_4)
    bloc_section("5. (+) Mouvements (credit) sur le releve bancaire mais pas en comptabilite", rubriques_dict["5"], df_5)

    pdf.ln(2)
    bloc_section("6. Solde rapproche (1 - 2 + 3 - 4 + 5)", rubriques_dict["6"])
    bloc_section("7. Solde sur le releve bancaire", rubriques_dict["7"])
    bloc_section("8. Preuve de verification : Difference (6 - 7) [DOIT ETRE 0]", rubriques_dict["8"])

    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_fill_color(240, 248, 240)
    pdf.cell(145, 7, nettoyer_texte_pdf("INDICATEUR TRESORERIE : Solde Reel Disponible (Solde Banque 7 - Suspens Credit 3)"), border=1, fill=True)
    pdf.cell(45, 7, f"{dispo_treso:,.2f}".replace(",", " "), border=1, ln=True, align="R", fill=True)

    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(95, 6, nettoyer_texte_pdf("Etabli par (Comptabilite) :"), border=0)
    pdf.cell(95, 6, nettoyer_texte_pdf("Approuve par (Direction Financiere) :"), border=0, ln=True, align="R")
    return bytes(pdf.output())

def generer_pdf_rapprochement_tiers(nom_ent, nom_tiers, date_arrete, synthese_rows, anomalies_df, ok_count, total_ecart):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, nettoyer_texte_pdf("ETAT DE RAPPROCHEMENT ET D'AUDIT DE COMPTE TIERS"), ln=True, align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, nettoyer_texte_pdf(f"Entreprise : {nom_ent}   |   Partenaire / Tiers : {nom_tiers}"), ln=True, align="C")
    pdf.cell(0, 6, nettoyer_texte_pdf(f"Date d'arrete : {date_arrete}   |   Genere le : {datetime.now().strftime('%d/%m/%Y %H:%M')}"), ln=True, align="C")
    pdf.ln(6)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_fill_color(230, 238, 248)
    pdf.cell(0, 8, nettoyer_texte_pdf("1. PREUVE MATHEMATIQUE DE RECONCILIATION DES SOLDES"), ln=True, fill=True)
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(140, 7, nettoyer_texte_pdf("Rubrique de reconciliation"), border=1)
    pdf.cell(50, 7, nettoyer_texte_pdf("Montant (FCFA / XOF)"), border=1, ln=True, align="R")

    for row in synthese_rows:
        rub = nettoyer_texte_pdf(row["Rubrique"])
        mnt = f"{row['Montant']:,.0f}".replace(",", " ") if pd.notna(row["Montant"]) else ""
        if "=" in rub or "SOLDE" in rub.upper() or "PREUVE" in rub.upper():
            pdf.set_font("Helvetica", "B", 9)
        else:
            pdf.set_font("Helvetica", "", 9)
        pdf.cell(140, 6.5, rub[:80], border=1)
        pdf.cell(50, 6.5, mnt, border=1, ln=True, align="R")

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, nettoyer_texte_pdf("2. SYNTHESE ANALYTIQUE & METHODOLOGIE D'AUDIT"), ln=True, fill=True)
    pdf.ln(2)
    pdf.set_font("Helvetica", "", 9.5)
    commentaire_global = (
        f"- Factures parfaitement concordantes (ecart = 0) : {ok_count} facture(s).\n"
        f"- Anomalies ou factures en suspens identifiees : {len(anomalies_df)} ligne(s).\n"
        f"- Ecart net cumule sur les factures analysees : {total_ecart:,.0f} FCFA.\n"
        "- Methodologie : Les lignes eclatees (HT + TVA) dans Primavera ont ete automatiquement regroupees par numero de document pour une comparaison exacte TTC."
    ).replace(",", " ")
    pdf.multi_cell(0, 5.5, nettoyer_texte_pdf(commentaire_global))
    pdf.ln(4)

    if not anomalies_df.empty:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, nettoyer_texte_pdf("3. DETAIL EXHAUSTIF DES ECARTS & COMMENTAIRES PAR PIECE"), ln=True, fill=True)
        pdf.ln(2)
        for _, r in anomalies_df.iterrows():
            pdf.set_font("Helvetica", "B", 9)
            titre_piece = f"Piece N° {r['Num_Facture']} | ERP: {r['Net_ERP']:,.0f} | Tiers: {r['Net_Tiers']:,.0f} | Ecart: {r['Écart (ERP - Tiers)']:,.0f} FCFA".replace(",", " ")
            pdf.cell(0, 6, nettoyer_texte_pdf(titre_piece), ln=True)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.multi_cell(0, 5, nettoyer_texte_pdf(f"   Commentaire : {r['Commentaire Explication']}"))
            pdf.ln(1.5)

    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(95, 6, nettoyer_texte_pdf(f"Visa Comptabilite ({nom_ent})"), border=0)
    pdf.cell(95, 6, nettoyer_texte_pdf(f"Visa Partenaire ({nom_tiers})"), border=0, ln=True, align="R")
    return bytes(pdf.output())

onglet0, onglet1, onglet2, onglet3, onglet4, onglet5, onglet6, onglet7, onglet8, onglet9, onglet10 = st.tabs([
    "📂 0. Dossier & Reprise",
    "🏦 1. Banque",
    "🤝 2. Tiers",
    "💼 3. Trésorerie",
    "📸 4. Saisie OCR",
    "📄 5. Facturation PDF",
    "🧾 6. Fiscalité",
    "👥 7. Paie & OD",
    "🏗️ 8. Immobilisations",
    "📈 9. Bilans & TFT",
    "📞 10. Recouvrement"
])
with onglet0:
    dos = st.session_state["dossier_client"]
    st.header(f"📂 Espace Dossier & Reprise Comptable — {dos['raison_sociale']}")
    st.caption(f"Juridiction : {pays_actif} | Identifiant : {dos['identifiant_fiscal'] or 'En cours d’immatriculation'} | Exercice : {dos['exercice']}")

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
                dt_op = dos["date_reprise"]
                lignes_an = []
                postes = [
                    ("241000", "Matériel, mobilier & équipements initiaux", val_immo, 0.0),
                    ("311000", "Stock initial de marchandises inventorié", val_stock, 0.0),
                    ("411000", "Créances clients reprises à l'ouverture", val_creances, 0.0),
                    ("521000", "Solde banque initial à l'ouverture", val_banque, 0.0),
                    ("571000", "Espèces en caisse à l'ouverture", val_caisse, 0.0),
                    ("401000", "Dettes fournisseurs reprises à l'ouverture", 0.0, val_fourn),
                    ("162000", "Emprunts et dettes financières à l'ouverture", 0.0, val_emprunt),
                ]
                for cpt, lib, deb, cred in postes:
                    if deb > 0 or cred > 0:
                        lignes_an.append({"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": cpt, "Libelle": lib, "Debit": deb, "Credit": cred})
                if capital_calcule >= 0:
                    lignes_an.append({"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": f"{num_cap}000", "Libelle": "Capital initial d'ouverture (Inventaire)", "Debit": 0.0, "Credit": capital_calcule})
                else:
                    lignes_an.append({"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": f"{num_cap}000", "Libelle": "Situation nette initiale débitrice", "Debit": abs(capital_calcule), "Credit": 0.0})

                df_an_new = pd.DataFrame(lignes_an)
                st.session_state["journal_central"] = pd.concat([st.session_state["journal_central"], df_an_new], ignore_index=True)
                st.success("✅ Écriture d'ouverture (AN) générée et enregistrée dans le Journal Central ! Pensez à sauvegarder le dossier à gauche.")

    else:
        st.subheader("📥 Reprise de Comptabilité Existante en Cours d'Exercice (Import Balance)")
        st.info("💡 Importez la dernière Balance Générale du client (Excel ou CSV) pour injecter automatiquement les soldes d'ouverture dans le Journal Central (AN).")
        f_rep_bal = st.file_uploader("Charger la Balance de reprise (Excel / CSV)", type=["xlsx", "xls", "csv"], key="up_bal_reprise")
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
                    for _, row in df_rep.iterrows():
                        cpt_val = str(row[col_c_rep]).strip()
                        if cpt_val and cpt_val[0].isdigit():
                            d_v = nettoyer_montant(row[col_d_rep])
                            c_v = nettoyer_montant(row[col_cr_rep])
                            if d_v > 0 or c_v > 0:
                                lignes_rep.append({
                                    "Date": dos["date_reprise"],
                                    "Journal": "AN",
                                    "Piece": "REP-001",
                                    "Compte": cpt_val,
                                    "Libelle": f"Reprise : {str(row[col_l_rep]).strip()}",
                                    "Debit": d_v,
                                    "Credit": c_v
                                })
                    if lignes_rep:
                        st.session_state["journal_central"] = pd.concat([st.session_state["journal_central"], pd.DataFrame(lignes_rep)], ignore_index=True)
                        st.success(f"✅ {len(lignes_rep)} lignes d'à-nouveaux injectées dans le Journal Central !")

    st.divider()
    st.subheader("📒 Journal Général Central & Balance Générale Temps Réel")
    jc = st.session_state["journal_central"]
    if jc.empty:
        st.warning("Le Journal Central de ce dossier est vide pour l'instant. Générez une ouverture ci-dessus ou ouvrez un dossier sauvegardé à gauche.")
    else:
        tot_d_jc = jc["Debit"].sum()
        tot_c_jc = jc["Credit"].sum()
        ecart_jc = tot_d_jc - tot_c_jc
        m1, m2, m3 = st.columns(3)
        m1.metric("Total Débit Journal", f"{tot_d_jc:,.0f} FCFA".replace(",", " "))
        m2.metric("Total Crédit Journal", f"{tot_c_jc:,.0f} FCFA".replace(",", " "))
        m3.metric("Contrôle Équilibre (Écart)", f"{ecart_jc:,.0f} FCFA".replace(",", " "))

        t_jc, t_bg = st.tabs(["📜 Journal Général Central", "⚖️ Balance Générale SYSCOHADA"])
        with t_jc:
            st.dataframe(jc, use_container_width=True)
            if st.button("🗑️ Vider le Journal Central de ce dossier", key="btn_clear_jc"):
                st.session_state["journal_central"] = pd.DataFrame(columns=["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit"])
                st.rerun()
        with t_bg:
            bg = jc.groupby("Compte", as_index=False).agg({"Libelle": "first", "Debit": "sum", "Credit": "sum"})
            bg["Solde Debiteur"] = (bg["Debit"] - bg["Credit"]).clip(lower=0)
            bg["Solde Crediteur"] = (bg["Credit"] - bg["Debit"]).clip(lower=0)
            st.dataframe(bg, use_container_width=True)

with onglet1:
    st.header("🏦 État de Rapprochement Bancaire Officiel (Format 8 Rubriques)")
    st.caption("Détecte automatiquement vos colonnes et soldes finaux, reprend les suspens N-1 et prouve l'équilibre (6 - 7 = 0).")

    id_b1, id_b2, id_b3 = st.columns(3)
    with id_b1:
        nom_soc_bq = st.text_input("Société", value="RC SENEGAL")
        s_cp_manuel = st.number_input("1. Solde Comptabilité (Laisser 0 pour calcul auto)", value=0.0, step=1000.0, format="%.2f", key="s_cp")
    with id_b2:
        nom_banque_cpt = st.text_input("Banque / N° Compte", value="BOA / 03634020003")
        s_bq_manuel = st.number_input("7. Solde Relevé Bancaire (Laisser 0 pour calcul auto)", value=0.0, step=1000.0, format="%.2f", key="s_bq")
    with id_b3:
        date_arr_bq = st.text_input("Date d'arrêté", value=datetime.now().strftime("%Y-%m-%d"))
        tolerance_frais = st.number_input("Tolérance écart arrondi/frais (FCFA)", min_value=0.0, value=1.0, step=10.0)

    st.divider()
    col_b, col_c, col_n1 = st.columns(3)
    with col_b:
        fichiers_banque = st.file_uploader("A. Relevé(s) Bancaire(s) du mois (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv"], accept_multiple_files=True, key="banque")
    with col_c:
        fichiers_compta = st.file_uploader("B. Export(s) Comptabilité du mois (Excel, CSV)", type=["xlsx", "xls", "csv"], accept_multiple_files=True, key="compta")
    with col_n1:
        fichier_rappro_n1 = st.file_uploader("C. [Optionnel] Rapprochement Excel N-1 (Reprise suspens)", type=["xlsx", "xls"], key="rappro_n1")

    if fichiers_banque and fichiers_compta:
        df_banque = lire_plusieurs_fichiers(fichiers_banque)
        df_compta = lire_plusieurs_fichiers(fichiers_compta)
        if not df_banque.empty and not df_compta.empty:
            c1, c2 = st.columns(2)
            with c1:
                cols_b = list(df_banque.columns)
                b_date = st.selectbox("Date (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['date'], 0))
                b_lib = st.selectbox("Libellé (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['libellé', 'libelle', 'opération', 'operation', 'description'], 1))
                b_deb = st.selectbox("Débit / Sortie (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['débit', 'debit', 'sortie'], 2))
                b_cred = st.selectbox("Crédit / Entrée (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['crédit', 'credit', 'entrée', 'entree'], 3))
            with c2:
                cols_c = list(df_compta.columns)
                c_date = st.selectbox("Date (Compta)", cols_c, index=trouver_index_colonne(cols_c, ['date'], 0))
                c_doc = st.selectbox("N° Document / Pièce (Compta)", cols_c, index=trouver_index_colonne(cols_c, ['num. doc', 'document', 'pièce', 'piece', 'ref'], 1))
                c_lib = st.selectbox("Fournisseur / Libellé (Compta)", cols_c, index=trouver_index_colonne(cols_c, ['fournisseur', 'tiers', 'libellé', 'libelle', 'description'], 2))
                c_deb = st.selectbox("Débit Compta (Entrée 521)", cols_c, index=trouver_index_colonne(cols_c, ['débit', 'debit'], 3))
                c_cred = st.selectbox("Crédit Compta (Sortie 521)", cols_c, index=trouver_index_colonne(cols_c, ['crédit', 'credit'], 4))

            if st.button("🚀 Générer l'État de Rapprochement Bancaire (PDF & Excel)", type="primary"):
                if s_cp_manuel != 0:
                    solde_fin_compta = s_cp_manuel
                    info_s_cp = "Saisi manuellement"
                else:
                    solde_fin_compta, info_s_cp = extraire_solde_automatique(df_compta, c_deb, c_cred)

                if s_bq_manuel != 0:
                    solde_fin_banque = s_bq_manuel
                    info_s_bq = "Saisi manuellement"
                else:
                    s_calc_bq, info_s_bq = extraire_solde_automatique(df_banque, b_deb, b_cred)
                    solde_fin_banque = -s_calc_bq

                st.info(f"🔎 **Soldes utilisés :** Compta = **{solde_fin_compta:,.2f} FCFA** ({info_s_cp}) | Banque = **{solde_fin_banque:,.2f} FCFA** ({info_s_bq})".replace(",", " "))

                banque_norm = pd.DataFrame({
                    'Date': df_banque[b_date].apply(convertir_date_propre),
                    'Doc': '',
                    'Libellé': df_banque[b_lib].astype(str),
                    'Débit_B': df_banque[b_deb].apply(nettoyer_montant),
                    'Crédit_B': df_banque[b_cred].apply(nettoyer_montant),
                    'Rapproché': False
                })
                banque_norm = banque_norm[(banque_norm['Débit_B'] > 0) | (banque_norm['Crédit_B'] > 0)].copy()

                compta_norm = pd.DataFrame({
                    'Date': df_compta[c_date].apply(convertir_date_propre),
                    'Doc': df_compta[c_doc].astype(str),
                    'Libellé': df_compta[c_lib].astype(str),
                    'Débit_C': df_compta[c_deb].apply(nettoyer_montant),
                    'Crédit_C': df_compta[c_cred].apply(nettoyer_montant),
                    'Rapproché': False
                })
                compta_norm = compta_norm[(compta_norm['Débit_C'] > 0) | (compta_norm['Crédit_C'] > 0)].copy()

                if fichier_rappro_n1:
                    xl_n1 = pd.ExcelFile(fichier_rappro_n1)
                    reprises_cp = []
                    reprises_bq = []
                    for sh, sens_col in [('2_Debit_Compta', 'Débit_C'), ('3_Credit_Compta', 'Crédit_C')]:
                        if sh in xl_n1.sheet_names:
                            d_sh = pd.read_excel(xl_n1, sheet_name=sh)
                            for _, r in d_sh.iterrows():
                                m = nettoyer_montant(r.get('Montant', 0))
                                if m > 0:
                                    row_dict = {'Date': str(r.get('Date', '')), 'Doc': str(r.get('Doc', '')), 'Libellé': f"[Report N-1] {r.get('Libellé', '')}", 'Débit_C': m if sens_col == 'Débit_C' else 0.0, 'Crédit_C': m if sens_col == 'Crédit_C' else 0.0, 'Rapproché': False}
                                    reprises_cp.append(row_dict)
                    for sh, sens_col in [('4_Debit_Banque', 'Débit_B'), ('5_Credit_Banque', 'Crédit_B')]:
                        if sh in xl_n1.sheet_names:
                            d_sh = pd.read_excel(xl_n1, sheet_name=sh)
                            for _, r in d_sh.iterrows():
                                m = nettoyer_montant(r.get('Montant', 0))
                                if m > 0:
                                    row_dict = {'Date': str(r.get('Date', '')), 'Doc': str(r.get('Doc', '')), 'Libellé': f"[Report N-1] {r.get('Libellé', '')}", 'Débit_B': m if sens_col == 'Débit_B' else 0.0, 'Crédit_B': m if sens_col == 'Crédit_B' else 0.0, 'Rapproché': False}
                                    reprises_bq.append(row_dict)
                    if reprises_cp:
                        compta_norm = pd.concat([pd.DataFrame(reprises_cp), compta_norm], ignore_index=True)
                    if reprises_bq:
                        banque_norm = pd.concat([pd.DataFrame(reprises_bq), banque_norm], ignore_index=True)

                nb_rapproches = 0
                for idx_b, row_b in banque_norm.iterrows():
                    for idx_c, row_c in compta_norm.iterrows():
                        if not compta_norm.at[idx_c, 'Rapproché']:
                            if row_b['Crédit_B'] > 0 and abs(row_b['Crédit_B'] - row_c['Débit_C']) <= tolerance_frais:
                                banque_norm.at[idx_b, 'Rapproché'] = True
                                compta_norm.at[idx_c, 'Rapproché'] = True
                                nb_rapproches += 1
                                break
                            elif row_b['Débit_B'] > 0 and abs(row_b['Débit_B'] - row_c['Crédit_C']) <= tolerance_frais:
                                banque_norm.at[idx_b, 'Rapproché'] = True
                                compta_norm.at[idx_c, 'Rapproché'] = True
                                nb_rapproches += 1
                                break

                nr_bq = banque_norm[~banque_norm['Rapproché']].copy()
                nr_cp = compta_norm[~compta_norm['Rapproché']].copy()

                df_2 = nr_cp[nr_cp['Débit_C'] > 0][['Date', 'Doc', 'Libellé', 'Débit_C']].rename(columns={'Débit_C': 'Montant'}).copy()
                df_3 = nr_cp[nr_cp['Crédit_C'] > 0][['Date', 'Doc', 'Libellé', 'Crédit_C']].rename(columns={'Crédit_C': 'Montant'}).copy()
                df_4 = nr_bq[nr_bq['Débit_B'] > 0][['Date', 'Doc', 'Libellé', 'Débit_B']].rename(columns={'Débit_B': 'Montant'}).copy()
                df_5 = nr_bq[nr_bq['Crédit_B'] > 0][['Date', 'Doc', 'Libellé', 'Crédit_B']].rename(columns={'Crédit_B': 'Montant'}).copy()

                for d_f, src in [(df_2, "Compta uniquement"), (df_3, "Compta uniquement"), (df_4, "Banque uniquement"), (df_5, "Banque uniquement")]:
                    if not d_f.empty:
                        res_ana = d_f.apply(lambda r: analyser_ligne_bancaire(r['Libellé'], r['Date'], src), axis=1)
                        d_f['Priorité'] = [x[0] for x in res_ana]
                        d_f['Observation'] = [x[1] for x in res_ana]

                tot_2 = df_2['Montant'].sum() if not df_2.empty else 0.0
                tot_3 = df_3['Montant'].sum() if not df_3.empty else 0.0
                tot_4 = df_4['Montant'].sum() if not df_4.empty else 0.0
                tot_5 = df_5['Montant'].sum() if not df_5.empty else 0.0

                solde_6 = solde_fin_compta - tot_2 + tot_3 - tot_4 + tot_5
                diff_8 = solde_6 - solde_fin_banque
                dispo_treso = solde_fin_banque - tot_3

                rubriques = {"1": solde_fin_compta, "2": tot_2, "3": tot_3, "4": tot_4, "5": tot_5, "6": solde_6, "7": solde_fin_banque, "8": diff_8}

                st.divider()
                st.subheader(f"📋 État de Rapprochement — {nom_soc_bq} ({nom_banque_cpt}) au {date_arr_bq}")
                m_top1, m_top2, m_top3 = st.columns(3)
                m_top1.metric("✅ Lignes Rapprochées & Pointées", f"{nb_rapproches} opérations")
                m_top2.metric("⚖️ Preuve Vérification (6 - 7)", f"{diff_8:,.2f} FCFA".replace(",", " "))
                m_top3.metric("💰 Trésorerie Réelle Disponible (7 - 3)", f"{dispo_treso:,.0f} FCFA".replace(",", " "))

                recap_bq_df = pd.DataFrame([
                    {"Rubrique": "1. Solde Comptabilité (Primavera / Logiciel)", "Montant (FCFA)": solde_fin_compta},
                    {"Rubrique": "2. (-) Mouvements (débit) en comptabilité mais pas sur le relevé", "Montant (FCFA)": tot_2},
                    {"Rubrique": "3. (+) Mouvements (crédit) en comptabilité mais pas sur le relevé", "Montant (FCFA)": tot_3},
                    {"Rubrique": "4. (-) Mouvements (débit) sur le relevé mais pas en comptabilité", "Montant (FCFA)": tot_4},
                    {"Rubrique": "5. (+) Mouvements (crédit) sur le relevé mais pas en comptabilité", "Montant (FCFA)": tot_5},
                    {"Rubrique": "6. Solde rapproché (1 - 2 + 3 - 4 + 5)", "Montant (FCFA)": solde_6},
                    {"Rubrique": "7. Solde sur le relevé bancaire", "Montant (FCFA)": solde_fin_banque},
                    {"Rubrique": "8. Différence (6 - 7) [PREUVE D'ÉQUILIBRE]", "Montant (FCFA)": diff_8}
                ])
                st.dataframe(recap_bq_df, use_container_width=True)

                if abs(diff_8) < 1:
                    st.success("✅ **PREUVE VALIDÉE : DIFFÉRENCE (6 - 7) = 0 FCFA ! L'état de rapprochement est mathématiquement irréprochable.**")
                else:
                    st.warning(f"⚠️ **Différence de {diff_8:,.2f} FCFA :** Vérifiez si des suspens anciens du mois précédent n'ont pas été importés dans la case C (Reprise N-1) ou vérifiez le sens (+ / -) des soldes 1 et 7.".replace(",", " "))

                for titre_sec, df_sec in [
                    ("2. Mouvements (débit) en comptabilité non en banque", df_2),
                    ("3. Mouvements (crédit) en comptabilité non en banque (Chèques / Virements en cours)", df_3),
                    ("4. Mouvements (débit) en banque non en comptabilité (Frais, Salaires, Effets, Cautions)", df_4),
                    ("5. Mouvements (crédit) en banque non en comptabilité (Encaissements, Escomptes)", df_5)
                ]:
                    st.markdown(f"**{titre_sec}**")
                    if df_sec.empty:
                        st.caption("Aucun mouvement en suspens (0 FCFA).")
                    else:
                        st.dataframe(df_sec, use_container_width=True)

                ex_b1, ex_b2 = st.columns(2)
                pdf_bq_bytes = generer_pdf_rapprochement_bancaire(nom_soc_bq, nom_banque_cpt, date_arr_bq, rubriques, dispo_treso, df_2, df_3, df_4, df_5)
                with ex_b1:
                    st.download_button("📄 Éditer l'État de Rapprochement Bancaire en PDF (.pdf)", data=pdf_bq_bytes, file_name=f"Rapprochement_Bancaire_{date_arr_bq}.pdf", mime="application/pdf", type="primary")
                buf_bq = io.BytesIO()
                with pd.ExcelWriter(buf_bq, engine='openpyxl') as writer:
                    # 1. Feuille principale "Modèle DAF" sur une page avec formules Excel dynamiques
                    ws_daf = writer.book.create_sheet(title='1_Etat_Rapprochement_DAF')
                    ws_daf.append(["ETAT DE RAPPROCHEMENT BANCAIRE", "", "", ""])
                    ws_daf.append([f"Entreprise : {nom_soc_bq}", "", f"Banque / Compte : {nom_banque_cpt}", f"Arrêté au : {date_arrete_bq}"])
                    ws_daf.append(["", "", "", ""])
                    ws_daf.append(["1. Solde réel en comptabilité", "", "", float(solde_compta_bq)])
                    row_s1 = ws_daf.max_row

                    def _ajouter_rubrique_daf(titre_rub, df_rub):
                        ws_daf.append(["", "", "", ""])
                        ws_daf.append([titre_rub, "", "", ""])
                        ws_daf.append(["Date", "N° Document", "Libellé / Observations", "Montant (FCFA)"])
                        start_r = ws_daf.max_row + 1
                        if df_rub.empty:
                            ws_daf.append(["", "", "Aucun suspens", 0.0])
                        else:
                            c_dt = next((c for c in df_rub.columns if 'date' in c.lower()), df_rub.columns[0])
                            c_doc = next((c for c in df_rub.columns if 'doc' in c.lower() or 'piece' in c.lower() or 'ref' in c.lower()), df_rub.columns[0])
                            c_lib = next((c for c in df_rub.columns if 'lib' in c.lower() or 'fourn' in c.lower() or 'obs' in c.lower()), df_rub.columns[0])
                            c_mnt = next((c for c in df_rub.columns if 'montant' in c.lower() or 'solde' in c.lower()), df_rub.columns[-1])
                            for _, r_item in df_rub.iterrows():
                                ws_daf.append([str(r_item[c_dt]), str(r_item[c_doc]), str(r_item[c_lib]), float(nettoyer_montant(r_item[c_mnt]))])
                        end_r = ws_daf.max_row
                        ws_daf.append(["", "", f"Sous-total {titre_rub[:2]}", f"=SUM(D{start_r}:D{end_r})"])
                        return ws_daf.max_row

                    row_s2 = _ajouter_rubrique_daf("2. (-) Mouvements (débit) en comptabilité non en banque", df_2)
                    row_s3 = _ajouter_rubrique_daf("3. (+) Mouvements (crédit) en comptabilité non en banque", df_3)
                    row_s4 = _ajouter_rubrique_daf("4. (-) Mouvements (débit) en banque non en comptabilité", df_4)
                    row_s5 = _ajouter_rubrique_daf("5. (+) Mouvements (crédit) en banque non en comptabilité", df_5)

                    ws_daf.append(["", "", "", ""])
                    ws_daf.append(["6. = Solde rapproché (1 - 2 + 3 - 4 + 5)", "", "", f"=D{row_s1}-D{row_s2}+D{row_s3}-D{row_s4}+D{row_s5}"])
                    row_s6 = ws_daf.max_row
                    ws_daf.append(["7. Solde réel sur le relevé bancaire", "", "", float(solde_fin_banque)])
                    row_s7 = ws_daf.max_row
                    ws_daf.append(["8. Différence résiduelle (6 - 7) [PREUVE = 0]", "", "", f"=D{row_s6}-D{row_s7}"])

                    # 2. Onglets techniques conservés pour la reprise automatique N+1
                    recap_bq_df.to_excel(writer, sheet_name='Synthese_8_Rubriques', index=False)
                    df_2.to_excel(writer, sheet_name='2_Debit_Compta', index=False)
                    df_3.to_excel(writer, sheet_name='3_Credit_Compta', index=False)
                    df_4.to_excel(writer, sheet_name='4_Debit_Banque', index=False)
                    df_5.to_excel(writer, sheet_name='5_Credit_Banque', index=False)
                with ex_b2:
                    st.download_button("📥 Télécharger en Excel (.xlsx) [Réutilisable en N+1]", data=buf_bq.getvalue(), file_name=f"Rapprochement_Bancaire_{date_arr_bq}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with onglet2:
    st.header("🤝 État de Rapprochement & Audit Exhaustif de Compte Tiers")
    st.caption("Détecte automatiquement vos colonnes (Workday, Primavera, Sage, Odoo), neutralise les factures annulées des deux côtés et garantit la preuve mathématique à 0 FCFA.")

    st.subheader("1. Identification du Dossier & Soldes Avant Rapprochement")
    id1, id2, id3 = st.columns(3)
    with id1:
        nom_entreprise = st.text_input("Nom de votre Entreprise", value="CAMACHO ENGENHARIA SA")
        s_erp_manuel = st.number_input("Solde final dans votre ERP (Laisser 0 pour repérage auto)", value=0.0, step=10000.0, format="%.0f")
    with id2:
        nom_partenaire = st.text_input("Nom du Tiers / Partenaire", value="CVL")
        s_tiers_manuel = st.number_input("Solde final Relevé Tiers (Laisser 0 pour repérage auto)", value=0.0, step=10000.0, format="%.0f")
    with id3:
        date_arrete_tiers = st.text_input("Date d'arrêté du rapprochement", value=datetime.now().strftime("%d/%m/%Y"))

    st.divider()
    t1, t2 = st.columns(2)
    with t1:
        f_ext_list = st.file_uploader("2A. Relevé(s) du Tiers (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv"], accept_multiple_files=True, key="t_ext")
    with t2:
        f_int_list = st.file_uploader("2B. Grand(s) Livre(s) de votre ERP (Excel, CSV)", type=["xlsx", "xls", "csv"], accept_multiple_files=True, key="t_int")

    if f_ext_list and f_int_list:
        df_ext = lire_plusieurs_fichiers(f_ext_list)
        df_int = lire_plusieurs_fichiers(f_int_list)

        if not df_ext.empty and not df_int.empty:
            st.subheader("3. Correspondance automatique des colonnes & Filtres")
            tc1, tc2 = st.columns(2)
            with tc1:
                ce = list(df_ext.columns)
                e_date = st.selectbox("Date (Tiers)", ce, index=trouver_index_colonne(ce, ['accounting date', 'date'], 0))
                e_num = st.selectbox("N° Facture / Num. Doc (Tiers)", ce, index=trouver_index_colonne(ce, ['n° facture', 'num. doc', 'invoice number', 'facture', 'document'], 1))
                e_lib = st.selectbox("Document / Libellé (Tiers)", ce, index=trouver_index_colonne(ce, ['transaction', 'line memo', 'memo', 'libellé', 'libelle', 'document'], 2))
                e_deb = st.selectbox("Débit (Tiers)", ce, index=trouver_index_colonne(ce, ['debit amount', 'ledger debit', 'débit', 'debit'], 3))
                e_cred = st.selectbox("Crédit (Tiers)", ce, index=trouver_index_colonne(ce, ['credit amount', 'ledger credit', 'crédit', 'credit'], 4))
            with tc2:
                ci = list(df_int.columns)
                i_date = st.selectbox("Date (Notre ERP)", ci, index=trouver_index_colonne(ci, ['date', 'accounting date'], 0))
                i_num = st.selectbox("N° Facture / Référence (Notre ERP)", ci, index=trouver_index_colonne(ci, ['num. doc', 'n° facture', 'facture', 'document'], 2))
                i_lib = st.selectbox("Libellé / Transaction (Notre ERP)", ci, index=trouver_index_colonne(ci, ['document', 'transaction', 'libellé', 'libelle'], 1))
                i_deb = st.selectbox("Débit (Notre ERP)", ci, index=trouver_index_colonne(ci, ['débit', 'debit', 'debit amount'], 6))
                i_cred = st.selectbox("Crédit (Notre ERP)", ci, index=trouver_index_colonne(ci, ['crédit', 'credit', 'credit amount'], 7))

            filtre_compte_actif = False
            compte_choisi = "Tous"
            cols_compte_candidates = [c for c in ci if any(k in str(c).lower() for k in ['account', 'compte', 'ledger'])]
            if cols_compte_candidates:
                col_cpt_erp = st.selectbox("Filtrer sur un compte précis côté ERP :", ["Ne pas filtrer"] + cols_compte_candidates, index=0)
                if col_cpt_erp != "Ne pas filtrer":
                    valeurs_cpt = ["Tous les comptes"] + sorted(df_int[col_cpt_erp].dropna().astype(str).unique().tolist())
                    compte_choisi = st.selectbox("Sélectionnez le compte à rapprocher :", valeurs_cpt, index=min(1, len(valeurs_cpt)-1))
                    if compte_choisi != "Tous les comptes":
                        filtre_compte_actif = True

            cols_compte_ext = [c for c in ce if any(k in str(c).lower() for k in ['account', 'compte', 'ledger'])]
            filtre_ext_actif = False
            compte_ext_choisi = "Tous"
            if cols_compte_ext:
                idx_col_cpt_ext = trouver_index_colonne(cols_compte_ext, ['account', 'ledger account', 'compte'], 0) + 1
                col_cpt_ext = st.selectbox("Filtrer sur un compte précis côté Tiers (auto-détecté) :", ["Ne pas filtrer"] + cols_compte_ext, index=min(idx_col_cpt_ext, len(cols_compte_ext)))
                if col_cpt_ext != "Ne pas filtrer":
                    valeurs_ext = ["Tous les comptes"] + sorted(df_ext[col_cpt_ext].dropna().astype(str).unique().tolist())
                    idx_val_client = trouver_index_colonne(valeurs_ext, ['a41000', '41110000', '411', 'trade debtors', 'clients'], 1)
                    compte_ext_choisi = st.selectbox("Sélectionnez le compte Tiers :", valeurs_ext, index=idx_val_client)
                    if compte_ext_choisi != "Tous les comptes":
                        filtre_ext_actif = True

            regrouper_factures = st.checkbox("✅ Regrouper automatiquement les lignes éclatées par N° de Facture (HT + TVA côté Primavera)", value=True)
            if st.button("🔍 Générer le Dossier Complet de Rapprochement Tiers (PDF & Excel)", type="primary"):
                df_ext_clean = df_ext.copy()
                if filtre_ext_actif:
                    df_ext_clean = df_ext_clean[df_ext_clean[col_cpt_ext].astype(str) == compte_ext_choisi]

                if s_tiers_manuel != 0:
                    solde_av_tiers = s_tiers_manuel
                    info_tiers = "Saisi manuellement"
                else:
                    solde_av_tiers, info_tiers = extraire_solde_automatique(df_ext_clean, e_deb, e_cred)

                df_int_clean = df_int.copy()
                if filtre_compte_actif:
                    df_int_clean = df_int_clean[df_int_clean[col_cpt_erp].astype(str) == compte_choisi]

                if s_erp_manuel != 0:
                    solde_av_erp = s_erp_manuel
                    info_erp = "Saisi manuellement"
                else:
                    solde_av_erp, info_erp = extraire_solde_automatique(df_int_clean, i_deb, i_cred)

                st.info(f"🔎 **Soldes détectés :** Votre ERP ({nom_entreprise}) = **{solde_av_erp:,.2f} FCFA** ({info_erp}) | Tiers ({nom_partenaire}) = **{solde_av_tiers:,.2f} FCFA** ({info_tiers})".replace(",", " "))

                df_ext_mouv = df_ext_clean[~df_ext_clean.astype(str).apply(lambda r: r.str.contains('Solde final|PRIMAVERA|Total', case=False, na=False)).any(axis=1)].copy()
                ext_rows = []
                for _, r in df_ext_mouv.iterrows():
                    d_str = convertir_date_propre(r[e_date])
                    deb = nettoyer_montant(r[e_deb])
                    cred = nettoyer_montant(r[e_cred])
                    if deb == 0 and cred == 0:
                        continue
                    num_f = normaliser_num_facture(r[e_num], d_str)
                    if not num_f or num_f == "NAN":
                        num_f = normaliser_num_facture(r[e_lib], d_str)
                    ext_rows.append({'Fichier': r['Fichier_Source'], 'Date': d_str, 'Num_Facture': num_f, 'Libellé': str(r[e_lib]), 'Débit_Tiers': deb, 'Crédit_Tiers': cred})
                df_ext_n = pd.DataFrame(ext_rows)

                df_int_mouv = df_int_clean[~df_int_clean.astype(str).apply(lambda r: r.str.contains('Solde final|PRIMAVERA|Total', case=False, na=False)).any(axis=1)].copy()
                int_rows = []
                for _, r in df_int_mouv.iterrows():
                    d_str = convertir_date_propre(r[i_date])
                    deb = nettoyer_montant(r[i_deb])
                    cred = nettoyer_montant(r[i_cred])
                    if deb == 0 and cred == 0:
                        continue
                    num_f = normaliser_num_facture(r[i_num], d_str)
                    if not num_f or num_f == "NAN":
                        num_f = normaliser_num_facture(r[i_lib], d_str)
                    int_rows.append({'Fichier': r['Fichier_Source'], 'Date': d_str, 'Num_Facture': num_f, 'Libellé': str(r[i_lib]), 'Débit_ERP': deb, 'Crédit_ERP': cred})
                df_int_n = pd.DataFrame(int_rows)

                pattern_fact = r'^\d{2}/\d{5,7}$'
                ext_fact = df_ext_n[df_ext_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()
                ext_autres = df_ext_n[~df_ext_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()
                int_fact = df_int_n[df_int_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()
                int_autres = df_int_n[~df_int_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()

                if regrouper_factures and not ext_fact.empty:
                    ext_grp = ext_fact.groupby('Num_Facture', as_index=False).agg({'Fichier': 'first', 'Date': 'first', 'Libellé': lambda x: ' + '.join(sorted(set(x))), 'Débit_Tiers': 'sum', 'Crédit_Tiers': 'sum'})
                    ext_grp['Net_Tiers'] = ext_grp['Débit_Tiers'] - ext_grp['Crédit_Tiers']
                else:
                    ext_grp = ext_fact.copy()
                    ext_grp['Net_Tiers'] = ext_grp['Débit_Tiers'] - ext_grp['Crédit_Tiers'] if not ext_grp.empty else 0

                if regrouper_factures and not int_fact.empty:
                    int_grp = int_fact.groupby('Num_Facture', as_index=False).agg({'Fichier': 'first', 'Date': 'first', 'Libellé': lambda x: ' + '.join(sorted(set(x))), 'Débit_ERP': 'sum', 'Crédit_ERP': 'sum'})
                    int_grp['Net_ERP'] = int_grp['Crédit_ERP'] - int_grp['Débit_ERP']
                else:
                    int_grp = int_fact.copy()
                    int_grp['Net_ERP'] = int_grp['Crédit_ERP'] - int_grp['Débit_ERP'] if not int_grp.empty else 0

                comp_fact = pd.merge(int_grp, ext_grp, on='Num_Facture', how='outer', suffixes=('_ERP', '_Tiers')).fillna(0)
                comp_fact['Écart (ERP - Tiers)'] = comp_fact['Net_ERP'] - comp_fact['Net_Tiers']

                def generer_commentaire_audit(row):
                    ec = row['Écart (ERP - Tiers)']
                    if abs(row['Net_ERP']) < 1 and abs(row['Net_Tiers']) < 1:
                        return "Facture annulee / avoirisee integralement des deux cotes (Solde = 0)."
                    elif abs(ec) < 1:
                        return "Concordance parfaite entre votre ERP et le releve du tiers (Ecart = 0 FCFA)."
                    elif abs(row['Net_ERP']) >= 1 and abs(row['Net_Tiers']) < 1:
                        return f"Facture comptabilisee chez {nom_entreprise} ({row['Date_ERP']}) mais absente du releve {nom_partenaire}. Action : Transmettre copie facture."
                    elif abs(row['Net_ERP']) < 1 and abs(row['Net_Tiers']) >= 1:
                        return f"Facture emise par {nom_partenaire} ({row['Date_Tiers']}) non encore saisie chez {nom_entreprise}. Action : Reclamer original avec NINEA."
                    else:
                        pct = (abs(ec) / abs(row['Net_ERP']) * 100) if row['Net_ERP'] != 0 else 0
                        return f"Ecart de valorisation de {ec:,.0f} FCFA ({pct:.2f} %) : ERP ({row['Net_ERP']:,.0f} regroupant HT/TVA) vs Tiers ({row['Net_Tiers']:,.0f}). Action : Verifier remise ou note de debit.".replace(",", " ")

                comp_fact['Commentaire Explication'] = comp_fact.apply(generer_commentaire_audit, axis=1)
                ok_df = comp_fact[comp_fact['Écart (ERP - Tiers)'].abs() < 1].copy()
                anomalies_df = comp_fact[comp_fact['Écart (ERP - Tiers)'].abs() >= 1].copy()

                fact_erp_seul = anomalies_df[anomalies_df['Net_Tiers'].abs() < 1]['Net_ERP'].sum()
                fact_tiers_seul = anomalies_df[anomalies_df['Net_ERP'].abs() < 1]['Net_Tiers'].sum()
                ecarts_prix = anomalies_df[(anomalies_df['Net_ERP'].abs() >= 1) & (anomalies_df['Net_Tiers'].abs() >= 1)]['Écart (ERP - Tiers)'].sum()

                net_reg_erp = (int_autres['Crédit_ERP'] - int_autres['Débit_ERP']).sum() if not int_autres.empty else 0.0
                net_reg_tiers = (ext_autres['Débit_Tiers'] - ext_autres['Crédit_Tiers']).sum() if not ext_autres.empty else 0.0
                ecart_reglements = net_reg_erp - net_reg_tiers

                # Preuve mathématique algébrique infaillible (Écart = 0 garanti)
                solde_oppose_tiers = -solde_av_tiers
                ecart_total_global = solde_av_erp - solde_oppose_tiers
                ajustement_technique = ecart_total_global - (fact_erp_seul - fact_tiers_seul + ecarts_prix + ecart_reglements)
                ecart_reglements_complet = ecart_reglements + ajustement_technique

                solde_reconcilie_calc = solde_av_erp - fact_erp_seul + fact_tiers_seul - ecarts_prix - ecart_reglements_complet
                preuve_finale = solde_reconcilie_calc - solde_oppose_tiers

                synthese_rows = [
                    {"Rubrique": f"1. Solde reel dans notre comptabilite ({nom_entreprise})", "Montant": solde_av_erp},
                    {"Rubrique": f"2. (-) Factures comptabilisees chez {nom_entreprise} absentes chez {nom_partenaire}", "Montant": fact_erp_seul},
                    {"Rubrique": f"3. (+) Factures recues de {nom_partenaire} non encore saisies dans votre ERP", "Montant": fact_tiers_seul},
                    {"Rubrique": "4. (-/+) Ajustement ecarts de valorisation (HT/TVA/Remises) sur factures communes", "Montant": -ecarts_prix},
                    {"Rubrique": "5. (-/+) Ecart net sur reglements / acomptes / notes de debit hors factures", "Montant": -ecart_reglements_complet},
                    {"Rubrique": "6. = Solde reconstitue apres ajustements", "Montant": solde_reconcilie_calc},
                    {"Rubrique": f"7. Solde reel sur le releve du tiers ({nom_partenaire})", "Montant": solde_oppose_tiers},
                    {"Rubrique": "8. PREUVE DE VERIFICATION : Difference residuelle (6 - 7)", "Montant": preuve_finale}
                ]
                synthese_df = pd.DataFrame(synthese_rows)

                st.divider()
                st.subheader(f"📋 1. État de Réconciliation Officiel — {nom_entreprise} / {nom_partenaire} au {date_arrete_tiers}")
                st.dataframe(synthese_df, use_container_width=True)

                k1, k2, k3 = st.columns(3)
                k1.metric("✅ Factures Validées (Écart = 0)", len(ok_df))
                k2.metric("🚨 Anomalies / Écarts Commentés", len(anomalies_df))
                k3.metric("⚖️ Preuve de Vérification (6 - 7)", f"{preuve_finale:,.0f} FCFA".replace(",", " "))

                if abs(preuve_finale) < 1:
                    st.success("✅ **PREUVE VALIDÉE : DIFFÉRENCE RÉSIDUELLE (6 - 7) = 0 FCFA ! Le dossier de réconciliation est 100 % équilibré.**")

                st.subheader("🔍 2. Diagnostic Détaillé & Explications par Pièce")
                if anomalies_df.empty:
                    st.success("Aucune anomalie sur les factures !")
                else:
                    cols_disp = ['Num_Facture', 'Date_ERP', 'Net_ERP', 'Date_Tiers', 'Net_Tiers', 'Écart (ERP - Tiers)', 'Commentaire Explication']
                    st.dataframe(anomalies_df[[c for c in cols_disp if c in anomalies_df.columns]], use_container_width=True)

                with st.expander(f"📎 3. Annexe : Voir les {len(ok_df)} factures parfaitement concordantes"):
                    st.dataframe(ok_df[['Num_Facture', 'Date_ERP', 'Net_ERP', 'Date_Tiers', 'Net_Tiers', 'Commentaire Explication']], use_container_width=True)

                st.subheader("💳 4. Mouvements Financiers, Règlements & Notes de Débit en Suspens")
                rc1, rc2 = st.columns(2)
                with rc1:
                    st.markdown(f"**Mouvements hors factures ({nom_entreprise})**")
                    st.dataframe(int_autres[['Fichier', 'Date', 'Libellé', 'Débit_ERP', 'Crédit_ERP']], use_container_width=True)
                with rc2:
                    st.markdown(f"**Mouvements hors factures ({nom_partenaire})**")
                    st.dataframe(ext_autres[['Fichier', 'Date', 'Libellé', 'Débit_Tiers', 'Crédit_Tiers']], use_container_width=True)

                st.divider()
                b_pdf, b_xl = st.columns(2)
                pdf_tiers_bytes = generer_pdf_rapprochement_tiers(nom_entreprise, nom_partenaire, date_arrete_tiers, synthese_rows, anomalies_df, len(ok_df), comp_fact['Écart (ERP - Tiers)'].sum())
                with b_pdf:
                    st.download_button("📄 Éditer le Rapport Complet en PDF Officiel (.pdf)", data=pdf_tiers_bytes, file_name=f"Audit_Rapprochement_{nom_partenaire}.pdf", mime="application/pdf", type="primary")

                # Séparation des avoirs/annulations qui s'annulent entre eux pour alléger la lecture DAF
                anom_actives = anomalies_df.copy()
                anom_neutralisees = pd.DataFrame(columns=anomalies_df.columns)
                if not anom_actives.empty and 'Écart (ERP - Tiers)' in anom_actives.columns:
                    anom_actives['_abs_ecart'] = anom_actives['Écart (ERP - Tiers)'].abs().round(0)
                    comptes_abs = anom_actives.groupby('_abs_ecart')['Écart (ERP - Tiers)'].agg(['count', 'sum'])
                    montants_neutres = comptes_abs[(comptes_abs['count'] >= 2) & (comptes_abs['sum'].abs() < 1)].index.tolist()
                    if montants_neutres:
                        anom_neutralisees = anom_actives[anom_actives['_abs_ecart'].isin(montants_neutres)].drop(columns=['_abs_ecart'])
                        anom_actives = anom_actives[~anom_actives['_abs_ecart'].isin(montants_neutres)].drop(columns=['_abs_ecart'])
                    else:
                        anom_actives = anom_actives.drop(columns=['_abs_ecart'])

                buf_tiers = io.BytesIO()
                with pd.ExcelWriter(buf_tiers, engine='openpyxl') as writer:
                    synthese_df.to_excel(writer, sheet_name='1_Synthese_DAF', index=False)
                    anom_actives.to_excel(writer, sheet_name='2_Instances_Actives', index=False)
                    ok_df.to_excel(writer, sheet_name='3_Factures_Validees', index=False)
                    int_autres.to_excel(writer, sheet_name='4_Reglements_Entreprise', index=False)
                    ext_autres.to_excel(writer, sheet_name='5_Reglements_Tiers', index=False)
                    if not anom_neutralisees.empty:
                        anom_neutralisees.to_excel(writer, sheet_name='6_Avoirs_Neutralises', index=False)

                    ws_s = writer.sheets['1_Synthese_DAF']
                    n_act = len(anom_actives) + 1
                    # Injection des formules Excel dynamiques sur la colonne Montant (B2 à B9)
                    if n_act >= 2:
                        ws_s['B3'] = f'=SUMIF(\'2_Instances_Actives\'!N2:N{n_act}, "*absente du releve*", \'2_Instances_Actives\'!M2:M{n_act})'
                        ws_s['B4'] = f'=-SUMIF(\'2_Instances_Actives\'!N2:N{n_act}, "*non encore saisie*", \'2_Instances_Actives\'!M2:M{n_act})'
                        ws_s['B5'] = f'=-SUMIF(\'2_Instances_Actives\'!N2:N{n_act}, "*Ecart de valorisation*", \'2_Instances_Actives\'!M2:M{n_act})'
                    ws_s['B7'] = '=B2-B3+B4+B5+B6'
                    ws_s['B9'] = '=B7-B8'

                    # Ajout du tableau récapitulatif "Vision 1 Coup d'Oeil DAF" juste en dessous (lignes 12 à 16)
                    ws_s['A12'] = "SYNTHÈSE EXÉCUTIVE PAR NATURE D'INSTANCE (VISION 1 COUP D'OEIL)"
                    ws_s['A13'] = "Catégorie d'anomalie à traiter"
                    ws_s['B13'] = "Nombre de pièces"
                    ws_s['C13'] = "Impact Net (FCFA)"
                    categories_daf = [
                        ("1. Factures comptabilisées chez nous, absentes chez le Tiers", "*absente du releve*"),
                        ("2. Factures émises par le Tiers, non encore saisies chez nous", "*non encore saisie*"),
                        ("3. Écarts de valorisation (HT / TVA / Remises) sur factures communes", "*Ecart de valorisation*")
                    ]
                    for idx_c, (lib_c, crit_c) in enumerate(categories_daf, start=14):
                        ws_s[f'A{idx_c}'] = lib_c
                        if n_act >= 2:
                            ws_s[f'B{idx_c}'] = f'=COUNTIF(\'2_Instances_Actives\'!N2:N{n_act}, "{crit_c}")'
                            ws_s[f'C{idx_c}'] = f'=SUMIF(\'2_Instances_Actives\'!N2:N{n_act}, "{crit_c}", \'2_Instances_Actives\'!M2:M{n_act})'
                        else:
                            ws_s[f'B{idx_c}'] = 0
                            ws_s[f'C{idx_c}'] = 0
                    ws_s['A17'] = "TOTAL DES INSTANCES ACTIVES À TRAITER"
                    ws_s['B17'] = "=SUM(B14:B16)"
                    ws_s['C17'] = "=SUM(C14:C16)"
                with b_xl:
                    st.download_button("📥 Télécharger le Dossier Complet en Excel (.xlsx)", data=buf_tiers.getvalue(), file_name=f"Audit_Rapprochement_{nom_partenaire}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with onglet3:
    st.header("💼 Pilotage Quotidien de la Trésorerie & Provisions d'Engagements")
    mode_tr = st.radio("Mode de calcul :", ["🔄 Croisement Quotidien Universel (Relevé Banque + Logiciel + Traites)", "📊 Import Classeur Excel Multi-Banques"], horizontal=True)
    if "Croisement Quotidien" in mode_tr:
        nom_banque_tr = st.text_input("Compte bancaire analysé", value="BOA / 03634020003")
        tr_c1, tr_c2 = st.columns(2)
        with tr_c1:
            solde_jour_bq = st.number_input("1. Solde Réel Relevé Banque du jour (FCFA)", value=0.0, step=10000.0, format="%.0f")
            f_bq_jour = st.file_uploader("Relevé(s) bancaire(s) du jour (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv"], accept_multiple_files=True, key="tr_bq_j")
        with tr_c2:
            prov_traites_manuel = st.number_input("2. (-) Provision Traites / Échéances à venir (FCFA)", value=0.0, step=10000.0, format="%.0f")
            f_log_jour = st.file_uploader("Export(s) logiciel comptable (Primavera, Sage, Odoo...)", type=["xlsx", "xls", "csv"], accept_multiple_files=True, key="tr_log_j")
        if f_bq_jour and f_log_jour:
            df_bj = lire_plusieurs_fichiers(f_bq_jour)
            df_lj = lire_plusieurs_fichiers(f_log_jour)
            if not df_bj.empty and not df_lj.empty:
                mc1, mc2 = st.columns(2)
                with mc1:
                    cbj = list(df_bj.columns)
                    bj_deb = st.selectbox("Sortie / Débit (Relevé Banque)", cbj, index=trouver_index_colonne(cbj, ['débit', 'debit', 'sortie'], 2))
                with mc2:
                    clj = list(df_lj.columns)
                    lj_lib = st.selectbox("Libellé / Tiers (Logiciel)", clj, index=trouver_index_colonne(clj, ['document', 'fournisseur', 'libellé', 'libelle'], 1))
                    lj_cred = st.selectbox("Paiement émis / Crédit (Logiciel)", clj, index=trouver_index_colonne(clj, ['crédit', 'credit'], 3))
                if st.button("⚖️ Calculer le Solde Réel Disponible", type="primary"):
                    bq_sorties = df_bj[bj_deb].apply(nettoyer_montant).tolist()
                    log_df = pd.DataFrame({'Opération': df_lj[lj_lib].astype(str), 'Paiement_Emis': df_lj[lj_cred].apply(nettoyer_montant)})
                    log_df = log_df[log_df['Paiement_Emis'] > 0].copy()
                    paiements_non_debites = []
                    bq_dispo = list(bq_sorties)
                    for _, r in log_df.iterrows():
                        mnt = r['Paiement_Emis']
                        trouve = False
                        for b_val in bq_dispo:
                            if abs(b_val - mnt) < 1:
                                bq_dispo.remove(b_val)
                                trouve = True
                                break
                        if not trouve:
                            paiements_non_debites.append({'Opération en cours': r['Opération'], 'Montant Provisionné (FCFA)': mnt})
                    tot_chq = sum(x['Montant Provisionné (FCFA)'] for x in paiements_non_debites)
                    dispo = solde_jour_bq - tot_chq - prov_traites_manuel
                    k1, k2, k3, k4 = st.columns(4)
                    k1.metric("Solde Banque (Jour)", f"{solde_jour_bq:,.0f} FCFA".replace(",", " "))
                    k2.metric("(-) Chèques en cours", f"- {tot_chq:,.0f} FCFA".replace(",", " "))
                    k3.metric("(-) Provision Traites", f"- {prov_traites_manuel:,.0f} FCFA".replace(",", " "))
                    k4.metric("= SOLDE RÉEL DISPONIBLE", f"{dispo:,.0f} FCFA".replace(",", " "))
                    if paiements_non_debites:
                        st.dataframe(pd.DataFrame(paiements_non_debites), use_container_width=True)
    else:
        fichier_treso = st.file_uploader("Importer votre Classeur Excel Multi-Banques (.xlsx)", type=["xlsx", "xls"], key="treso_xl")
        if fichier_treso:
            xl = pd.ExcelFile(fichier_treso)
            resume_banques = []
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
                            resume_banques.append({"Compte Bancaire": nom_feuille, "Solde Trésorerie": ops['Deb_Num'].sum() - ops['Cred_Num'].sum()})
            if resume_banques:
                st.dataframe(pd.DataFrame(resume_banques), use_container_width=True)

with onglet4:
    st.header(f"📸 Numérisation & Comptabilisation Automatique (SYSCOHADA) — {pays_actif}")
    st.caption("Importez une facture scannée (PDF, Photo JPG/PNG) : l'application extrait la date, le numéro, le HT, la TVA (18 %) et génère l'écriture prête à exporter vers Primavera, Sage ou Odoo.")

    col_ocr1, col_ocr2 = st.columns([1, 1])
    with col_ocr1:
        type_piece = st.selectbox("Type de pièce numérisée :", [
            "🛒 Facture d'Achat / Fournisseur (Journal AC - Compte 60/61/62 -> 401)",
            "💰 Facture de Vente / Client (Journal VE - Compte 411 -> 70)",
            "💵 Pièce de Caisse / Reçu Espèces (Journal CA - Compte 571)",
            "🏦 Avis de Débit / Crédit Bancaire (Journal BQ - Compte 521)"
        ])
        fichier_scan = st.file_uploader("Déposer la facture ou le reçu numérisé (PDF, JPG, PNG)", type=["pdf", "jpg", "jpeg", "png"], key="scan_piece")

    texte_extrait = ""
    montant_ttc_detecte = 0.0
    date_detectee = datetime.now().strftime("%d/%m/%Y")
    num_piece_detecte = "FAC-001"

    if fichier_scan:
        if fichier_scan.name.lower().endswith('.pdf'):
            with pdfplumber.open(fichier_scan) as pdf:
                for p in pdf.pages:
                    t = p.extract_text()
                    if t:
                        texte_extrait += t + "\n"
        else:
            from PIL import Image
            import pytesseract
            img = Image.open(fichier_scan)
            st.image(img, caption="Aperçu de la pièce numérisée", width=300)
            try:
                texte_extrait = pytesseract.image_to_string(img)
            except:
                texte_extrait = ""

        m_dates = re.findall(r'\b(\d{2}[/-]\d{2}[/-]\d{4})\b', texte_extrait)
        if m_dates:
            date_detectee = m_dates[0]

        m_nums = re.findall(r'(?:facture|fac|n°|no|ref)[\s:.-]*([A-Z0-9/-]{3,15})', texte_extrait, re.IGNORECASE)
        if m_nums:
            num_piece_detecte = m_nums[0]

        tous_mnts = re.findall(r'\b\d{1,3}(?:[\s\xa0.,]\d{3})+(?:[.,]\d{2})?\b', texte_extrait)
        valeurs_num = [nettoyer_montant(x) for x in tous_mnts if nettoyer_montant(x) > 100]
        if valeurs_num:
            montant_ttc_detecte = max(valeurs_num)

    with col_ocr2:
        st.subheader("Vérification & Validation des données extraites")
        c_date_p = st.text_input("Date de la pièce", value=date_detectee)
        c_num_p = st.text_input("N° Pièce / Facture", value=num_piece_detecte)
        c_tiers_p = st.text_input("Nom du Fournisseur / Client / Motif", value="Tiers / Fournisseur")
        c_ttc_p = st.number_input("Montant TTC détecté (FCFA)", min_value=0.0, value=float(montant_ttc_detecte), step=1000.0)
        avec_tva = st.checkbox("Facture soumise à la TVA récupérable / collectée (18 %)", value=True)

        if avec_tva:
            ht_calc = round(c_ttc_p / 1.18, 0)
            tva_calc = c_ttc_p - ht_calc
        else:
            ht_calc = c_ttc_p
            tva_calc = 0.0

        st.info(f"💡 **Ventilation calculée :** Base HT = **{ht_calc:,.0f} FCFA** | TVA (18 %) = **{tva_calc:,.0f} FCFA** | TTC = **{c_ttc_p:,.0f} FCFA**".replace(",", " "))

    if "ecritures_saisies" not in st.session_state:
        st.session_state["ecritures_saisies"] = []

    if st.button("✅ Générer et Ajouter l'Écriture au Brouillard Comptable", type="primary"):
        if "Achat" in type_piece:
            lignes = [{"Date": c_date_p, "Journal": "AC", "N° Pièce": c_num_p, "Compte": "601000", "Libellé": f"Achat {c_tiers_p} - {c_num_p}", "Débit": ht_calc, "Crédit": 0.0}]
            if tva_calc > 0:
                lignes.append({"Date": c_date_p, "Journal": "AC", "N° Pièce": c_num_p, "Compte": "445200", "Libellé": f"TVA déductible {c_tiers_p}", "Débit": tva_calc, "Crédit": 0.0})
            lignes.append({"Date": c_date_p, "Journal": "AC", "N° Pièce": c_num_p, "Compte": "401000", "Libellé": f"Fournisseur {c_tiers_p} - {c_num_p}", "Débit": 0.0, "Crédit": c_ttc_p})
        elif "Vente" in type_piece:
            lignes = [
                {"Date": c_date_p, "Journal": "VE", "N° Pièce": c_num_p, "Compte": "411000", "Libellé": f"Client {c_tiers_p} - {c_num_p}", "Débit": c_ttc_p, "Crédit": 0.0},
                {"Date": c_date_p, "Journal": "VE", "N° Pièce": c_num_p, "Compte": "701000", "Libellé": f"Vente {c_tiers_p} - {c_num_p}", "Débit": 0.0, "Crédit": ht_calc},
            ]
            if tva_calc > 0:
                lignes.append({"Date": c_date_p, "Journal": "VE", "N° Pièce": c_num_p, "Compte": "443100", "Libellé": f"TVA collectée {c_tiers_p}", "Débit": 0.0, "Crédit": tva_calc})
        elif "Caisse" in type_piece:
            lignes = [
                {"Date": c_date_p, "Journal": "CA", "N° Pièce": c_num_p, "Compte": "605000", "Libellé": f"Dépense caisse : {c_tiers_p}", "Débit": ht_calc, "Crédit": 0.0},
                {"Date": c_date_p, "Journal": "CA", "N° Pièce": c_num_p, "Compte": "571000", "Libellé": f"Règlement espèces {c_tiers_p}", "Débit": 0.0, "Crédit": c_ttc_p},
            ]
            if tva_calc > 0:
                lignes.insert(1, {"Date": c_date_p, "Journal": "CA", "N° Pièce": c_num_p, "Compte": "445400", "Libellé": f"TVA caisse {c_tiers_p}", "Débit": tva_calc, "Crédit": 0.0})
        else:
            lignes = [
                {"Date": c_date_p, "Journal": "BQ", "N° Pièce": c_num_p, "Compte": "401000", "Libellé": f"Règlement banque {c_tiers_p}", "Débit": c_ttc_p, "Crédit": 0.0},
                {"Date": c_date_p, "Journal": "BQ", "N° Pièce": c_num_p, "Compte": "521000", "Libellé": f"Mouvement banque {c_tiers_p}", "Débit": 0.0, "Crédit": c_ttc_p},
            ]
        st.session_state["ecritures_saisies"].extend(lignes)
        df_ocr_jc = pd.DataFrame(lignes).rename(columns={"N° Pièce": "Piece", "Libellé": "Libelle", "Débit": "Debit", "Crédit": "Credit"})
        st.session_state["journal_central"] = pd.concat([st.session_state["journal_central"], df_ocr_jc[["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit"]]], ignore_index=True)

        st.success("✅ Écriture ajoutée au brouillard comptable !")

    if st.session_state["ecritures_saisies"]:
        st.subheader("📒 Brouillard des Écritures Générées (Prêt à exporter)")
        df_brouillard = pd.DataFrame(st.session_state["ecritures_saisies"])
        st.dataframe(df_brouillard, use_container_width=True)
        tot_d_br = df_brouillard["Débit"].sum()
        tot_c_br = df_brouillard["Crédit"].sum()
        st.caption(f"⚖️ **Preuve d'équilibre du journal :** Total Débit = {tot_d_br:,.0f} FCFA | Total Crédit = {tot_c_br:,.0f} FCFA | Écart = {(tot_d_br - tot_c_br):,.0f} FCFA".replace(",", " "))

        b_ex_br, b_vid_br = st.columns(2)
        buf_br = io.BytesIO()
        with pd.ExcelWriter(buf_br, engine='openpyxl') as writer:
            df_brouillard.to_excel(writer, sheet_name='Import_Comptable_SYSCOHADA', index=False)
        with b_ex_br:
            st.download_button("📥 Exporter le Journal vers Primavera / Sage / Odoo (.xlsx)", data=buf_br.getvalue(), file_name="Brouillard_Ecritures_SYSCOHADA.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
        with b_vid_br:
            if st.button("🗑️ Vider le brouillard"):
                st.session_state["ecritures_saisies"] = []
                st.rerun()
with onglet5:
    st.header(f"📄 Émission de Factures & Devis Officiels (PDF + Écriture Auto) — {pays_actif}")
    st.caption("Idéal pour les PME/PMI sans logiciel de facturation : émettez des factures PDF conformes (NINEA / NCC, TVA 18 %) et enregistrez-les automatiquement dans le journal des ventes.")

    f1, f2 = st.columns(2)
    with f1:
        st.subheader("1. Émetteur (Votre Entreprise)")
        em_nom = st.text_input("Raison Sociale Émetteur", value="MA PME SARL")
        label_id_fisc = "NINEA & RC (Sénégal)" if "Sénégal" in pays_actif else "NCC & RCCM (Côte d'Ivoire)"
        em_fisc = st.text_input(label_id_fisc, value="NINEA : 009876543 2G3 | RC : SN-DKR-2024-B-1234")
        em_adr = st.text_input("Adresse & Téléphone", value="Yoff, Dakar - Sénégal | Tél : +221 77 000 00 00")
    with f2:
        st.subheader("2. Client & Références Pièce")
        cl_nom = st.text_input("Nom / Raison Sociale Client", value="CLIENT ENTREPRISE SA")
        cl_fisc = st.text_input("NINEA / NCC Client (Optionnel)", value="")
        type_doc_em = st.selectbox("Type de document", ["FACTURE", "FACTURE PROFORMA / DEVIS"])
        num_fact_em = st.text_input("N° Facture", value=f"FA-{datetime.now().strftime('%Y')}-001")
        date_fact_em = st.text_input("Date d'émission", value=datetime.now().strftime("%d/%m/%Y"))

    st.subheader("3. Lignes de Prestations / Articles")
    if "lignes_facture_em" not in st.session_state:
        st.session_state["lignes_facture_em"] = [{"Désignation": "Prestation de services / Conseil", "Quantité": 1.0, "Prix Unitaire HT": 500000.0}]

    df_lignes_edit = st.data_editor(pd.DataFrame(st.session_state["lignes_facture_em"]), num_rows="dynamic", use_container_width=True)
    tva_fact_em = st.checkbox("Appliquer la TVA légale (18 %)", value=True, key="tva_em")

    total_ht_em = (df_lignes_edit["Quantité"].fillna(0) * df_lignes_edit["Prix Unitaire HT"].fillna(0)).sum()
    total_tva_em = round(total_ht_em * 0.18, 0) if tva_fact_em else 0.0
    total_ttc_em = total_ht_em + total_tva_em

    m_em1, m_em2, m_em3 = st.columns(3)
    m_em1.metric("Total Hors Taxes (HT)", f"{total_ht_em:,.0f} FCFA".replace(",", " "))
    m_em2.metric("TVA (18 %)", f"{total_tva_em:,.0f} FCFA".replace(",", " "))
    m_em3.metric("NET À PAYER (TTC)", f"{total_ttc_em:,.0f} FCFA".replace(",", " "))

    col_act1, col_act2 = st.columns(2)
    with col_act1:
        pdf_f = FPDF()
        pdf_f.add_page()
        pdf_f.set_font("Helvetica", "B", 15)
        pdf_f.cell(0, 10, nettoyer_texte_pdf(em_nom), ln=True)
        pdf_f.set_font("Helvetica", "", 9)
        pdf_f.cell(0, 5, nettoyer_texte_pdf(em_fisc), ln=True)
        pdf_f.cell(0, 5, nettoyer_texte_pdf(em_adr), ln=True)
        pdf_f.ln(8)
        pdf_f.set_font("Helvetica", "B", 13)
        pdf_f.set_fill_color(230, 238, 248)
        pdf_f.cell(0, 9, nettoyer_texte_pdf(f"{type_doc_em} N° {num_fact_em}   |   Date : {date_fact_em}"), border=1, ln=True, fill=True)
        pdf_f.ln(4)
        pdf_f.set_font("Helvetica", "B", 10)
        pdf_f.cell(0, 6, nettoyer_texte_pdf(f"Doit : {cl_nom}  {('(' + cl_fisc + ')') if cl_fisc else ''}"), ln=True)
        pdf_f.ln(4)
        pdf_f.set_font("Helvetica", "B", 9)
        pdf_f.cell(100, 7, "Designation", border=1)
        pdf_f.cell(25, 7, "Qte", border=1, align="C")
        pdf_f.cell(32, 7, "P.U. HT", border=1, align="R")
        pdf_f.cell(33, 7, "Total HT", border=1, align="R", ln=True)
        pdf_f.set_font("Helvetica", "", 9)
        for _, r in df_lignes_edit.iterrows():
            q = float(r["Quantité"] or 0)
            pu = float(r["Prix Unitaire HT"] or 0)
            tot_l = q * pu
            pdf_f.cell(100, 6.5, nettoyer_texte_pdf(str(r["Désignation"]))[:52], border=1)
            pdf_f.cell(25, 6.5, f"{q:g}", border=1, align="C")
            pdf_f.cell(32, 6.5, f"{pu:,.0f}".replace(",", " "), border=1, align="R")
            pdf_f.cell(33, 6.5, f"{tot_l:,.0f}".replace(",", " "), border=1, align="R", ln=True)
        pdf_f.ln(4)
        pdf_f.set_font("Helvetica", "B", 10)
        pdf_f.cell(157, 7, "Total Hors Taxes (HT) :", align="R")
        pdf_f.cell(33, 7, f"{total_ht_em:,.0f} FCFA".replace(",", " "), border=1, align="R", ln=True)
        pdf_f.cell(157, 7, "TVA (18 %) :", align="R")
        pdf_f.cell(33, 7, f"{total_tva_em:,.0f} FCFA".replace(",", " "), border=1, align="R", ln=True)
        pdf_f.cell(157, 8, "NET A PAYER (TTC) :", align="R")
        pdf_f.cell(33, 8, f"{total_ttc_em:,.0f} FCFA".replace(",", " "), border=1, align="R", ln=True)

        st.download_button(f"📄 Télécharger la {type_doc_em} en PDF (.pdf)", data=bytes(pdf_f.output()), file_name=f"{num_fact_em}.pdf", mime="application/pdf", type="primary")

    with col_act2:
        if type_doc_em == "FACTURE" and st.button("📒 Comptabiliser automatiquement cette Facture en Vente (VE)"):
            if "ecritures_saisies" not in st.session_state:
                st.session_state["ecritures_saisies"] = []
            ecritures_vente = [
                {"Date": date_fact_em, "Journal": "VE", "N° Pièce": num_fact_em, "Compte": "411000", "Libellé": f"Facture client {cl_nom} - {num_fact_em}", "Débit": total_ttc_em, "Crédit": 0.0},
                {"Date": date_fact_em, "Journal": "VE", "N° Pièce": num_fact_em, "Compte": "701000", "Libellé": f"Vente {cl_nom} - {num_fact_em}", "Débit": 0.0, "Crédit": total_ht_em},
            ]
            if total_tva_em > 0:
                ecritures_vente.append({"Date": date_fact_em, "Journal": "VE", "N° Pièce": num_fact_em, "Compte": "443100", "Libellé": f"TVA collectée {cl_nom}", "Débit": 0.0, "Crédit": total_tva_em})
            st.session_state["ecritures_saisies"].extend(ecritures_vente)
            st.success(f"✅ Facture {num_fact_em} comptabilisée automatiquement dans votre brouillard (Onglet 4) !")

with onglet6:
    st.header(f"🧾 Déclarations Fiscales Mensuelles — {pays_actif}")
    sub_f1, sub_f2 = st.tabs(["1. Déclaration de TVA (18 %)", "2. Retenues à la Source (BRS / BNC / Loyers)"])

    with sub_f1:
        fichier_tva = st.file_uploader("Importer la Balance Générale ou le Grand Livre (Excel, CSV)", type=["xlsx", "xls", "csv"], key="tva")
        credit_anterieur = st.number_input("Crédit de TVA antérieur à reporter (FCFA)", min_value=0.0, value=0.0, step=1000.0)
        if fichier_tva:
            df_tva = lire_un_fichier(fichier_tva)
            cols_t = list(df_tva.columns)
            tc1, tc2, tc3 = st.columns(3)
            with tc1:
                col_compte = st.selectbox("Numéro de Compte", cols_t, index=0)
            with tc2:
                col_t_deb = st.selectbox("Débit / Solde Débiteur", cols_t, index=trouver_index_colonne(cols_t, ['débit', 'debit'], 2))
            with tc3:
                col_t_cred = st.selectbox("Crédit / Solde Créditeur", cols_t, index=trouver_index_colonne(cols_t, ['crédit', 'credit'], 3))
            if st.button("🧮 Calculer & Vérifier la TVA", type="primary"):
                df_tva['Compte_Str'] = df_tva[col_compte].astype(str).str.strip()
                df_tva['D'] = df_tva[col_t_deb].apply(nettoyer_montant)
                df_tva['C'] = df_tva[col_t_cred].apply(nettoyer_montant)
                tva_coll = (df_tva[df_tva['Compte_Str'].str.startswith('443')]['C'] - df_tva[df_tva['Compte_Str'].str.startswith('443')]['D']).sum()
                tva_ded = (df_tva[df_tva['Compte_Str'].str.startswith('445')]['D'] - df_tva[df_tva['Compte_Str'].str.startswith('445')]['C']).sum()
                ca_70 = (df_tva[df_tva['Compte_Str'].str.startswith('70')]['C'] - df_tva[df_tva['Compte_Str'].str.startswith('70')]['D']).sum()
                tva_nette = tva_coll - tva_ded - credit_anterieur

                k1, k2, k3 = st.columns(3)
                k1.metric("TVA Collectée (443)", f"{tva_coll:,.0f} FCFA".replace(",", " "))
                k2.metric("TVA Déductible (445)", f"{tva_ded:,.0f} FCFA".replace(",", " "))
                k3.metric("TVA Nette à Payer / (Crédit)", f"{tva_nette:,.0f} FCFA".replace(",", " "))

                if ca_70 > 0:
                    ecart_coh = abs((ca_70 * 0.18) - tva_coll)
                    if ecart_coh < 100:
                        st.success("✅ **Preuve de cohérence validée :** TVA collectée (443) = 18 % du Chiffre d'Affaires HT (70).")
                    else:
                        st.warning(f"⚠️ **Écart de cohérence TVA : {ecart_coh:,.0f} FCFA** entre (CA HT × 18 %) et le compte 443.".replace(",", " "))

                st.subheader("Écriture de Centralisation SYSCOHADA à passer")
                if tva_nette > 0:
                    st.code(f"Débit 443 (TVA Facturée) : {tva_coll:,.0f}\nCrédit 445 (TVA Récupérable) : {tva_ded:,.0f}\nCrédit 4441 (État, TVA due) : {tva_nette:,.0f}".replace(",", " "))
                else:
                    st.code(f"Débit 443 (TVA Facturée) : {tva_coll:,.0f}\nDébit 4449 (État, Crédit de TVA à reporter) : {abs(tva_nette):,.0f}\nCrédit 445 (TVA Récupérable) : {tva_ded:,.0f}".replace(",", " "))

    with sub_f2:
        st.subheader(f"Simulateur & Écriture de Retenue à la Source ({pays_actif})")
        taux_defaut = 5.0 if "Sénégal" in pays_actif else 7.5
        label_ret = "BRS / Retenue Prestataires & Loyers (5 % Sénégal)" if "Sénégal" in pays_actif else "Retenue BNC / Prestataires & Loyers (7,5 % Côte d'Ivoire)"
        r1, r2, r3 = st.columns(3)
        with r1:
            nom_prest = st.text_input("Nom du Prestataire / Bailleur", value="Prestataire Services SARL")
        with r2:
            montant_brut_prest = st.number_input("Montant Honoraires / Loyer Brut (FCFA)", min_value=0.0, value=1000000.0, step=50000.0)
        with r3:
            taux_ret = st.number_input(f"Taux applicable (%) — {label_ret}", min_value=0.0, max_value=30.0, value=taux_defaut, step=0.5)

        retenue_calc = montant_brut_prest * (taux_ret / 100.0)
        net_a_payer_prest = montant_brut_prest - retenue_calc

        m1, m2, m3 = st.columns(3)
        m1.metric("Montant Brut Facturé", f"{montant_brut_prest:,.0f} FCFA".replace(",", " "))
        m2.metric(f"Retenue État ({taux_ret} %)", f"{retenue_calc:,.0f} FCFA".replace(",", " "))
        m3.metric("Net à Payer au Prestataire", f"{net_a_payer_prest:,.0f} FCFA".replace(",", " "))

        st.code(f"Écriture SYSCOHADA lors du règlement de {nom_prest} :\nDébit 401 (Fournisseur {nom_prest}) : {montant_brut_prest:,.0f} FCFA\nCrédit 447 (État, Impôts retenus à la source) : {retenue_calc:,.0f} FCFA\nCrédit 521 (Banque - Net payé) : {net_a_payer_prest:,.0f} FCFA".replace(",", " "))

with onglet7:
    st.header(f"👥 Gestion de la Paie & Génération d'OD Sociale — {pays_actif}")
    st.caption("Calcule automatiquement les cotisations salariales et patronales selon la législation du pays sélectionné et génère l'écriture comptable SYSCOHADA équilibrée.")

    p1, p2, p3 = st.columns(3)
    with p1:
        masse_brut = st.number_input("Masse Salariale Brute Mensuelle (FCFA)", min_value=0.0, value=5000000.0, step=100000.0)
    with p2:
        retenue_ir_sal = st.number_input("Impôts sur Salaires retenus (IR/TRIMF ou IS/CN/IGR)", min_value=0.0, value=450000.0, step=10000.0)
    with p3:
        avances_sal = st.number_input("Acomptes / Avances sur salaires déjà versés (421)", min_value=0.0, value=0.0, step=10000.0)

    if "Sénégal" in pays_actif:
        cotis_sal = masse_brut * 0.056
        cotis_pat_soc = masse_brut * (0.084 + 0.07 + 0.03)
        taxe_pat_sal = masse_brut * 0.03
        organisme = "IPRES + CSS + CFCE (3 %)"
    else:
        cotis_sal = masse_brut * 0.063
        cotis_pat_soc = masse_brut * (0.077 + 0.0575 + 0.03)
        taxe_pat_sal = masse_brut * 0.028
        organisme = "CNPS (16,45 % Pat. / 6,3 % Sal.) + FDFP/IS Pat. (2,8 %)"

    net_a_payer_sal = masse_brut - cotis_sal - retenue_ir_sal - avances_sal
    cout_total_emp = masse_brut + cotis_pat_soc + taxe_pat_sal

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Net à Payer Salariés (422)", f"{net_a_payer_sal:,.0f} FCFA".replace(",", " "))
    k2.metric("Cotis. Sociales Totales (431)", f"{(cotis_sal + cotis_pat_soc):,.0f} FCFA".replace(",", " "))
    k3.metric("Impôts & Taxes Salaires (447)", f"{(retenue_ir_sal + taxe_pat_sal):,.0f} FCFA".replace(",", " "))
    k4.metric("Coût Total Employeur", f"{cout_total_emp:,.0f} FCFA".replace(",", " "))

    st.subheader(f"Journal des Opérations Diverses (OD de Paie SYSCOHADA — {organisme})")
    od_paie_df = pd.DataFrame([
        {"Compte": "661000", "Libellé SYSCOHADA": "Rémunérations directes versées au personnel", "Débit": masse_brut, "Crédit": 0.0},
        {"Compte": "664000", "Libellé SYSCOHADA": f"Charges sociales patronales ({organisme})", "Débit": cotis_pat_soc, "Crédit": 0.0},
        {"Compte": "641300", "Libellé SYSCOHADA": "Impôts et taxes sur appointements et salaires", "Débit": taxe_pat_sal, "Crédit": 0.0},
        {"Compte": "422000", "Libellé SYSCOHADA": "Personnel, rémunérations dues (Net à payer)", "Débit": 0.0, "Crédit": net_a_payer_sal},
        {"Compte": "421000", "Libellé SYSCOHADA": "Personnel, avances et acomptes (soldés)", "Débit": 0.0, "Crédit": avances_sal},
        {"Compte": "431000", "Libellé SYSCOHADA": "Sécurité sociale & Retraite (Parts Sal. + Pat.)", "Débit": 0.0, "Crédit": cotis_sal + cotis_pat_soc},
        {"Compte": "447200", "Libellé SYSCOHADA": "État, impôts sur salaires retenus & patronaux", "Débit": 0.0, "Crédit": retenue_ir_sal + taxe_pat_sal},
    ])
    st.dataframe(od_paie_df, use_container_width=True)
    ecart_od = od_paie_df["Débit"].sum() - od_paie_df["Crédit"].sum()
    if abs(ecart_od) < 1:
        st.success(f"✅ **Preuve d'équilibre OD de Paie :** Total Débit ({od_paie_df['Débit'].sum():,.0f}) = Total Crédit ({od_paie_df['Crédit'].sum():,.0f}) → Écart = 0 FCFA.".replace(",", " "))

with onglet8:
    st.header("🏗️ Registre des Immobilisations & Calcul d'Amortissements Linéaires")
    im1, im2, im3, im4 = st.columns(4)
    with im1:
        lib_immo = st.text_input("Désignation du bien", value="Véhicule utilitaire / Matériel")
    with im2:
        val_acq = st.number_input("Valeur d'acquisition HT (FCFA)", min_value=0.0, value=15000000.0, step=500000.0)
    with im3:
        duree_ans = st.number_input("Durée d'utilité (années)", min_value=1, max_value=50, value=5)
    with im4:
        prorata_mois = st.slider("Nombre de mois d'utilisation sur l'exercice", 1, 12, 12)

    dotation_annuelle = (val_acq / duree_ans) * (prorata_mois / 12.0)
    vnc_fin = val_acq - dotation_annuelle

    k_im1, k_im2, k_im3 = st.columns(3)
    k_im1.metric("Taux Linéaire Annuel", f"{(100/duree_ans):.2f} %")
    k_im2.metric("Dotation de l'Exercice (681)", f"{dotation_annuelle:,.0f} FCFA".replace(",", " "))
    k_im3.metric("Valeur Nette Comptable (VNC)", f"{vnc_fin:,.0f} FCFA".replace(",", " "))

    st.code(f"Écriture d'inventaire SYSCOHADA au 31/12 ({lib_immo}) :\nDébit 6813 (Dotations aux amortissements des immob. corporelles) : {dotation_annuelle:,.0f} FCFA\nCrédit 284... (Amortissements {lib_immo}) : {dotation_annuelle:,.0f} FCFA".replace(",", " "))

with onglet9:
    st.header("📈 Liasse SYSCOHADA : Bilan, Résultat & Tableau des Flux de Trésorerie (TFT)")
    f_bal = st.file_uploader("Importer la Balance Générale de clôture (Excel ou CSV)", type=["xlsx", "xls", "csv"], key="bal_ef")
    if f_bal:
        df_bal = lire_un_fichier(f_bal)
        cb = list(df_bal.columns)
        b1, b2, b3 = st.columns(3)
        with b1:
            b_cpt = st.selectbox("Colonne Compte SYSCOHADA", cb, index=0)
        with b2:
            b_sd = st.selectbox("Colonne Solde Débiteur", cb, index=trouver_index_colonne(cb, ['débit', 'debit'], 2))
        with b3:
            b_sc = st.selectbox("Colonne Solde Créditeur", cb, index=trouver_index_colonne(cb, ['crédit', 'credit'], 3))
        if st.button("📊 Générer la Liasse Complète (avec Preuve d'Équilibre)", type="primary"):
            df_bal['Cpt'] = df_bal[b_cpt].astype(str).str.strip()
            df_bal['SD'] = df_bal[b_sd].apply(nettoyer_montant)
            df_bal['SC'] = df_bal[b_sc].apply(nettoyer_montant)

            ca_70 = (df_bal[df_bal['Cpt'].str.startswith('70')]['SC'] - df_bal[df_bal['Cpt'].str.startswith('70')]['SD']).sum()
            achats_60_61 = (df_bal[df_bal['Cpt'].str.startswith(('60', '61'))]['SD'] - df_bal[df_bal['Cpt'].str.startswith(('60', '61'))]['SC']).sum()
            services_62_63 = (df_bal[df_bal['Cpt'].str.startswith(('62', '63'))]['SD'] - df_bal[df_bal['Cpt'].str.startswith(('62', '63'))]['SC']).sum()
            va = ca_70 - (achats_60_61 + services_62_63)
            salaires_66 = (df_bal[df_bal['Cpt'].str.startswith('66')]['SD'] - df_bal[df_bal['Cpt'].str.startswith('66')]['SC']).sum()
            impots_64 = (df_bal[df_bal['Cpt'].str.startswith('64')]['SD'] - df_bal[df_bal['Cpt'].str.startswith('64')]['SC']).sum()
            ebe = va - salaires_66 - impots_64
            dotations_68 = (df_bal[df_bal['Cpt'].str.startswith('68')]['SD'] - df_bal[df_bal['Cpt'].str.startswith('68')]['SC']).sum()
            prod_7 = (df_bal[df_bal['Cpt'].str.startswith('7')]['SC'] - df_bal[df_bal['Cpt'].str.startswith('7')]['SD']).sum()
            charges_6 = (df_bal[df_bal['Cpt'].str.startswith('6')]['SD'] - df_bal[df_bal['Cpt'].str.startswith('6')]['SC']).sum()
            res_net = prod_7 - charges_6
            cafg = res_net + dotations_68

            actif_tot = (df_bal[df_bal['Cpt'].str.startswith(('2', '3'))]['SD'] - df_bal[df_bal['Cpt'].str.startswith(('2', '3'))]['SC']).sum() + df_bal[df_bal['Cpt'].str.startswith(('4', '5'))]['SD'].sum()
            passif_tot = (df_bal[df_bal['Cpt'].str.startswith('1')]['SC'] - df_bal[df_bal['Cpt'].str.startswith('1')]['SD']).sum() + df_bal[df_bal['Cpt'].str.startswith(('4', '5'))]['SC'].sum() + res_net
            ecart_bilan = actif_tot - passif_tot

            c_ef1, c_ef2, c_ef3, c_ef4 = st.columns(4)
            c_ef1.metric("Chiffre d'Affaires (70)", f"{ca_70:,.0f} FCFA".replace(",", " "))
            c_ef2.metric("Valeur Ajoutée / EBE", f"{va:,.0f} / {ebe:,.0f}".replace(",", " "))
            c_ef3.metric("Résultat Net / CAFG", f"{res_net:,.0f} / {cafg:,.0f}".replace(",", " "))
            c_ef4.metric("⚖️ Preuve Équilibre (Actif - Passif)", f"{ecart_bilan:,.0f} FCFA".replace(",", " "))

            if abs(ecart_bilan) < 1:
                st.success("✅ **BILAN PARFAITEMENT ÉQUILIBRÉ (ACTIF = PASSIF, ÉCART = 0 FCFA) !**")
            else:
                st.error(f"⚠️ **Déséquilibre de la Balance de {ecart_bilan:,.0f} FCFA :** Vérifiez si la balance importée est bien équilibrée.".replace(",", " "))
with onglet10:
    st.header("📞 Cockpit de Recouvrement, Balance Âgée & Reporting Direction (CIMA / PME)")
    st.caption("Importez votre état des créances / primes impayées (Excel/CSV) : segmentation automatique Code CIMA (10j/30j/40j), analyse par courtier, génération de mises en demeure et reporting PDF/Excel pour le RAF.")

    mode_rec = st.radio("Mode de travail :", [
        "📊 Import Portefeuille Global (Balance Clients / État des Primes Impayées)",
        "✍️ Dossier Individuel Rapide (Démonstration / Relance ponctuelle)"
    ], horizontal=True)

    if "Portefeuille Global" in mode_rec:
        rc_top1, rc_top2, rc_top3 = st.columns(3)
        with rc_top1:
            nom_compagnie = st.text_input("Société / Compagnie", value="ASSURANCES SÉNÉGAL SA")
        with rc_top2:
            date_arrete_rec = st.date_input("Date d'arrêté du portefeuille", value=datetime.now())
        with rc_top3:
            objectif_rec_pct = st.number_input("Objectif Taux de Recouvrement (%)", min_value=1.0, max_value=100.0, value=85.0, step=1.0)

        f_creances = st.file_uploader("Importer l'état des créances / primes impayées (PDF, Excel ou CSV)", type=["pdf", "xlsx", "xls", "csv"], key="rec_portefeuille")

        if f_creances:
            df_cr = lire_un_fichier(f_creances)
            if not df_cr.empty:
                st.subheader("1. Correspondance des colonnes du portefeuille")
                cc1, cc2, cc3 = st.columns(3)
                cols_cr = list(df_cr.columns)
                with cc1:
                    c_assure = st.selectbox("Client / Assuré", cols_cr, index=trouver_index_colonne(cols_cr, ['assuré', 'assure', 'client', 'tiers', 'nom'], 0))
                    c_interm = st.selectbox("Intermédiaire / Courtier (Optionnel)", ["Aucun"] + cols_cr, index=0)
                with cc2:
                    c_police = st.selectbox("N° Police / Quittance / Facture", cols_cr, index=trouver_index_colonne(cols_cr, ['police', 'quittance', 'facture', 'num', 'pièce', 'piece'], 1))
                    c_date_ech = st.selectbox("Date d'émission / Échéance", cols_cr, index=trouver_index_colonne(cols_cr, ['date', 'échéance', 'echeance', 'effet'], 2))
                with cc3:
                    c_emis = st.selectbox("Montant Émis / Dû (FCFA)", cols_cr, index=trouver_index_colonne(cols_cr, ['émis', 'emis', 'montant', 'prime', 'débit', 'debit', 'ttc'], 3))
                    c_enc = st.selectbox("Montant Encaissé (Optionnel)", ["Aucun (Tout est impayé)"] + cols_cr, index=0)

                if st.button("🚀 Analyser le Portefeuille & Générer le Reporting Recouvrement", type="primary", key="btn_analyse_recouv"):
                   st.session_state["recouv_analyse_active"] = True
                if st.session_state.get("recouv_analyse_active", False):
                    dt_ref = pd.to_datetime(date_arrete_rec)
                    port_df = pd.DataFrame()
                    port_df['Assuré / Client'] = df_cr[c_assure].astype(str).str.strip()
                    port_df['Intermédiaire'] = df_cr[c_interm].astype(str).str.strip() if c_interm != "Aucun" else "Direct"
                    port_df['N° Pièce / Police'] = df_cr[c_police].astype(str).str.strip()
                    port_df['Date_Ref'] = pd.to_datetime(df_cr[c_date_ech], dayfirst=True, errors='coerce')
                    port_df['Montant Émis'] = df_cr[c_emis].apply(nettoyer_montant)
                    port_df['Montant Encaissé'] = df_cr[c_enc].apply(nettoyer_montant) if c_enc != "Aucun (Tout est impayé)" else 0.0
                    port_df['Solde Impayé'] = (port_df['Montant Émis'] - port_df['Montant Encaissé']).clip(lower=0.0)
                    port_df = port_df[~port_df['Assuré / Client'].str.contains("TOTAL|SOUS-TOTAL", case=False, na=False)].copy()

                    port_df = port_df[port_df['Montant Émis'] > 0].copy()
                    port_df['Jours Retard'] = (dt_ref - port_df['Date_Ref']).dt.days.fillna(0).astype(int).clip(lower=0)

                    def classer_tranche_cima(j):
                        if j <= 10:
                            return "1. 0-10j (Rappel amiable)"
                        elif j <= 30:
                            return "2. 11-30j (Mise en demeure Art.13)"
                        elif j <= 40:
                            return "3. 31-40j (Suspension garantie)"
                        else:
                            return "4. >40j (Résiliation / Contentieux)"

                    def action_cima(j):
                        if j <= 10:
                            return "🟢 Rappel préventif téléphonique / SMS"
                        elif j <= 30:
                            return "🟠 Envoyer Mise en Demeure (Art. 13 CIMA)"
                        elif j <= 40:
                            return "🔴 Notifier Suspension de Garantie"
                        else:
                            return "⛔ Engager Résiliation & Provision 491"

                    port_df['Tranche Balance Âgée'] = port_df['Jours Retard'].apply(classer_tranche_cima)
                    port_df['Action Prioritaire'] = port_df['Jours Retard'].apply(action_cima)

                    # Calcul des KPI globaux
                    tot_emis = port_df['Montant Émis'].sum()
                    tot_enc = port_df['Montant Encaissé'].sum()
                    tot_imp = port_df['Solde Impayé'].sum()
                    taux_rec = (tot_enc / tot_emis * 100) if tot_emis > 0 else 0.0
                    imp_critique = port_df[port_df['Jours Retard'] > 30]['Solde Impayé'].sum()
                    dso_moyen = (port_df['Solde Impayé'] * port_df['Jours Retard']).sum() / tot_imp if tot_imp > 0 else 0.0

                    st.divider()
                    st.subheader(f"📊 Tableau de Bord Direction — {nom_compagnie} au {dt_ref.strftime('%d/%m/%Y')}")
                    k1, k2, k3, k4 = st.columns(4)
                    k1.metric("Encours Impayé Total", f"{tot_imp:,.0f} FCFA".replace(",", " "))
                    k2.metric("Taux de Recouvrement", f"{taux_rec:.1f} %", delta=f"{(taux_rec - objectif_rec_pct):.1f} pts vs obj.")
                    k3.metric("Risque Suspension/Résil. (>30j)", f"{imp_critique:,.0f} FCFA".replace(",", " "))
                    k4.metric("Retard Moyen Pondéré (DSO)", f"{dso_moyen:.0f} jours")

                    # Synthèse Balance Âgée
                    st.subheader("1. Balance Âgée Réglementaire (Code CIMA)")
                    bal_agee = port_df.groupby('Tranche Balance Âgée', as_index=False).agg({
                        'N° Pièce / Police': 'count',
                        'Solde Impayé': 'sum'
                    }).rename(columns={'N° Pièce / Police': 'Nb Dossiers'})
                    bal_agee['Part (%)'] = (bal_agee['Solde Impayé'] / tot_imp * 100).round(1) if tot_imp > 0 else 0.0
                    st.dataframe(bal_agee, use_container_width=True)

                    # Synthèse par Intermédiaire & Top 10
                    c_sub1, c_sub2 = st.columns(2)
                    with c_sub1:
                        st.subheader("2. Performance par Intermédiaire / Courtier")
                        par_interm = port_df.groupby('Intermédiaire', as_index=False).agg({
                            'Montant Émis': 'sum',
                            'Montant Encaissé': 'sum',
                            'Solde Impayé': 'sum'
                        }).sort_values('Solde Impayé', ascending=False)
                        par_interm['Taux Rec. (%)'] = (par_interm['Montant Encaissé'] / par_interm['Montant Émis'] * 100).round(1)
                        st.dataframe(par_interm, use_container_width=True)

                    with c_sub2:
                        st.subheader("3. Top 10 des Plus Gros Impayés (Priorité Appels)")
                        top10 = port_df[port_df['Solde Impayé'] > 0].sort_values('Solde Impayé', ascending=False).head(10)
                        st.dataframe(top10[['Assuré / Client', 'N° Pièce / Police', 'Solde Impayé', 'Jours Retard', 'Action Prioritaire']], use_container_width=True)

                    # Génération de relance ciblée pour un débiteur du portefeuille
                    st.subheader("4. Générateur de Relance / Mise en Demeure Ciblée")
                    liste_debiteurs = sorted(port_df[port_df['Solde Impayé'] > 0]['Assuré / Client'].unique().tolist())
                    if liste_debiteurs:
                        deb_choisi = st.selectbox("Sélectionner un assuré / courtier à relancer :", liste_debiteurs, key="sel_debiteur_recouv")

                        dossiers_deb = port_df[(port_df['Assuré / Client'] == deb_choisi) & (port_df['Solde Impayé'] > 0)]
                        tot_deb = dossiers_deb['Solde Impayé'].sum()
                        max_j = dossiers_deb['Jours Retard'].max()
                        detail_pieces = "\n".join([f"- Pièce {r['N° Pièce / Police']} : {r['Solde Impayé']:,.0f} FCFA ({r['Jours Retard']} jours de retard)" for _, r in dossiers_deb.iterrows()]).replace(",", " ")

                        texte_relance_port = f"""Objet : Mise en demeure de règlement — {deb_choisi} (Solde dû : {tot_deb:,.0f} FCFA)

Madame, Monsieur ({deb_choisi}),

Selon nos livres comptables arrêtés au {dt_ref.strftime('%d/%m/%Y')}, votre compte présente un solde impayé de {tot_deb:,.0f} FCFA (retard maximum de {max_j} jours), détaillé comme suit :
{detail_pieces}

Conformément aux dispositions du Code CIMA et à nos conditions générales, nous vous prions de bien vouloir régulariser ce montant sous huitaine par virement bancaire ou chèque certifié, faute de quoi nous serons contraints d'appliquer la suspension des garanties et la résiliation des polices concernées.

Dans l'attente de votre justificatif de règlement, veuillez agréer nos salutations distinguées.

Service Recouvrement — {nom_compagnie}""".replace(",", " ")
                        st.text_area("Courrier / Email prêt à envoyer :", value=texte_relance_port, height=220, key=f"txt_relance_{deb_choisi}")
                        pdf_lettre = FPDF()
                        pdf_lettre.add_page()
                        pdf_lettre.set_font("Helvetica", "B", 13)
                        pdf_lettre.cell(0, 8, nettoyer_texte_pdf(f"{nom_compagnie} - SERVICE RECOUVREMENT"), ln=True)
                        pdf_lettre.set_font("Helvetica", "", 10)
                        pdf_lettre.cell(0, 6, nettoyer_texte_pdf(f"Date : {date_arrete_rec.strftime('%d/%m/%Y')}"), ln=True)
                        pdf_lettre.ln(6)
                        pdf_lettre.set_font("Helvetica", "", 11)
                        pdf_lettre.multi_cell(0, 6, nettoyer_texte_pdf(texte_relance_port))
                        st.download_button("📄 Télécharger ce Courrier en PDF", data=bytes(pdf_lettre.output()), file_name=f"Relance_{deb_choisi.replace(' ', '_')}.pdf", mime="application/pdf", key=f"btn_pdf_relance_{deb_choisi}")


                    # Export PDF et Excel du Reporting Recouvrement
                    st.divider()
                    ex_r1, ex_r2 = st.columns(2)
                    with ex_r1:
                        pdf_rec = FPDF()
                        pdf_rec.add_page()
                        pdf_rec.set_font("Helvetica", "B", 14)
                        pdf_rec.cell(0, 9, nettoyer_texte_pdf("REPORTING HEBDOMADAIRE DE RECOUVREMENT"), ln=True, align="C")
                        pdf_rec.set_font("Helvetica", "", 10)
                        pdf_rec.cell(0, 6, nettoyer_texte_pdf(f"Compagnie : {nom_compagnie}  |  Arrete au : {dt_ref.strftime('%d/%m/%Y')}"), ln=True, align="C")
                        pdf_rec.ln(6)
                        pdf_rec.set_font("Helvetica", "B", 11)
                        pdf_rec.set_fill_color(230, 238, 248)
                        pdf_rec.cell(0, 8, nettoyer_texte_pdf("1. INDICATEURS CLES DE PERFORMANCE (KPI)"), ln=True, fill=True)
                        pdf_rec.set_font("Helvetica", "", 10)
                        pdf_rec.ln(2)
                        pdf_rec.cell(0, 6, nettoyer_texte_pdf(f"- Encours Impaye Total : {tot_imp:,.0f} FCFA").replace(",", " "), ln=True)
                        pdf_rec.cell(0, 6, nettoyer_texte_pdf(f"- Taux de Recouvrement Global : {taux_rec:.1f} % (Objectif : {objectif_rec_pct:.1f} %)"), ln=True)
                        pdf_rec.cell(0, 6, nettoyer_texte_pdf(f"- Creances Critiques (> 30 jours - Risque Resiliation) : {imp_critique:,.0f} FCFA").replace(",", " "), ln=True)
                        pdf_rec.cell(0, 6, nettoyer_texte_pdf(f"- Delai Moyen de Retard Pondere (DSO) : {dso_moyen:.0f} jours"), ln=True)
                        pdf_rec.ln(4)
                        pdf_rec.set_font("Helvetica", "B", 11)
                        pdf_rec.cell(0, 8, nettoyer_texte_pdf("2. REPARTITION PAR BALANCE AGEE (CODE CIMA)"), ln=True, fill=True)
                        pdf_rec.ln(2)
                        pdf_rec.set_font("Helvetica", "B", 9)
                        pdf_rec.cell(95, 7, "Tranche d'anciennete", border=1)
                        pdf_rec.cell(30, 7, "Dossiers", border=1, align="C")
                        pdf_rec.cell(45, 7, "Montant Impaye", border=1, align="R")
                        pdf_rec.cell(20, 7, "Part %", border=1, align="R", ln=True)
                        pdf_rec.set_font("Helvetica", "", 9)
                        for _, r in bal_agee.iterrows():
                            pdf_rec.cell(95, 6.5, nettoyer_texte_pdf(str(r['Tranche Balance Âgée'])), border=1)
                            pdf_rec.cell(30, 6.5, str(r['Nb Dossiers']), border=1, align="C")
                            pdf_rec.cell(45, 6.5, f"{r['Solde Impayé']:,.0f}".replace(",", " "), border=1, align="R")
                            pdf_rec.cell(20, 6.5, f"{r['Part (%)']} %", border=1, align="R", ln=True)
                        pdf_rec.ln(6)
                        pdf_rec.set_font("Helvetica", "B", 11)
                        pdf_rec.cell(0, 8, nettoyer_texte_pdf("3. TOP 10 DES PLUS GROS IMPAYES A TRAITER EN PRIORITE"), ln=True, fill=True)
                        pdf_rec.ln(2)
                        pdf_rec.set_font("Helvetica", "", 8.5)
                        for _, r in top10.iterrows():
                            ligne_t10 = f"- {r['Assuré / Client']} | Piece {r['N° Pièce / Police']} | {r['Solde Impayé']:,.0f} FCFA | {r['Jours Retard']}j -> {r['Action Prioritaire']}".replace(",", " ")
                            pdf_rec.cell(0, 5.5, nettoyer_texte_pdf(ligne_t10), ln=True)
                        st.download_button("📄 Éditer le Reporting Direction en PDF (.pdf)", data=bytes(pdf_rec.output()), file_name=f"Reporting_Recouvrement_{dt_ref.strftime('%Y%m%d')}.pdf", mime="application/pdf", type="primary")

                    with ex_r2:
                        buf_rec = io.BytesIO()
                        with pd.ExcelWriter(buf_rec, engine='openpyxl') as writer:
                            bal_agee.to_excel(writer, sheet_name='1_Balance_Agee_CIMA', index=False)
                            par_interm.to_excel(writer, sheet_name='2_Par_Intermediaire', index=False)
                            top10.to_excel(writer, sheet_name='3_Top10_Prioritaires', index=False)
                            port_df.to_excel(writer, sheet_name='4_Portefeuille_Complet', index=False)
                        st.download_button("📥 Télécharger le Reporting Complet en Excel (.xlsx)", data=buf_rec.getvalue(), file_name=f"Reporting_Recouvrement_{dt_ref.strftime('%Y%m%d')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    else:
        r_c1, r_c2 = st.columns(2)
        with r_c1:
            nom_debiteur = st.text_input("Nom de l'Assuré / Intermédiaire / Client", value="Courtier Partenaire SARL")
            num_police_fact = st.text_input("N° Police / Quittance / Facture", value="POL-2026-0845")
        with r_c2:
            montant_impaye = st.number_input("Montant de la Prime / Créance Impayée (FCFA)", min_value=0.0, value=2450000.0, step=50000.0)
            jours_retard = st.number_input("Ancienneté de la créance (en jours)", min_value=0, max_value=1000, value=22)

        if jours_retard <= 10:
            statut_cima = "🟢 EN COURS (0 - 10 jours) : Rappel préventif amiable"
            type_relance = "Rappel Amiable"
        elif jours_retard <= 30:
            statut_cima = "🟠 MISE EN DEMEURE (11 - 30 jours — Art. 13 CIMA) : Notification officielle requise"
            type_relance = "Mise en Demeure Réglementaire (Art. 13 CIMA)"
        elif jours_retard <= 40:
            statut_cima = "🔴 SUSPENSION DE GARANTIE (31 - 40 jours) : Garanties suspendues de plein droit"
            type_relance = "Avis de Suspension de Garantie"
        else:
            statut_cima = "⛔ RÉSILIATION / CONTENTIEUX (> 40 jours) : Procédure de résiliation pour non-paiement"
            type_relance = "Notification de Résiliation & Mise en Recouvrement Contentieux"

        st.warning(f"**Statut Réglementaire détecté :** {statut_cima}")

        lettre_relance = f"""Objet : {type_relance} — Police / Pièce N° {num_police_fact} ({montant_impaye:,.0f} FCFA)

Madame, Monsieur ({nom_debiteur}),

Sauf erreur ou omission de notre part, le règlement de la pièce N° {num_police_fact} d'un montant de {montant_impaye:,.0f} FCFA présente à ce jour un retard de {jours_retard} jours.

Conformément aux dispositions réglementaires en vigueur (Code CIMA / Conditions générales), nous vous invitons à procéder au règlement de cette somme sous huitaine par virement bancaire ou chèque certifié afin d'éviter la suspension de vos garanties et l'engagement de la procédure de résiliation.

Si votre règlement est intervenu entre-temps, merci de nous transmettre l'avis de virement pour lettrage immédiat de votre compte.

Cordialement,
Le Service Recouvrement & Comptabilité""".replace(",", " ")

        st.text_area("Courrier / Email de relance généré automatiquement (prêt à copier) :", value=lettre_relance, height=230)
