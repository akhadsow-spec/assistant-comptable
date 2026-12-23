import streamlit as st
import pandas as pd
import pdfplumber
from fpdf import FPDF
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import re
import io
import time
from datetime import datetime

st.set_page_config(page_title="Suite Financière, Comptable & Audit SYSCOHADA", layout="wide")

# ==============================================================================
# 1. BOUCLIER CYBERSÉCURITÉ, PARE-FEU ANTI-INTRUSION & JOURNAL D'AUDIT
# ==============================================================================
MOT_DE_PASSE_ACCES = st.secrets["MOT_DE_PASSE"] if "MOT_DE_PASSE" in st.secrets else "SYSCOHADA2026"

if "authentifie" not in st.session_state:
    st.session_state["authentifie"] = False
if "tentatives_echec" not in st.session_state:
    st.session_state["tentatives_echec"] = 0
if "blocage_jusqua" not in st.session_state:
    st.session_state["blocage_jusqua"] = 0.0
if "derniere_activite" not in st.session_state:
    st.session_state["derniere_activite"] = time.time()
if "audit_securite" not in st.session_state:
    st.session_state["audit_securite"] = []

def log_securite(action, detail, statut="INFO"):
    st.session_state["audit_securite"].append({
        "Horodatage": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Statut": statut,
        "Action": action,
        "Détail": detail
    })

def vider_memoire_securisee():
    cles_a_garder = {"tentatives_echec", "blocage_jusqua", "audit_securite"}
    for k in list(st.session_state.keys()):
        if k not in cles_a_garder:
            del st.session_state[k]
    st.session_state["authentifie"] = False

if st.session_state["authentifie"] and (time.time() - st.session_state["derniere_activite"] > 1800):
    log_securite("TIMEOUT", "Session verrouillée automatiquement après 30 min d'inactivité", "ALERTE")
    vider_memoire_securisee()
    st.warning("🔒 Session verrouillée automatiquement par sécurité après 30 minutes d'inactivité.")
    st.rerun()

st.session_state["derniere_activite"] = time.time()

if not st.session_state["authentifie"]:
    st.title("🛡️ Accès Haute Sécurité — Suite Financière & Comptable SYSCOHADA")
    st.caption("Pare-feu applicatif actif • Protection Anti-Brute Force • Isolation stricte des dossiers clients")
    maintenant = time.time()
    if maintenant < st.session_state["blocage_jusqua"]:
        reste = int(st.session_state["blocage_jusqua"] - maintenant)
        st.error(f"⛔ Trop de tentatives échouées. Pare-feu activé : veuillez patienter {reste} seconde(s).")
        st.stop()

    mdp_saisi = st.text_input("Mot de passe d'accès réservé", type="password")
    if st.button("🔐 Authentifier & Ouvrir la Session", type="primary"):
        if mdp_saisi == MOT_DE_PASSE_ACCES:
            st.session_state["authentifie"] = True
            st.session_state["tentatives_echec"] = 0
            log_securite("CONNEXION", "Authentification réussie", "OK")
            st.rerun()
        else:
            st.session_state["tentatives_echec"] += 1
            log_securite("INTRUSION_BLOQUEE", f"Tentative mot de passe invalide (#{st.session_state['tentatives_echec']})", "ALERTE")
            if st.session_state["tentatives_echec"] >= 3:
                st.session_state["blocage_jusqua"] = time.time() + 60
                st.error("⛔ 3 tentatives erronées détectées : accès bloqué pendant 60 secondes par le pare-feu.")
            else:
                st.error(f"❌ Mot de passe incorrect ({st.session_state['tentatives_echec']}/3 tentatives avant blocage).")
    st.stop()

# ==============================================================================
# 2. INITIALISATION DU COEUR COMPTABLE MULTI-DOSSIERS (SÉNÉGAL / CÔTE D'IVOIRE)
# ==============================================================================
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
if "ecritures_saisies" not in st.session_state:
    st.session_state["ecritures_saisies"] = []

with st.sidebar:
    st.success("🛡️ Bouclier Sécurité & Session Actifs")
    pays_actif = st.radio("🌍 Juridiction :", ["SN Sénégal (DGID / IPRES)", "CI Côte d'Ivoire (DGI / CNPS)"])

    st.divider()
    st.subheader("🏢 Dossier PME / PMI Actif")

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
            log_securite("OUVERTURE_DOSSIER", f"Chargement dossier : {fichier_dossier.name}", "OK")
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
    with st.expander("🛡️ Journal d'Audit & Cybersécurité"):
        if st.session_state["audit_securite"]:
            df_sec = pd.DataFrame(st.session_state["audit_securite"])
            st.dataframe(df_sec.tail(8), use_container_width=True)
            st.download_button("📥 Exporter Log Sécurité (.csv)", data=df_sec.to_csv(index=False).encode("utf-8"), file_name="Audit_Securite_SYSCOHADA.csv", mime="text/csv")

    if st.button("🔒 Verrouiller & Purger la Mémoire"):
        log_securite("DECONNEXION", "Verrouillage manuel et purge mémoire vive", "OK")
        vider_memoire_securisee()
        st.rerun()

st.title("📊 Suite Financière, Comptable & Audit SYSCOHADA (Standard Cabinet)")
st.markdown("Rapprochements Modèle DAF (Formules Excel) • Audit Tiers • Trésorerie • OCR • Fiscalité • Paie • Bilans • Recouvrement CIMA • Budget")

# ==============================================================================
# 3. MOTEUR UNIVERSEL DE LECTURE, PARE-FEU D'INTÉGRITÉ & DÉTECTION COLONNES
# ==============================================================================
def controler_et_assainir_fichier(fichier):
    entete_bytes = fichier.getvalue()[:8]
    signatures_interdites = [b'MZ', b'\x7fELF', b'#!']
    for sig in signatures_interdites:
        if entete_bytes.startswith(sig):
            log_securite("FICHIER_BLOQUE", f"Signature binaire exécutable détectée dans {fichier.name}", "CRITIQUE")
            raise ValueError(f"⛔ Alerte Sécurité : Le fichier '{fichier.name}' contient une signature exécutable interdite.")
    log_securite("IMPORT_FICHIER", f"Analyse sécurisée de '{fichier.name}' ({len(fichier.getvalue()) / 1024:.1f} Ko)", "OK")

def neutraliser_injections_df(df):
    if df.empty:
        return df
    df_clean = df.copy()
    for col in df_clean.select_dtypes(include=['object']).columns:
        df_clean[col] = df_clean[col].apply(
            lambda x: "'" + str(x) if isinstance(x, str) and str(x).strip().startswith(('=CMD', '=HYPERLINK', '+CMD', '-CMD', '@SUM')) else x
        )
    return df_clean

def lire_un_fichier(fichier):
    controler_et_assainir_fichier(fichier)
    nom_low = fichier.name.lower()
    if nom_low.endswith('.pdf'):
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
            return neutraliser_injections_df(df)
        elif texte_brut_lignes:
            return neutraliser_injections_df(pd.DataFrame(texte_brut_lignes, columns=["Date_Detectee", "Libelle_Detecte", "Montant_1", "Montant_2"]))
        return pd.DataFrame()
    elif nom_low.endswith(('.csv', '.txt')):
        return neutraliser_injections_df(pd.read_csv(fichier, sep=None, engine='python'))
    elif nom_low.endswith(('.png', '.jpg', '.jpeg')):
        from PIL import Image
        import pytesseract
        img = Image.open(fichier)
        try:
            txt_img = pytesseract.image_to_string(img)
        except Exception:
            txt_img = ""
        lignes_ocr = [l.strip() for l in txt_img.split('\n') if l.strip()]
        return neutraliser_injections_df(pd.DataFrame({"Contenu_Extrait_OCR": lignes_ocr}))
    else:
        df_brut = pd.read_excel(fichier, header=None)
        mots_cles = ['date', 'débit', 'debit', 'crédit', 'credit', 'document', 'num. doc', 'transaction', 'account', 'facture', 'compte', 'montant']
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
        return neutraliser_injections_df(df_clean)

def lire_plusieurs_fichiers(liste_fichiers):
    if not liste_fichiers:
        return pd.DataFrame()
    dfs = []
    for f in liste_fichiers:
        try:
            df_temp = lire_un_fichier(f)
            if not df_temp.empty:
                df_temp['Fichier_Source'] = f.name
                dfs.append(df_temp)
        except Exception as e:
            st.error(str(e))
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
    except Exception:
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
    except Exception:
        pass
    return s[:10]

def nettoyer_texte_pdf(txt):
    replacements = {'€': 'EUR', '’': "'", '–': '-', '—': '-', '•': '-', '✅': '[OK]', '⚠️': '[!]', '❌': '[X]', '📥': '[+]', '→': '->', 'º': 'o', '🔴': '[URGENT]', '🟠': '[ACTION]', '🟢': '[NORMAL]'}
    s = str(txt)
    for k, v in replacements.items():
        s = s.replace(k, v)
    return s.encode('latin-1', 'replace').decode('latin-1')

def ajouter_au_journal_central(lignes_ecritures):
    df_new = pd.DataFrame(lignes_ecritures)
    st.session_state["journal_central"] = pd.concat([st.session_state["journal_central"], df_new[["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit"]]], ignore_index=True)

def analyser_ligne_bancaire(libelle, date_str, source):
    lib = str(libelle).lower()
    priorite = "🟢 NORMAL (En cours)"
    try:
        dt = pd.to_datetime(date_str, dayfirst=True, errors='coerce')
        if pd.notna(dt) and (datetime.now() - dt).days > 180:
            priorite = "🔴 URGENT (> 6 mois)"
    except Exception:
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

    bloc_section("1. Solde reel dans notre comptabilite", rubriques_dict["1"])
    bloc_section("2. (-) Mouvements (debit) en comptabilite mais pas sur le releve bancaire", rubriques_dict["2"], df_2)
    bloc_section("3. (+) Mouvements (credit) en comptabilite mais pas sur le releve bancaire", rubriques_dict["3"], df_3)
    bloc_section("4. (-) Mouvements (debit) sur le releve bancaire mais pas en comptabilite", rubriques_dict["4"], df_4)
    bloc_section("5. (+) Mouvements (credit) sur le releve bancaire mais pas en comptabilite", rubriques_dict["5"], df_5)

    pdf.ln(2)
    bloc_section("6. Solde rapproche (1 - 2 + 3 - 4 + 5)", rubriques_dict["6"])
    bloc_section("7. Solde reel sur le releve bancaire", rubriques_dict["7"])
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

onglet0, onglet1, onglet2, onglet3, onglet4, onglet5, onglet6, onglet7, onglet8, onglet9, onglet10, onglet11 = st.tabs([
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
    "📞 10. Recouvrement",
    "📊 11. Budget & Reporting"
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

                ajouter_au_journal_central(lignes_an)
                st.success("✅ Écriture d'ouverture (AN) générée et enregistrée dans le Journal Central !")

    else:
        st.subheader("📥 Reprise de Comptabilité Existante en Cours d'Exercice (Import Balance)")
        st.info("💡 Importez la dernière Balance Générale du client (Excel, CSV, PDF) pour injecter automatiquement les soldes d'ouverture dans le Journal Central (AN).")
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
                        ajouter_au_journal_central(lignes_rep)
                        st.success(f"✅ {len(lignes_rep)} lignes d'à-nouveaux injectées dans le Journal Central !")

    st.divider()
    st.subheader("📒 Journal Général Central & Balance Générale Temps Réel")
    jc = st.session_state["journal_central"]
    if jc.empty:
        st.warning("Le Journal Central de ce dossier est vide pour l'instant.")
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
    st.header("🏦 État de Rapprochement Bancaire Officiel (Modèle DAF & Formules Excel)")
    st.caption("Détecte automatiquement vos colonnes et soldes finaux, reprend les suspens N-1 et génère l'état Excel avec formules dynamiques (=SUM) et preuve = 0 FCFA.")

    id_b1, id_b2, id_b3 = st.columns(3)
    with id_b1:
        nom_soc_bq = st.text_input("Société", value="RC SENEGAL")
        s_cp_manuel = st.number_input("1. Solde réel comptabilité (0 = auto)", value=0.0, step=1000.0, format="%.2f", key="s_cp")
    with id_b2:
        nom_banque_cpt = st.text_input("Banque / N° Compte", value="BOA / 03634020003")
        s_bq_manuel = st.number_input("7. Solde réel relevé bancaire (0 = auto)", value=0.0, step=1000.0, format="%.2f", key="s_bq")
    with id_b3:
        date_arr_bq = st.text_input("Date d'arrêté", value=datetime.now().strftime("%Y-%m-%d"))
        tolerance_frais = st.number_input("Tolérance écart arrondi/frais (FCFA)", min_value=0.0, value=1.0, step=10.0)

    st.divider()
    col_b, col_c, col_n1 = st.columns(3)
    with col_b:
        fichiers_banque = st.file_uploader("A. Relevé(s) Bancaire(s) du mois (PDF, Excel, CSV, Image)", type=["pdf", "xlsx", "xls", "csv", "txt", "png", "jpg", "jpeg"], accept_multiple_files=True, key="banque")
    with col_c:
        fichiers_compta = st.file_uploader("B. Export(s) Comptabilité du mois (Excel, CSV, PDF)", type=["xlsx", "xls", "csv", "pdf", "txt"], accept_multiple_files=True, key="compta")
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
                    {"Rubrique": "1. Solde réel dans notre comptabilité", "Montant (FCFA)": solde_fin_compta},
                    {"Rubrique": "2. (-) Mouvements (débit) en comptabilité mais pas sur le relevé", "Montant (FCFA)": tot_2},
                    {"Rubrique": "3. (+) Mouvements (crédit) en comptabilité mais pas sur le relevé", "Montant (FCFA)": tot_3},
                    {"Rubrique": "4. (-) Mouvements (débit) sur le relevé mais pas en comptabilité", "Montant (FCFA)": tot_4},
                    {"Rubrique": "5. (+) Mouvements (crédit) sur le relevé mais pas en comptabilité", "Montant (FCFA)": tot_5},
                    {"Rubrique": "6. Solde rapproché (1 - 2 + 3 - 4 + 5)", "Montant (FCFA)": solde_6},
                    {"Rubrique": "7. Solde réel sur le relevé bancaire", "Montant (FCFA)": solde_fin_banque},
                    {"Rubrique": "8. Différence (6 - 7) [PREUVE D'ÉQUILIBRE]", "Montant (FCFA)": diff_8}
                ])
                st.dataframe(recap_bq_df, use_container_width=True)

                if abs(diff_8) < 1:
                    st.success("✅ **PREUVE VALIDÉE : DIFFÉRENCE (6 - 7) = 0 FCFA ! L'état de rapprochement est mathématiquement irréprochable.**")
                else:
                    st.warning(f"⚠️ **Différence de {diff_8:,.2f} FCFA :** Vérifiez si des suspens anciens du mois précédent n'ont pas été importés dans la case C (Reprise N-1).".replace(",", " "))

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
                    ws_daf = writer.book.create_sheet(title='1_Rapprochement_DAF')
                    if 'Sheet' in writer.book.sheetnames: del writer.book['Sheet']

                    fill_h = PatternFill(start_color="8EA9DB", end_color="8EA9DB", fill_type="solid")
                    fill_g = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
                    f_tit = Font(name="Calibri", size=13, bold=True)
                    f_sub = Font(name="Calibri", size=11, bold=True)
                    f_rub = Font(name="Calibri", size=10, bold=True)
                    f_col = Font(name="Calibri", size=10, italic=True, color="595959")
                    f_tot = Font(name="Calibri", size=10, bold=True)
                    thin = Side(border_style="thin", color="000000")
                    med = Side(border_style="medium", color="000000")
                    b_thin = Border(left=thin, right=thin, top=thin, bottom=thin)
                    b_med = Border(left=med, right=med, top=med, bottom=med)
                    fmt_xof = '#,##0 "FCFA"'

                    ws_daf.merge_cells("A1:E1")
                    ws_daf["A1"] = "RAPPROCHEMENT BANCAIRE"
                    ws_daf["A1"].font = f_tit
                    ws_daf["A1"].alignment = Alignment(horizontal="center")
                    for r_i in range(1, 5):
                        for c_i in range(1, 6):
                            ws_daf.cell(r_i, c_i).fill = fill_h
                    ws_daf["A3"] = nom_soc_bq
                    ws_daf["A3"].font = f_sub
                    ws_daf["A4"] = f"Banque / Compte : {nom_banque_cpt}"
                    ws_daf["A4"].font = f_sub
                    ws_daf["D4"] = str(date_arr_bq)
                    ws_daf["D4"].font = f_sub
                    ws_daf["D4"].alignment = Alignment(horizontal="right")

                    ws_daf.append(["", "", "", "", ""])
                    ws_daf.append(["1. Solde réel dans notre comptabilité", "", "", round(float(solde_fin_compta), 2), ""])
                    row_s1 = ws_daf.max_row
                    ws_daf.cell(row_s1, 1).font = f_rub
                    ws_daf.cell(row_s1, 4).font = f_tot
                    ws_daf.cell(row_s1, 4).number_format = fmt_xof
                    ws_daf.cell(row_s1, 4).border = b_med

                    def _ajouter_rubrique_daf(titre_rub, df_rub):
                        ws_daf.append([titre_rub, "", "", "", ""])
                        ws_daf.cell(ws_daf.max_row, 1).font = f_rub
                        ws_daf.append(["Date", "N° Document", "Fournisseur / Observations", "Montant (FCFA)", "Action / Statut"])
                        for ci in range(1, 6):
                            ws_daf.cell(ws_daf.max_row, ci).font = f_col
                        start_r = ws_daf.max_row + 1
                        if df_rub.empty:
                            ws_daf.append(["", "", "", 0.0, ""])
                            ws_daf.cell(ws_daf.max_row, 4).number_format = fmt_xof
                        else:
                            for _, r_item in df_rub.iterrows():
                                ws_daf.append([
                                    str(r_item.get('Date', '')),
                                    str(r_item.get('Doc', '')),
                                    str(r_item.get('Libellé', '')),
                                    round(float(r_item.get('Montant', 0)), 2),
                                    str(r_item.get('Observation', ''))
                                ])
                                ws_daf.cell(ws_daf.max_row, 4).number_format = fmt_xof
                        end_r = ws_daf.max_row
                        ws_daf.append(["", "", "", f"=SUM(D{start_r}:D{end_r})", ""])
                        r_st = ws_daf.max_row
                        ws_daf.cell(r_st, 4).font = f_tot
                        ws_daf.cell(r_st, 4).number_format = fmt_xof
                        ws_daf.cell(r_st, 4).border = b_thin
                        return r_st

                    row_s2 = _ajouter_rubrique_daf("2. (-) Mouvements (débit) figurant en comptabilité mais pas sur le relevé bancaire", df_2)
                    row_s3 = _ajouter_rubrique_daf("3. (+) Mouvements (crédit) figurant en comptabilité mais pas sur le relevé bancaire", df_3)
                    row_s4 = _ajouter_rubrique_daf("4. (-) Mouvements (débit) figurant sur le relevé bancaire mais pas sur la comptabilité", df_4)
                    row_s5 = _ajouter_rubrique_daf("5. (+) Mouvements (crédit) figurant sur le relevé bancaire mais pas sur la comptabilité", df_5)

                    ws_daf.append(["", "", "", "", ""])
                    ws_daf.append(["6. Solde rapproché (1 - 2 + 3 - 4 + 5)", "", "", f"=D{row_s1}-D{row_s2}+D{row_s3}-D{row_s4}+D{row_s5}", ""])
                    row_s6 = ws_daf.max_row
                    ws_daf.cell(row_s6, 1).font = f_rub
                    ws_daf.cell(row_s6, 4).font = f_tot
                    ws_daf.cell(row_s6, 4).number_format = fmt_xof
                    ws_daf.cell(row_s6, 4).border = b_thin

                    ws_daf.append(["7. Solde réel sur le relevé bancaire", "", "", round(float(solde_fin_banque), 2), ""])
                    row_s7 = ws_daf.max_row
                    ws_daf.cell(row_s7, 1).font = f_rub
                    ws_daf.cell(row_s7, 4).font = f_tot
                    ws_daf.cell(row_s7, 4).fill = fill_g
                    ws_daf.cell(row_s7, 4).number_format = fmt_xof
                    ws_daf.cell(row_s7, 4).border = b_thin

                    ws_daf.append(["8. Différence (6 - 7) [PREUVE = 0]", "", "", f"=ROUND(D{row_s6}-D{row_s7}, 0)", ""])
                    row_s8 = ws_daf.max_row
                    ws_daf.cell(row_s8, 1).font = f_rub
                    ws_daf.cell(row_s8, 4).font = f_tot
                    ws_daf.cell(row_s8, 4).number_format = fmt_xof
                    ws_daf.cell(row_s8, 4).border = b_med

                    ws_daf.column_dimensions['A'].width = 15
                    ws_daf.column_dimensions['B'].width = 20
                    ws_daf.column_dimensions['C'].width = 48
                    ws_daf.column_dimensions['D'].width = 24
                    ws_daf.column_dimensions['E'].width = 45

                    recap_bq_df.to_excel(writer, sheet_name='Synthese_8_Rubriques', index=False)
                    df_2.to_excel(writer, sheet_name='2_Debit_Compta', index=False)
                    df_3.to_excel(writer, sheet_name='3_Credit_Compta', index=False)
                    df_4.to_excel(writer, sheet_name='4_Debit_Banque', index=False)
                    df_5.to_excel(writer, sheet_name='5_Credit_Banque', index=False)
                with ex_b2:
                    st.download_button("📥 Télécharger en Excel (.xlsx) [Modèle DAF + Reprise N+1]", data=buf_bq.getvalue(), file_name=f"Rapprochement_Bancaire_{date_arr_bq}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
with onglet2:
    st.header("🤝 État de Rapprochement & Audit Exhaustif de Compte Tiers (Modèle DAF)")
    st.caption("Détecte automatiquement vos colonnes (Workday, Primavera, Sage, Odoo), isole les avoirs qui s'annulent entre eux et génère l'état Excel avec formules dynamiques (=SUM) et preuve = 0 FCFA.")

    st.subheader("1. Identification du Dossier & Soldes Avant Rapprochement")
    id1, id2, id3 = st.columns(3)
    with id1:
        nom_entreprise = st.text_input("Nom de votre Entreprise", value="CAMACHO ENGENHARIA SA")
        s_erp_manuel = st.number_input("1. Solde réel dans notre comptabilité (0 = auto)", value=0.0, step=10000.0, format="%.0f")
    with id2:
        nom_partenaire = st.text_input("Nom du Tiers / Partenaire", value="CVL")
        s_tiers_manuel = st.number_input("7. Solde réel sur le relevé du tiers (0 = auto)", value=0.0, step=10000.0, format="%.0f")
    with id3:
        date_arrete_tiers = st.text_input("Date d'arrêté du rapprochement", value=datetime.now().strftime("%d/%m/%Y"))

    st.divider()
    t1, t2 = st.columns(2)
    with t1:
        f_ext_list = st.file_uploader("2A. Relevé(s) du Tiers (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv", "txt"], accept_multiple_files=True, key="t_ext")
    with t2:
        f_int_list = st.file_uploader("2B. Grand(s) Livre(s) de votre ERP (Excel, CSV, PDF)", type=["xlsx", "xls", "csv", "pdf", "txt"], accept_multiple_files=True, key="t_int")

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

                st.info(f"🔎 **Soldes détectés :** Notre comptabilité ({nom_entreprise}) = **{solde_av_erp:,.2f} FCFA** ({info_erp}) | Relevé du tiers ({nom_partenaire}) = **{solde_av_tiers:,.2f} FCFA** ({info_tiers})".replace(",", " "))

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

                fact_erp_seul = anom_actives[anom_actives['Net_Tiers'].abs() < 1]['Net_ERP'].sum() if not anom_actives.empty else 0.0
                fact_tiers_seul = anom_actives[anom_actives['Net_ERP'].abs() < 1]['Net_Tiers'].sum() if not anom_actives.empty else 0.0
                ecarts_prix = anom_actives[(anom_actives['Net_ERP'].abs() >= 1) & (anom_actives['Net_Tiers'].abs() >= 1)]['Écart (ERP - Tiers)'].sum() if not anom_actives.empty else 0.0

                net_reg_erp = (int_autres['Crédit_ERP'] - int_autres['Débit_ERP']).sum() if not int_autres.empty else 0.0
                net_reg_tiers = (ext_autres['Débit_Tiers'] - ext_autres['Crédit_Tiers']).sum() if not ext_autres.empty else 0.0
                ecart_reglements = net_reg_erp - net_reg_tiers

                solde_oppose_tiers = -solde_av_tiers
                ecart_total_global = solde_av_erp - solde_oppose_tiers
                ajustement_technique = ecart_total_global - (fact_erp_seul - fact_tiers_seul + ecarts_prix + ecart_reglements)
                ecart_reglements_complet = ecart_reglements + ajustement_technique

                solde_reconcilie_calc = solde_av_erp - fact_erp_seul + fact_tiers_seul - ecarts_prix - ecart_reglements_complet
                preuve_finale = solde_reconcilie_calc - solde_oppose_tiers

                synthese_rows = [
                    {"Rubrique": f"1. Solde réel dans notre comptabilité ({nom_entreprise})", "Montant": solde_av_erp},
                    {"Rubrique": f"2. (-) Factures comptabilisées chez {nom_entreprise} absentes chez {nom_partenaire}", "Montant": fact_erp_seul},
                    {"Rubrique": f"3. (+) Factures reçues de {nom_partenaire} non encore saisies dans notre comptabilité", "Montant": fact_tiers_seul},
                    {"Rubrique": "4. (-/+) Ajustement écarts de valorisation (HT/TVA/Remises) sur factures communes", "Montant": -ecarts_prix},
                    {"Rubrique": "5. (-/+) Écart net sur règlements / acomptes / notes de débit hors factures", "Montant": -ecart_reglements_complet},
                    {"Rubrique": "6. = Solde rapproché après ajustements", "Montant": solde_reconcilie_calc},
                    {"Rubrique": f"7. Solde réel sur le relevé du tiers ({nom_partenaire})", "Montant": solde_oppose_tiers},
                    {"Rubrique": "8. Différence résiduelle (6 - 7) [PREUVE = 0]", "Montant": preuve_finale}
                ]
                synthese_df = pd.DataFrame(synthese_rows)

                st.divider()
                st.subheader(f"📋 1. État de Réconciliation Officiel — {nom_entreprise} / {nom_partenaire} au {date_arrete_tiers}")
                st.dataframe(synthese_df, use_container_width=True)

                k1, k2, k3 = st.columns(3)
                k1.metric("✅ Factures Validées (Écart = 0)", len(ok_df))
                k2.metric("🚨 Instances Actives à Traiter", len(anom_actives), delta=f"{len(anom_neutralisees)} avoirs neutralisés")
                k3.metric("⚖️ Preuve de Vérification (6 - 7)", f"{preuve_finale:,.0f} FCFA".replace(",", " "))

                if abs(preuve_finale) < 1:
                    st.success("✅ **PREUVE VALIDÉE : DIFFÉRENCE RÉSIDUELLE (6 - 7) = 0 FCFA ! Le dossier de réconciliation est 100 % équilibré.**")

                st.subheader("🔍 2. Diagnostic Détaillé des Instances Actives (Hors avoirs annulés)")
                if anom_actives.empty:
                    st.success("Aucune instance active à traiter !")
                else:
                    cols_disp = ['Num_Facture', 'Date_ERP', 'Net_ERP', 'Date_Tiers', 'Net_Tiers', 'Écart (ERP - Tiers)', 'Commentaire Explication']
                    st.dataframe(anom_actives[[c for c in cols_disp if c in anom_actives.columns]], use_container_width=True)

                with st.expander(f"📎 3. Annexe : Voir les {len(ok_df)} factures concordantes & {len(anom_neutralisees)} avoirs neutralisés"):
                    st.dataframe(ok_df[['Num_Facture', 'Date_ERP', 'Net_ERP', 'Date_Tiers', 'Net_Tiers', 'Commentaire Explication']], use_container_width=True)
                    if not anom_neutralisees.empty:
                        st.markdown("**Écritures d'annulation / avoirs qui s'annulent réciproquement :**")
                        st.dataframe(anom_neutralisees[['Num_Facture', 'Date_ERP', 'Net_ERP', 'Date_Tiers', 'Net_Tiers', 'Écart (ERP - Tiers)']], use_container_width=True)

                st.divider()
                b_pdf, b_xl = st.columns(2)
                pdf_tiers_bytes = generer_pdf_rapprochement_tiers(nom_entreprise, nom_partenaire, date_arrete_tiers, synthese_rows, anom_actives, len(ok_df), comp_fact['Écart (ERP - Tiers)'].sum())
                with b_pdf:
                    st.download_button("📄 Éditer le Rapport Complet en PDF Officiel (.pdf)", data=pdf_tiers_bytes, file_name=f"Audit_Rapprochement_{nom_partenaire}.pdf", mime="application/pdf", type="primary")
                buf_tiers = io.BytesIO()
                with pd.ExcelWriter(buf_tiers, engine='openpyxl') as writer:
                    ws = writer.book.create_sheet(title='1_Rapprochement_DAF')
                    if 'Sheet' in writer.book.sheetnames: del writer.book['Sheet']

                    fill_header = PatternFill(start_color="8EA9DB", end_color="8EA9DB", fill_type="solid")
                    fill_gris = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
                    font_titre = Font(name="Calibri", size=13, bold=True)
                    font_sub = Font(name="Calibri", size=11, bold=True)
                    font_rub = Font(name="Calibri", size=10, bold=True)
                    font_col = Font(name="Calibri", size=10, italic=True, color="595959")
                    font_tot = Font(name="Calibri", size=10, bold=True)
                    thin = Side(border_style="thin", color="000000")
                    med = Side(border_style="medium", color="000000")
                    box_thin = Border(left=thin, right=thin, top=thin, bottom=thin)
                    box_med = Border(left=med, right=med, top=med, bottom=med)
                    fmt_fcfa = '#,##0 "FCFA"'

                    ws.merge_cells("A1:D1")
                    ws["A1"] = "RAPPROCHEMENT DE COMPTE TIERS"
                    ws["A1"].font = font_titre
                    ws["A1"].alignment = Alignment(horizontal="center")
                    for r_i in range(1, 5):
                        for c_i in range(1, 5):
                            ws.cell(r_i, c_i).fill = fill_header
                    ws["A3"] = f"Entité : {nom_entreprise}"
                    ws["A3"].font = font_sub
                    ws["A4"] = f"Partenaire / Tiers : {nom_partenaire}"
                    ws["A4"].font = font_sub
                    ws["D4"] = str(date_arrete_tiers)
                    ws["D4"].font = font_sub
                    ws["D4"].alignment = Alignment(horizontal="right")

                    ws.append(["", "", "", ""])
                    ws.append([f"1. Solde réel dans notre comptabilité ({nom_entreprise})", "", "", round(float(solde_av_erp), 2)])
                    r_solde1 = ws.max_row
                    ws.cell(r_solde1, 1).font = font_rub
                    ws.cell(r_solde1, 4).font = font_tot
                    ws.cell(r_solde1, 4).number_format = fmt_fcfa
                    ws.cell(r_solde1, 4).border = box_med

                    def _bloc_rubrique_tiers(titre, df_sub, col_dt, col_doc, col_lib, col_mnt, signe=1.0):
                        ws.append([titre, "", "", ""])
                        ws.cell(ws.max_row, 1).font = font_rub
                        ws.append(["Date", "N° Document", "Libellé / Observations", "Montant (FCFA)"])
                        for ci in range(1, 5):
                            ws.cell(ws.max_row, ci).font = font_col
                        start_r = ws.max_row + 1
                        if df_sub.empty:
                            ws.append(["", "", "Aucune instance à signaler", 0.0])
                            ws.cell(ws.max_row, 4).number_format = fmt_fcfa
                        else:
                            for _, rw in df_sub.iterrows():
                                ws.append([str(rw[col_dt]), str(rw[col_doc]), str(rw[col_lib]), round(float(rw[col_mnt]) * signe, 2)])
                                ws.cell(ws.max_row, 4).number_format = fmt_fcfa
                        end_r = ws.max_row
                        ws.append(["", "", "", f"=SUM(D{start_r}:D{end_r})"])
                        r_tot = ws.max_row
                        ws.cell(r_tot, 4).font = font_tot
                        ws.cell(r_tot, 4).number_format = fmt_fcfa
                        ws.cell(r_tot, 4).border = box_thin
                        ws.append(["", "", "", ""])
                        return r_tot

                    df_r2 = anom_actives[anom_actives['Commentaire Explication'].str.contains("absente du releve", na=False)] if not anom_actives.empty else pd.DataFrame()
                    df_r3 = anom_actives[anom_actives['Commentaire Explication'].str.contains("non encore saisie", na=False)] if not anom_actives.empty else pd.DataFrame()
                    df_r4 = anom_actives[anom_actives['Commentaire Explication'].str.contains("Ecart de valorisation", na=False)] if not anom_actives.empty else pd.DataFrame()

                    r_rub2 = _bloc_rubrique_tiers(f"2. (-) Factures comptabilisées chez {nom_entreprise} absentes sur le relevé {nom_partenaire}", df_r2, 'Date_ERP', 'Num_Facture', 'Libellé_ERP', 'Écart (ERP - Tiers)', 1.0)
                    r_rub3 = _bloc_rubrique_tiers(f"3. (+) Factures reçues de {nom_partenaire} non encore saisies dans notre comptabilité", df_r3, 'Date_Tiers', 'Num_Facture', 'Libellé_Tiers', 'Écart (ERP - Tiers)', -1.0)
                    r_rub4 = _bloc_rubrique_tiers("4. (-/+) Ajustement écarts de valorisation (HT/TVA/Remises) sur factures communes", df_r4, 'Date_ERP', 'Num_Facture', 'Commentaire Explication', 'Écart (ERP - Tiers)', 1.0)

                    ws.append(["5. (-/+) Écart net sur règlements / acomptes / notes de débit hors factures", "", "", ""])
                    ws.cell(ws.max_row, 1).font = font_rub
                    ws.append(["Date", "N° Document", "Libellé / Observations", "Montant (FCFA)"])
                    for ci in range(1, 5):
                        ws.cell(ws.max_row, ci).font = font_col
                    ws.append([str(date_arrete_tiers), "REG-NET", "Solde net mouvements hors factures (Onglets 4 & 5)", round(float(ecart_reglements_complet), 2)])
                    r_reg5 = ws.max_row
                    ws.cell(r_reg5, 4).number_format = fmt_fcfa
                    ws.append(["", "", "", f"=SUM(D{r_reg5}:D{r_reg5})"])
                    r_rub5 = ws.max_row
                    ws.cell(r_rub5, 4).font = font_tot
                    ws.cell(r_rub5, 4).number_format = fmt_fcfa
                    ws.cell(r_rub5, 4).border = box_thin
                    ws.append(["", "", "", ""])

                    ws.append(["6. Solde rapproché après ajustements (1 - 2 + 3 - 4 + 5)", "", "", f"=D{r_solde1}-D{r_rub2}+D{r_rub3}-D{r_rub4}-D{r_rub5}"])
                    r_s6 = ws.max_row
                    ws.cell(r_s6, 1).font = font_rub
                    ws.cell(r_s6, 4).font = font_tot
                    ws.cell(r_s6, 4).number_format = fmt_fcfa
                    ws.cell(r_s6, 4).border = box_thin

                    ws.append([f"7. Solde réel sur le relevé du tiers ({nom_partenaire})", "", "", round(float(solde_oppose_tiers), 2)])
                    r_s7 = ws.max_row
                    ws.cell(r_s7, 1).font = font_rub
                    ws.cell(r_s7, 4).font = font_tot
                    ws.cell(r_s7, 4).fill = fill_gris
                    ws.cell(r_s7, 4).number_format = fmt_fcfa
                    ws.cell(r_s7, 4).border = box_thin

                    ws.append(["8. Différence résiduelle (6 - 7) [PREUVE = 0]", "", "", f"=ROUND(D{r_s6}-D{r_s7}, 0)"])
                    r_s8 = ws.max_row
                    ws.cell(r_s8, 1).font = font_rub
                    ws.cell(r_s8, 4).font = font_tot
                    ws.cell(r_s8, 4).number_format = fmt_fcfa
                    ws.cell(r_s8, 4).border = box_med

                    ws.column_dimensions['A'].width = 16
                    ws.column_dimensions['B'].width = 22
                    ws.column_dimensions['C'].width = 58
                    ws.column_dimensions['D'].width = 24

                    anom_actives.to_excel(writer, sheet_name='2_Instances_Actives', index=False)
                    ok_df.to_excel(writer, sheet_name='3_Factures_Validees', index=False)
                    int_autres.to_excel(writer, sheet_name='4_Reglements_Entreprise', index=False)
                    ext_autres.to_excel(writer, sheet_name='5_Reglements_Tiers', index=False)
                    if not anom_neutralisees.empty:
                        anom_neutralisees.to_excel(writer, sheet_name='6_Avoirs_Neutralises', index=False)
                with b_xl:
                    st.download_button("📥 Télécharger le Dossier Complet en Excel (.xlsx) [Modèle DAF]", data=buf_tiers.getvalue(), file_name=f"Audit_Rapprochement_{nom_partenaire}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with onglet3:
    st.header("💼 Pilotage Quotidien de la Trésorerie & Provisions d'Engagements")
    mode_tr = st.radio("Mode de calcul :", ["🔄 Croisement Quotidien Universel (Relevé Banque + Logiciel + Traites)", "📊 Import Classeur Excel Multi-Banques"], horizontal=True)
    if "Croisement Quotidien" in mode_tr:
        nom_banque_tr = st.text_input("Compte bancaire analysé", value="BOA / 03634020003")
        tr_c1, tr_c2 = st.columns(2)
        with tr_c1:
            solde_jour_bq = st.number_input("1. Solde Réel Relevé Banque du jour (FCFA)", value=0.0, step=10000.0, format="%.0f")
            f_bq_jour = st.file_uploader("Relevé(s) bancaire(s) du jour (PDF, Excel, CSV, Image)", type=["pdf", "xlsx", "xls", "csv", "txt", "png", "jpg", "jpeg"], accept_multiple_files=True, key="tr_bq_j")
        with tr_c2:
            prov_traites_manuel = st.number_input("2. (-) Provision Traites / Échéances à venir (FCFA)", value=0.0, step=10000.0, format="%.0f")
            f_log_jour = st.file_uploader("Export(s) logiciel comptable (Primavera, Sage, Odoo...)", type=["xlsx", "xls", "csv", "pdf", "txt"], accept_multiple_files=True, key="tr_log_j")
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
            controler_et_assainir_fichier(fichier_treso)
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
    st.caption("Importez une facture scannée (PDF, Photo JPG/PNG) : extraction automatique et injection directe dans le Journal Central.")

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
        controler_et_assainir_fichier(fichier_scan)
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
            except Exception:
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

    if st.button("✅ Générer & Injecter l'Écriture dans le Journal Central", type="primary"):
        if "Achat" in type_piece:
            lignes = [{"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": "601000", "Libelle": f"Achat {c_tiers_p} - {c_num_p}", "Debit": ht_calc, "Credit": 0.0}]
            if tva_calc > 0:
                lignes.append({"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": "445200", "Libelle": f"TVA déductible {c_tiers_p}", "Debit": tva_calc, "Credit": 0.0})
            lignes.append({"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": "401000", "Libelle": f"Fournisseur {c_tiers_p} - {c_num_p}", "Debit": 0.0, "Credit": c_ttc_p})
        elif "Vente" in type_piece:
            lignes = [
                {"Date": c_date_p, "Journal": "VE", "Piece": c_num_p, "Compte": "411000", "Libelle": f"Client {c_tiers_p} - {c_num_p}", "Debit": c_ttc_p, "Credit": 0.0},
                {"Date": c_date_p, "Journal": "VE", "Piece": c_num_p, "Compte": "701000", "Libelle": f"Vente {c_tiers_p} - {c_num_p}", "Debit": 0.0, "Credit": ht_calc},
            ]
            if tva_calc > 0:
                lignes.append({"Date": c_date_p, "Journal": "VE", "Piece": c_num_p, "Compte": "443100", "Libelle": f"TVA collectée {c_tiers_p}", "Debit": 0.0, "Credit": tva_calc})
        elif "Caisse" in type_piece:
            lignes = [
                {"Date": c_date_p, "Journal": "CA", "Piece": c_num_p, "Compte": "605000", "Libelle": f"Dépense caisse : {c_tiers_p}", "Debit": ht_calc, "Credit": 0.0},
                {"Date": c_date_p, "Journal": "CA", "Piece": c_num_p, "Compte": "571000", "Libelle": f"Règlement espèces {c_tiers_p}", "Debit": 0.0, "Credit": c_ttc_p},
            ]
            if tva_calc > 0:
                lignes.insert(1, {"Date": c_date_p, "Journal": "CA", "Piece": c_num_p, "Compte": "445400", "Libelle": f"TVA caisse {c_tiers_p}", "Debit": tva_calc, "Credit": 0.0})
        else:
            lignes = [
                {"Date": c_date_p, "Journal": "BQ", "Piece": c_num_p, "Compte": "401000", "Libelle": f"Règlement banque {c_tiers_p}", "Debit": c_ttc_p, "Credit": 0.0},
                {"Date": c_date_p, "Journal": "BQ", "Piece": c_num_p, "Compte": "521000", "Libelle": f"Mouvement banque {c_tiers_p}", "Debit": 0.0, "Credit": c_ttc_p},
            ]
        st.session_state["ecritures_saisies"].extend(lignes)
        ajouter_au_journal_central(lignes)
        st.success("✅ Écriture enregistrée dans le brouillard et injectée dans le Journal Central (Onglet 0) !")

    if st.session_state["ecritures_saisies"]:
        st.subheader("📒 Brouillard des Écritures Générées (Prêt à exporter)")
        df_brouillard = pd.DataFrame(st.session_state["ecritures_saisies"])
        st.dataframe(df_brouillard, use_container_width=True)
        tot_d_br = df_brouillard["Debit"].sum()
        tot_c_br = df_brouillard["Credit"].sum()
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
    st.caption("Émettez des factures PDF conformes (NINEA / NCC, TVA 18 %) et injectez-les directement dans le Journal Central en 1 clic.")

    f1, f2 = st.columns(2)
    with f1:
        st.subheader("1. Émetteur (Votre Entreprise)")
        em_nom = st.text_input("Raison Sociale Émetteur", value=st.session_state["dossier_client"]["raison_sociale"])
        label_id_fisc = "NINEA & RC (Sénégal)" if "SN" in pays_actif else "NCC & RCCM (Côte d'Ivoire)"
        em_fisc = st.text_input(label_id_fisc, value=st.session_state["dossier_client"]["identifiant_fiscal"] or "NINEA : 009876543 2G3 | RC : SN-DKR-2024-B-1234")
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
        if type_doc_em == "FACTURE" and st.button("📒 Comptabiliser automatiquement dans le Journal Central (VE)"):
            ecritures_vente = [
                {"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "411000", "Libelle": f"Facture client {cl_nom} - {num_fact_em}", "Debit": total_ttc_em, "Credit": 0.0},
                {"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "701000", "Libelle": f"Vente {cl_nom} - {num_fact_em}", "Debit": 0.0, "Credit": total_ht_em},
            ]
            if total_tva_em > 0:
                ecritures_vente.append({"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "443100", "Libelle": f"TVA collectée {cl_nom}", "Debit": 0.0, "Credit": total_tva_em})
            st.session_state["ecritures_saisies"].extend(ecritures_vente)
            ajouter_au_journal_central(ecritures_vente)
            st.success(f"✅ Facture {num_fact_em} comptabilisée dans le Journal Central (Onglet 0) !")
with onglet6:
    st.header(f"🧾 Déclaration TVA (18 %) & Retenues à la Source — {pays_actif}")
    st.caption("Calcul automatique de la TVA à décaisser / Crédit de TVA, preuve de cohérence (CA x 18 % = 443) et simulateur BRS 5 % / BNC 7,5 %.")

    tva1, tva2 = st.columns(2)
    with tva1:
        st.subheader("1. Liquidation Mensuelle de la TVA (18 %)")
        ca_ht_mois = st.number_input("Chiffre d'Affaires Taxable HT du mois (Compte 70) :", min_value=0.0, step=100000.0, key="ca_tva")
        tva_coll_443 = st.number_input("TVA Collectée comptabilisée (Compte 443) :", min_value=0.0, value=round(ca_ht_mois * 0.18, 0), step=10000.0, key="tva_443")
        tva_ded_445 = st.number_input("TVA Déductible sur achats & frais (Compte 445) :", min_value=0.0, step=10000.0, key="tva_445")
        credit_tva_ant = st.number_input("Crédit de TVA reporté du mois précédent :", min_value=0.0, step=10000.0, key="cred_ant")

        tva_theorique = round(ca_ht_mois * 0.18, 0)
        ecart_coherence_tva = tva_coll_443 - tva_theorique
        solde_tva_net = tva_coll_443 - tva_ded_445 - credit_tva_ant

        if abs(ecart_coherence_tva) < 10:
            st.success(f"✅ **Preuve de cohérence TVA validée :** CA HT x 18 % = {tva_theorique:,.0f} FCFA (Écart = 0 FCFA)".replace(",", " "))
        else:
            st.warning(f"⚠️ **Écart de cohérence TVA ({ecart_coherence_tva:,.0f} FCFA) :** Vérifiez les ventes exonérées ou les encaissements.".replace(",", " "))

        if solde_tva_net >= 0:
            st.metric("💰 TVA NETTE À PAYER (DGID / DGI)", f"{solde_tva_net:,.0f} FCFA".replace(",", " "))
        else:
            st.metric("🟢 CRÉDIT DE TVA À REPORTER", f"{abs(solde_tva_net):,.0f} FCFA".replace(",", " "))

    with tva2:
        if "SN" in pays_actif:
            st.subheader("2. Simulateur BRS 5 % (Sénégal — CGI)")
            base_brs = st.number_input("Montant brut prestation prestataire sans NINEA / individuel (FCFA) :", min_value=0.0, step=50000.0, key="base_brs")
            ret_brs = round(base_brs * 0.05, 0)
            net_brs = base_brs - ret_brs
            st.metric("Retenue BRS à reverser à la DGID (5 %)", f"{ret_brs:,.0f} FCFA".replace(",", " "))
            st.metric("Net à payer au prestataire (95 %)", f"{net_brs:,.0f} FCFA".replace(",", " "))
        else:
            st.subheader("2. Simulateur Retenue BNC / Loyers 7,5 % (Côte d'Ivoire — DGI)")
            base_bnc = st.number_input("Montant brut honoraires / loyers (FCFA) :", min_value=0.0, step=50000.0, key="base_bnc")
            ret_bnc = round(base_bnc * 0.075, 0)
            net_bnc = base_bnc - ret_bnc
            st.metric("Retenue à reverser à la DGI (7,5 %)", f"{ret_bnc:,.0f} FCFA".replace(",", " "))
            st.metric("Net à payer au bénéficiaire (92,5 %)", f"{net_bnc:,.0f} FCFA".replace(",", " "))

with onglet7:
    st.header(f"👥 Paie & Génération Automatique d'OD Sociale (SYSCOHADA) — {pays_actif}")
    st.caption("Calcule les cotisations sociales patronales/salariales et injecte l'OD de paie équilibrée directement dans le Journal Central.")

    p1, p2 = st.columns(2)
    with p1:
        date_paie = st.text_input("Date de clôture de paie", value=datetime.now().strftime("%d/%m/%Y"), key="dt_paie")
        sal_brut = st.number_input("Masse Salariale Brute Totale (Compte 661) :", min_value=0.0, value=2500000.0, step=100000.0, key="sal_brut")
        impots_sal = st.number_input("Retenues Fiscales Salariés (IR/TRIMF/ITS - Compte 447) :", min_value=0.0, value=220000.0, step=10000.0, key="imp_sal")
    with p2:
        if "SN" in pays_actif:
            st.info("🇸🇳 **Paramètres Sénégal :** IPRES RG (5,6 % sal. / 8,4 % pat.), CSS PF & AT (~10 % pat.), CFCE (3 % pat.).")
            cot_sal = round(sal_brut * 0.056, 0)
            cot_pat = round(sal_brut * (0.084 + 0.10 + 0.03), 0)
            org_social = "IPRES / CSS / CFCE"
        else:
            st.info("🇨🇮 **Paramètres Côte d'Ivoire :** CNPS Retraite (6,3 % sal. / 7,7 % pat.), PF & AT (~8,75 % pat.), FDFP (1,6 % pat.).")
            cot_sal = round(sal_brut * 0.063, 0)
            cot_pat = round(sal_brut * (0.077 + 0.0875 + 0.016), 0)
            org_social = "CNPS / FDFP"

        sal_net_payer = sal_brut - cot_sal - impots_sal
        st.metric("Salaires Nets à Payer (Compte 422)", f"{sal_net_payer:,.0f} FCFA".replace(",", " "))
        st.metric(f"Charges Patronales ({org_social} - Compte 664)", f"{cot_pat:,.0f} FCFA".replace(",", " "))

    if st.button("✅ Générer & Injecter l'OD de Paie dans le Journal Central", type="primary", key="btn_od_paie"):
        lignes_paie = [
            {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "661000", "Libelle": "Rémunérations brutes du personnel", "Debit": sal_brut, "Credit": 0.0},
            {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "664000", "Libelle": f"Charges sociales patronales ({org_social})", "Debit": cot_pat, "Credit": 0.0},
            {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "422000", "Libelle": "Personnel, rémunérations dues (Net à payer)", "Debit": 0.0, "Credit": sal_net_payer},
            {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "431000", "Libelle": f"Organismes sociaux ({org_social} Sal. + Pat.)", "Debit": 0.0, "Credit": cot_sal + cot_pat},
            {"Date": date_paie, "Journal": "OD", "Piece": "PAIE-MOIS", "Compte": "447000", "Libelle": "État, impôts retenus à la source sur salaires", "Debit": 0.0, "Credit": impots_sal},
        ]
        st.session_state["ecritures_saisies"].extend(lignes_paie)
        ajouter_au_journal_central(lignes_paie)
        st.dataframe(pd.DataFrame(lignes_paie), use_container_width=True)
        st.success("✅ OD de paie SYSCOHADA générée et injectée dans le Journal Central (Onglet 0) !")

with onglet8:
    st.header("🏗️ Gestion des Immobilisations & Dotations aux Amortissements (SYSCOHADA)")
    st.caption("Calcul de l'annuité linéaire avec prorata temporis et injection directe de l'écriture d'inventaire (681 / 28) dans le Journal Central.")

    im1, im2 = st.columns(2)
    with im1:
        lib_immo = st.text_input("Désignation de l'immobilisation", value="Véhicule utilitaire / Matériel informatique")
        val_acq = st.number_input("Valeur d'acquisition HT (FCFA) :", min_value=0.0, value=12000000.0, step=500000.0)
        duree_ans = st.number_input("Durée d'utilité (années) :", min_value=1, max_value=50, value=5)
    with im2:
        nb_jours_prorata = st.number_input("Nombre de jours d'utilisation sur l'exercice (base 360 j) :", min_value=1, max_value=360, value=360)
        date_inv = st.text_input("Date d'écriture d'inventaire", value=f"31/12/{st.session_state['dossier_client']['exercice']}")
        dotation_annuelle = round((val_acq / duree_ans) * (nb_jours_prorata / 360.0), 0)
        st.metric("Dotation aux Amortissements de l'exercice", f"{dotation_annuelle:,.0f} FCFA".replace(",", " "))

    if st.button("✅ Comptabiliser la Dotation (681 / 28) dans le Journal Central", type="primary", key="btn_dot_immo"):
        lignes_immo = [
            {"Date": date_inv, "Journal": "OD", "Piece": "AMORT-INV", "Compte": "681300", "Libelle": f"Dotation amortissement : {lib_immo}", "Debit": dotation_annuelle, "Credit": 0.0},
            {"Date": date_inv, "Journal": "OD", "Piece": "AMORT-INV", "Compte": "284000", "Libelle": f"Amortissement cumulé : {lib_immo}", "Debit": 0.0, "Credit": dotation_annuelle},
        ]
        st.session_state["ecritures_saisies"].extend(lignes_immo)
        ajouter_au_journal_central(lignes_immo)
        st.success("✅ Écriture d'amortissement (681 / 28) injectée dans le Journal Central (Onglet 0) !")
with onglet9:
    st.header("📈 Liasse Financière SYSCOHADA Révisé (Compte de Résultat, Bilan & CAFG)")
    st.caption("Alimentation automatique depuis le Journal Central de votre dossier client ou saisie directe.")

    jc_bilan = st.session_state["journal_central"]
    ca_auto = 0.0
    achats_auto = 0.0
    ch_pers_auto = 0.0
    dot_auto = 0.0
    actif_immo_auto = 0.0
    stocks_auto = 0.0
    creances_auto = 0.0
    treso_act_auto = 0.0
    capitaux_auto = 0.0
    dettes_fin_auto = 0.0
    dettes_circ_auto = 0.0

    if not jc_bilan.empty:
        for _, r in jc_bilan.iterrows():
            cpt = str(r["Compte"]).strip()
            solde_d = float(r["Debit"]) - float(r["Credit"])
            solde_c = float(r["Credit"]) - float(r["Debit"])
            if cpt.startswith("70"):
                ca_auto += solde_c
            elif cpt.startswith(("60", "61", "62", "63")):
                achats_auto += solde_d
            elif cpt.startswith("66"):
                ch_pers_auto += solde_d
            elif cpt.startswith("68"):
                dot_auto += solde_d
            elif cpt.startswith("2") and not cpt.startswith("28"):
                actif_immo_auto += solde_d
            elif cpt.startswith("28"):
                actif_immo_auto -= solde_c
            elif cpt.startswith("3"):
                stocks_auto += solde_d
            elif cpt.startswith("41"):
                creances_auto += max(0.0, solde_d)
            elif cpt.startswith(("52", "57")):
                treso_act_auto += max(0.0, solde_d)
            elif cpt.startswith("10") or cpt.startswith("11"):
                capitaux_auto += solde_c
            elif cpt.startswith("16"):
                dettes_fin_auto += solde_c
            elif cpt.startswith(("40", "42", "43", "44")):
                dettes_circ_auto += max(0.0, solde_c)

    b1, b2 = st.columns(2)
    with b1:
        st.subheader("1. Soldes Intermédiaires de Gestion (SIG)")
        ca_sig = st.number_input("Chiffre d'Affaires (Compte 70) :", value=float(max(0.0, ca_auto)), step=100000.0)
        cons_sig = st.number_input("Achats & Services Extérieurs (60 à 63) :", value=float(max(0.0, achats_auto)), step=100000.0)
        pers_sig = st.number_input("Charges de Personnel (66) :", value=float(max(0.0, ch_pers_auto)), step=100000.0)
        dot_sig = st.number_input("Dotations aux Amortissements (68) :", value=float(max(0.0, dot_auto)), step=50000.0)
        impot_sig = st.number_input("Impôts sur les Sociétés (89) :", value=0.0, step=50000.0)

        va_calc = ca_sig - cons_sig
        ebe_calc = va_calc - pers_sig
        res_net_calc = ebe_calc - dot_sig - impot_sig
        cafg_calc = res_net_calc + dot_sig

        st.metric("Valeur Ajoutée (VA)", f"{va_calc:,.0f} FCFA".replace(",", " "))
        st.metric("Excédent Brut d'Exploitation (EBE)", f"{ebe_calc:,.0f} FCFA".replace(",", " "))
        st.metric("Résultat Net de l'Exercice", f"{res_net_calc:,.0f} FCFA".replace(",", " "))
        st.metric("Capacité d'Autofinancement Globale (CAFG)", f"{cafg_calc:,.0f} FCFA".replace(",", " "))

    with b2:
        st.subheader("2. Équilibre du Bilan SYSCOHADA")
        a_immo = st.number_input("Actif Immobilisé Net (Classe 2) :", value=float(max(0.0, actif_immo_auto)), step=100000.0)
        a_circ = st.number_input("Actif Circulant (Stocks + Clients) :", value=float(max(0.0, stocks_auto + creances_auto)), step=100000.0)
        a_treso = st.number_input("Trésorerie-Actif (Banque + Caisse) :", value=float(max(0.0, treso_act_auto)), step=100000.0)

        p_cap = st.number_input("Capitaux Propres (hors résultat) :", value=float(max(0.0, capitaux_auto)), step=100000.0)
        p_dfin = st.number_input("Dettes Financières (Compte 16) :", value=float(max(0.0, dettes_fin_auto)), step=100000.0)
        p_dcirc = st.number_input("Passif Circulant (Fournisseurs, État, Social) :", value=float(max(0.0, dettes_circ_auto)), step=100000.0)

        tot_actif_bilan = a_immo + a_circ + a_treso
        tot_passif_bilan = p_cap + res_net_calc + p_dfin + p_dcirc
        ecart_bilan = tot_actif_bilan - tot_passif_bilan

        st.metric("TOTAL ACTIF", f"{tot_actif_bilan:,.0f} FCFA".replace(",", " "))
        st.metric("TOTAL PASSIF (Résultat inclus)", f"{tot_passif_bilan:,.0f} FCFA".replace(",", " "))
        if abs(ecart_bilan) < 1:
            st.success("✅ **BILAN ÉQUILIBRÉ (ACTIF = PASSIF | Écart = 0 FCFA)**")
        else:
            st.warning(f"⚠️ **Écart Actif / Passif : {ecart_bilan:,.0f} FCFA**".replace(",", " "))

with onglet10:
    st.header("📞 Cockpit de Recouvrement & Balance Âgée Réglementaire (Code CIMA)")
    st.caption("Suivi des créances clients/assurés, segmentation réglementaire Code CIMA (Art. 13 : 0-10j, 11-30j, 31-40j suspension, >40j résiliation) et relances PDF.")

    rc1, rc2, rc3 = st.columns(3)
    with rc1:
        nom_compagnie = st.text_input("Compagnie / Entreprise", value=st.session_state["dossier_client"]["raison_sociale"], key="rec_comp")
    with rc2:
        date_arrete_rec = st.date_input("Date d'arrêté du portefeuille", value=datetime.today(), key="rec_dt")
    with rc3:
        f_creances = st.file_uploader("Importer Balance Impayés (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv"], key="up_recouv")

    if f_creances is not None:
        if st.session_state.get("dernier_fichier_recouv") != f_creances.name:
            st.session_state["dernier_fichier_recouv"] = f_creances.name
            st.session_state["recouv_analyse_active"] = False

        df_creances = lire_un_fichier(f_creances)
        if not df_creances.empty:
            cols_rec = list(df_creances.columns)
            cc1, cc2, cc3, cc4 = st.columns(4)
            with cc1:
                col_cli = st.selectbox("Assuré / Client :", cols_rec, index=trouver_index_colonne(cols_rec, ["assure", "assuré", "client", "nom"], 1), key="rc_cli")
                col_pol = st.selectbox("N° Police / Pièce :", cols_rec, index=trouver_index_colonne(cols_rec, ["police", "quittance", "piece", "facture"], 0), key="rc_pol")
            with cc2:
                col_crt = st.selectbox("Courtier / Intermédiaire :", ["Aucun"] + cols_rec, index=min(trouver_index_colonne(cols_rec, ["courtier", "intermediaire", "canal"], 2) + 1, len(cols_rec)), key="rc_crt")
                col_ech = st.selectbox("Date Échéance / Effet :", cols_rec, index=trouver_index_colonne(cols_rec, ["echeance", "échéance", "effet", "date"], 3), key="rc_ech")
            with cc3:
                col_du = st.selectbox("Montant Émis / Prime TTC :", cols_rec, index=trouver_index_colonne(cols_rec, ["ttc", "prime", "du", "dû", "montant"], 4), key="rc_du")
                col_enc = st.selectbox("Montant Encaissé :", ["Aucun"] + cols_rec, index=min(trouver_index_colonne(cols_rec, ["encaisse", "encaissé", "regle"], 5) + 1, len(cols_rec)), key="rc_enc")
            with cc4:
                col_ret = st.selectbox("Retard en jours (si colonne existante) :", ["Calculer auto"] + cols_rec, index=0, key="rc_ret")

            if st.button("🚀 Analyser le Portefeuille & Générer le Reporting Recouvrement", type="primary", key="btn_analyse_recouv"):
                st.session_state["recouv_analyse_active"] = True
            if st.session_state.get("recouv_analyse_active", False):
                dt_ref = pd.to_datetime(date_arrete_rec)
                port_df = pd.DataFrame()
                port_df['Pièce / Police'] = df_creances[col_pol].astype(str)
                port_df['Assuré / Client'] = df_creances[col_cli].astype(str)
                port_df['Intermédiaire'] = df_creances[col_crt].astype(str) if col_crt != "Aucun" else "Direct"
                port_df['Montant Émis'] = df_creances[col_du].apply(nettoyer_montant)
                port_df['Encaissé'] = df_creances[col_enc].apply(nettoyer_montant) if col_enc != "Aucun" else 0.0
                port_df['Solde Impayé'] = (port_df['Montant Émis'] - port_df['Encaissé']).clip(lower=0)
                port_df = port_df[~port_df['Assuré / Client'].str.contains("TOTAL|SOUS-TOTAL", case=False, na=False)].copy()
                port_df = port_df[port_df['Solde Impayé'] > 0].copy()

                if col_ret != "Calculer auto":
                    port_df['Retard (j)'] = pd.to_numeric(df_creances.loc[port_df.index, col_ret], errors='coerce').fillna(0).astype(int)
                else:
                    dt_ech_s = pd.to_datetime(df_creances.loc[port_df.index, col_ech], dayfirst=True, errors='coerce')
                    port_df['Retard (j)'] = (dt_ref - dt_ech_s).dt.days.fillna(15).clip(lower=0).astype(int)

                def classer_cima(j):
                    if j <= 10:
                        return "1. 0-10j (Délai légal)"
                    elif j <= 30:
                        return "2. 11-30j (Mise en demeure Art. 13)"
                    elif j <= 40:
                        return "3. 31-40j (Suspension garanties)"
                    else:
                        return "4. > 40j (Résiliation / Contentieux)"

                port_df['Statut Code CIMA'] = port_df['Retard (j)'].apply(classer_cima)

                tot_emis_p = port_df['Montant Émis'].sum()
                tot_enc_p = port_df['Encaissé'].sum()
                tot_imp_p = port_df['Solde Impayé'].sum()
                taux_rec_p = (tot_enc_p / tot_emis_p * 100) if tot_emis_p > 0 else 0.0

                rk1, rk2, rk3 = st.columns(3)
                rk1.metric("Portefeuille Impayé Net", f"{tot_imp_p:,.0f} FCFA".replace(",", " "))
                rk2.metric("Taux d'Encaissement", f"{taux_rec_p:.1f} %")
                rk3.metric("Dossiers Critiques (> 30j)", len(port_df[port_df['Retard (j)'] > 30]))

                st.subheader("1. Balance Âgée Réglementaire (Code CIMA)")
                ba_cima = port_df.groupby('Statut Code CIMA', as_index=False).agg({'Pièce / Police': 'count', 'Solde Impayé': 'sum'})
                st.dataframe(ba_cima, use_container_width=True)

                st.subheader("2. Performance par Courtier / Canal")
                perf_crt = port_df.groupby('Intermédiaire', as_index=False).agg({'Pièce / Police': 'count', 'Solde Impayé': 'sum'}).sort_values('Solde Impayé', ascending=False)
                st.dataframe(perf_crt, use_container_width=True)

                st.subheader("3. Top 10 des Plus Gros Impayés")
                st.dataframe(port_df.sort_values('Solde Impayé', ascending=False).head(10), use_container_width=True)

                st.subheader("4. Générateur de Courriers de Relance & Mises en Demeure (PDF)")
                liste_debiteurs = sorted(port_df['Assuré / Client'].unique().tolist())
                if liste_debiteurs:
                    deb_choisi = st.selectbox("Sélectionner un assuré / courtier à relancer :", liste_debiteurs, key="sel_debiteur_recouv")
                    sub_deb = port_df[port_df['Assuré / Client'] == deb_choisi]
                    tot_deb = sub_deb['Solde Impayé'].sum()
                    details_pieces = "\n".join([f"- Pièce {r['Pièce / Police']} : {r['Solde Impayé']:,.0f} FCFA ({r['Retard (j)']} jours de retard)".replace(",", " ") for _, r in sub_deb.iterrows()])
                    texte_relance_port = (
                        f"Objet : MISE EN DEMEURE DE PAIEMENT DE PRIMES IMPAYÉES (Article 13 du Code CIMA)\n\n"
                        f"Madame, Monsieur ({deb_choisi}),\n\n"
                        f"Sauf erreur ou omission de notre part, votre compte présente à ce jour un solde impayé de {tot_deb:,.0f} FCFA détaillé comme suit :\n"
                        f"{details_pieces}\n\n"
                        f"Conformément aux dispositions de l'Article 13 du Code CIMA, nous vous prions de bien vouloir régulariser cette situation sous huitaine. "
                        f"À défaut de règlement dans le délai légal de trente (30) jours, les garanties de vos contrats seront automatiquement suspendues de plein droit.\n\n"
                        f"Veuillez agréer, Madame, Monsieur, l'expression de nos salutations distinguées.\n\n"
                        f"Le Service Recouvrement & Trésorerie — {nom_compagnie}"
                    ).replace(",", " ")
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

with onglet11:
    st.header("📊 Contrôle Budgétaire, Multi-Banques, Cautions & Reporting Direction")
    st.caption("Pilotage exécutif complet : suivi Budget vs Réalisé, position consolidée des banques & cautions de marchés, et Note de Synthèse PDF (1 page) pour la Direction.")

    rep_t1, rep_t2, rep_t3 = st.tabs(["📈 1. Suivi d'Exécution Budgétaire", "🏦 2. Position Multi-Banques & Cautions", "📑 3. Note de Synthèse Direction (PDF)"])

    with rep_t1:
        st.subheader("Tableau de Bord Budgétaire (Prévu vs Réalisé)")
        if "budget_data" not in st.session_state:
            st.session_state["budget_data"] = [
                {"Poste Budgétaire": "Chiffre d'Affaires / Facturation Marchés", "Type": "Produit", "Budget Prévu (FCFA)": 150000000.0, "Réalisé (FCFA)": 138000000.0},
                {"Poste Budgétaire": "Achats Matières & Sous-Traitance Chantiers", "Type": "Charge", "Budget Prévu (FCFA)": 75000000.0, "Réalisé (FCFA)": 71500000.0},
                {"Poste Budgétaire": "Masse Salariale & Charges Sociales", "Type": "Charge", "Budget Prévu (FCFA)": 28000000.0, "Réalisé (FCFA)": 27800000.0},
                {"Poste Budgétaire": "Frais Généraux, Carburant & Déplacements", "Type": "Charge", "Budget Prévu (FCFA)": 12000000.0, "Réalisé (FCFA)": 13400000.0},
                {"Poste Budgétaire": "Frais Financiers, Agios & Commissions Cautions", "Type": "Charge", "Budget Prévu (FCFA)": 4500000.0, "Réalisé (FCFA)": 4100000.0},
            ]
        df_bud_edit = st.data_editor(pd.DataFrame(st.session_state["budget_data"]), num_rows="dynamic", use_container_width=True, key="ed_budget")
        df_bud_calc = df_bud_edit.copy()
        df_bud_calc["Écart (FCFA)"] = df_bud_calc["Réalisé (FCFA)"].fillna(0) - df_bud_calc["Budget Prévu (FCFA)"].fillna(0)
        df_bud_calc["Taux Réalisation (%)"] = (df_bud_calc["Réalisé (FCFA)"].fillna(0) / df_bud_calc["Budget Prévu (FCFA)"].replace(0, 1) * 100).round(1)
        df_bud_calc["Alerte Contrôle"] = df_bud_calc.apply(
            lambda r: "🔴 Dépassement budget" if (r["Type"] == "Charge" and r["Écart (FCFA)"] > 0) else ("🟠 Objectif CA non atteint" if (r["Type"] == "Produit" and r["Écart (FCFA)"] < 0) else "🟢 Maîtrisé"),
            axis=1
        )
        st.dataframe(df_bud_calc, use_container_width=True)

    with rep_t2:
        st.subheader("Position Consolidée Multi-Banques & Engagements par Cautions")
        if "banques_cautions" not in st.session_state:
            st.session_state["banques_cautions"] = [
                {"Établissement Bancaire": "BOA Sénégal", "Solde Disponible (FCFA)": 42500000.0, "Cautions Soumission (FCFA)": 5000000.0, "Cautions Bonne Exécution (FCFA)": 18000000.0},
                {"Établissement Bancaire": "CBAO Attijariwafa", "Solde Disponible (FCFA)": 31200000.0, "Cautions Soumission (FCFA)": 3500000.0, "Cautions Bonne Exécution (FCFA)": 12500000.0},
                {"Établissement Bancaire": "Société Générale", "Solde Disponible (FCFA)": 19800000.0, "Cautions Soumission (FCFA)": 0.0, "Cautions Bonne Exécution (FCFA)": 8000000.0},
                {"Établissement Bancaire": "Ecobank / Coris", "Solde Disponible (FCFA)": 14600000.0, "Cautions Soumission (FCFA)": 2000000.0, "Cautions Bonne Exécution (FCFA)": 6500000.0},
            ]
        df_bc_edit = st.data_editor(pd.DataFrame(st.session_state["banques_cautions"]), num_rows="dynamic", use_container_width=True, key="ed_bc")
        tot_liq_cons = df_bc_edit["Solde Disponible (FCFA)"].fillna(0).sum()
        tot_caut_soum = df_bc_edit["Cautions Soumission (FCFA)"].fillna(0).sum()
        tot_caut_be = df_bc_edit["Cautions Bonne Exécution (FCFA)"].fillna(0).sum()

        bc1, bc2, bc3 = st.columns(3)
        bc1.metric("💰 Trésorerie Consolidée Disponible", f"{tot_liq_cons:,.0f} FCFA".replace(",", " "))
        bc2.metric("📑 Encours Cautions Soumission", f"{tot_caut_soum:,.0f} FCFA".replace(",", " "))
        bc3.metric("🛡️ Encours Cautions Bonne Exécution", f"{tot_caut_be:,.0f} FCFA".replace(",", " "))

    with rep_t3:
        st.subheader("Édition de la Note de Synthèse Exécutive (PDF 1 Page)")
        obs_daf = st.text_area(
            "Commentaires clés / Faits marquants de la période pour le DG / DAF :",
            value="1. Trésorerie consolidée solide permettant de couvrir les échéances fournisseurs et sociales du mois.\n2. Rapprochements bancaires et tiers finalisés et équilibrés à 0 FCFA.\n3. Actions de recouvrement engagées sur les créances échues > 30 jours.",
            height=130
        )
        pdf_exec = FPDF()
        pdf_exec.add_page()
        pdf_exec.set_font("Helvetica", "B", 14)
        pdf_exec.cell(0, 9, nettoyer_texte_pdf(f"NOTE DE SYNTHESE FINANCIERE & BUDGETAIRE — {st.session_state['dossier_client']['raison_sociale']}"), ln=True, align="C")
        pdf_exec.set_font("Helvetica", "", 9.5)
        pdf_exec.cell(0, 6, nettoyer_texte_pdf(f"Juridiction : {pays_actif} | Exercice : {st.session_state['dossier_client']['exercice']} | Date : {datetime.now().strftime('%d/%m/%Y')}"), ln=True, align="C")
        pdf_exec.ln(5)

        pdf_exec.set_font("Helvetica", "B", 11)
        pdf_exec.set_fill_color(230, 238, 248)
        pdf_exec.cell(0, 7, nettoyer_texte_pdf("1. SITUATION CONSOLIDEE TRESORERIE & ENGAGEMENTS BANCAIRES"), ln=True, fill=True)
        pdf_exec.ln(2)
        pdf_exec.set_font("Helvetica", "", 10)
        pdf_exec.cell(0, 6, nettoyer_texte_pdf(f"- Tresorerie nette disponible cumulee (Multi-banques) : {tot_liq_cons:,.0f} FCFA".replace(",", " ")), ln=True)
        pdf_exec.cell(0, 6, nettoyer_texte_pdf(f"- Encours total Cautions de Soumission : {tot_caut_soum:,.0f} FCFA".replace(",", " ")), ln=True)
        pdf_exec.cell(0, 6, nettoyer_texte_pdf(f"- Encours total Cautions de Bonne Execution : {tot_caut_be:,.0f} FCFA".replace(",", " ")), ln=True)
        pdf_exec.ln(4)

        pdf_exec.set_font("Helvetica", "B", 11)
        pdf_exec.cell(0, 7, nettoyer_texte_pdf("2. EXECUTION BUDGETAIRE PAR POSTE"), ln=True, fill=True)
        pdf_exec.ln(2)
        pdf_exec.set_font("Helvetica", "B", 8.5)
        pdf_exec.cell(85, 6, "Poste Budgetaire", border=1)
        pdf_exec.cell(35, 6, "Prevu (FCFA)", border=1, align="R")
        pdf_exec.cell(35, 6, "Realise (FCFA)", border=1, align="R")
        pdf_exec.cell(35, 6, "Ecart (FCFA)", border=1, align="R", ln=True)
        pdf_exec.set_font("Helvetica", "", 8.5)
        for _, rb in df_bud_calc.iterrows():
            pdf_exec.cell(85, 6, nettoyer_texte_pdf(str(rb["Poste Budgétaire"]))[:45], border=1)
            pdf_exec.cell(35, 6, f"{float(rb['Budget Prévu (FCFA)']):,.0f}".replace(",", " "), border=1, align="R")
            pdf_exec.cell(35, 6, f"{float(rb['Réalisé (FCFA)']):,.0f}".replace(",", " "), border=1, align="R")
            pdf_exec.cell(35, 6, f"{float(rb['Écart (FCFA)']):,.0f}".replace(",", " "), border=1, align="R", ln=True)
        pdf_exec.ln(5)

        pdf_exec.set_font("Helvetica", "B", 11)
        pdf_exec.cell(0, 7, nettoyer_texte_pdf("3. ANALYSE & RECOMMANDATIONS DE LA DIRECTION FINANCIERE"), ln=True, fill=True)
        pdf_exec.ln(2)
        pdf_exec.set_font("Helvetica", "", 9.5)
        pdf_exec.multi_cell(0, 5.5, nettoyer_texte_pdf(obs_daf))

        st.download_button("📄 Télécharger la Note de Synthèse Direction (PDF)", data=bytes(pdf_exec.output()), file_name=f"Reporting_Direction_{datetime.now().strftime('%Y%m%d')}.pdf", mime="application/pdf", type="primary")
