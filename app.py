import streamlit as st
import pandas as pd
import pdfplumber
from fpdf import FPDF
import re
import io
import time
from datetime import datetime, timedelta

st.set_page_config(page_title="ERP Financier & Comptable SYSCOHADA", page_icon="📊", layout="wide")

# ==============================================================================
# 0. DESIGN EXÉCUTIF MODERNE & BOUCLIER ANTI-COPIE
# ==============================================================================
st.markdown("""
<style>
    #MainMenu {visibility: hidden;}
    header {visibility: hidden;}
    footer {visibility: hidden;}
    .stDeployButton {display:none;}
    .stApp { background-color: #F4F7FB; }
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0F2537 0%, #1B3B5A 100%);
        color: #FFFFFF;
    }
    section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] .stMarkdown, section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 {
        color: #F0F4F8 !important;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border-left: 5px solid #1B4F72;
        padding: 14px 18px;
        border-radius: 8px;
        box-shadow: 0 2px 8px rgba(15, 37, 55, 0.07);
    }
    .banniere-titre {
        background: linear-gradient(90deg, #0F2537 0%, #1F618D 65%, #D4AC0D 100%);
        padding: 18px 24px;
        border-radius: 10px;
        color: white;
        margin-bottom: 16px;
        box-shadow: 0 4px 12px rgba(15, 37, 55, 0.15);
    }
    .banniere-titre h1 { color: #FFFFFF !important; font-size: 1.65rem; margin: 0; }
    .banniere-titre p { color: #EAECEE; margin: 4px 0 0 0; font-size: 0.92rem; }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 1. BOUCLIER CYBERSÉCURITÉ & AUTHENTIFICATION
# ==============================================================================
MOT_DE_PASSE_ACCES = st.secrets["MOT_DE_PASSE"]

for k, v in [("authentifie", False), ("tentatives_echec", 0), ("blocage_jusqua", 0.0), ("derniere_activite", time.time()), ("audit_securite", [])]:
    if k not in st.session_state:
        st.session_state[k] = v

def log_securite(action, detail, statut="INFO"):
    st.session_state["audit_securite"].append({"Horodatage": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "Statut": statut, "Action": action, "Détail": detail})

def vider_memoire_securisee():
    for k in list(st.session_state.keys()):
        if k not in {"tentatives_echec", "blocage_jusqua", "audit_securite"}:
            del st.session_state[k]
    st.session_state["authentifie"] = False

if st.session_state["authentifie"] and (time.time() - st.session_state["derniere_activite"] > 1800):
    log_securite("TIMEOUT", "Session verrouillée après 30 min d'inactivité", "ALERTE")
    vider_memoire_securisee()
    st.rerun()

st.session_state["derniere_activite"] = time.time()

if not st.session_state["authentifie"]:
    st.markdown('<div class="banniere-titre"><h1>🛡️ Portail Sécurisé — ERP Financier, Comptable & Audit SYSCOHADA</h1><p>Architecture Modulaire Protégée • Pare-feu Anti-Intrusion Actif</p></div>', unsafe_allow_html=True)
    if time.time() < st.session_state["blocage_jusqua"]:
        st.error(f"⛔ Pare-feu activé : patientez {int(st.session_state['blocage_jusqua'] - time.time())} seconde(s).")
        st.stop()
    mdp_saisi = st.text_input("Clé d'accès confidentielle :", type="password")
    if st.button("🔐 Ouvrir ma Session Sécurisée", type="primary"):
        if mdp_saisi == MOT_DE_PASSE_ACCES:
            st.session_state["authentifie"] = True
            st.session_state["tentatives_echec"] = 0
            log_securite("CONNEXION", "Authentification réussie", "OK")
            st.rerun()
        else:
            st.session_state["tentatives_echec"] += 1
            log_securite("INTRUSION_BLOQUEE", f"Tentative invalide (#{st.session_state['tentatives_echec']})", "ALERTE")
            if st.session_state["tentatives_echec"] >= 3:
                st.session_state["blocage_jusqua"] = time.time() + 60
            st.error("❌ Clé incorrecte.")
    st.stop()

# ==============================================================================
# 2. MULTI-DOSSIERS CLIENTS & DÉTECTION AUTO D'IDENTITÉ SUR DOCUMENTS
# ==============================================================================
def nouveau_dossier_vierge(nom="PME Client Démo", ninea="", rccm="", adresse="", contact=""):
    return {
        "fiche": {
            "raison_sociale": nom,
            "secteur": "Commerce / BTP / Services (Droit OHADA)",
            "regime_depart": "Reprise comptabilité existante (Balance)",
            "identifiant_fiscal": ninea,
            "rccm": rccm,
            "adresse": adresse,
            "contact": contact,
            "exercice": "2026",
            "date_reprise": datetime.today().strftime("%Y-%m-%d")
        },
        "journal": pd.DataFrame(columns=["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit", "Mode_Tresorerie"]),
        "titres": pd.DataFrame(columns=["Type", "Piece", "Tiers", "Date_Emission", "Date_Echeance", "Montant_TTC", "Montant_Regle", "Reste_A_Payer", "Statut"])
    }

if "portefeuille_dossiers" not in st.session_state:
    st.session_state["portefeuille_dossiers"] = {"PME Client Démo": nouveau_dossier_vierge("PME Client Démo")}
if "dossier_actif_nom" not in st.session_state:
    st.session_state["dossier_actif_nom"] = "PME Client Démo"
if "proposition_nouveau_dossier" not in st.session_state:
    st.session_state["proposition_nouveau_dossier"] = None
if "fichiers_scannes_identite" not in st.session_state:
    st.session_state["fichiers_scannes_identite"] = set()
if st.session_state["dossier_actif_nom"] not in st.session_state["portefeuille_dossiers"]:
    st.session_state["dossier_actif_nom"] = list(st.session_state["portefeuille_dossiers"].keys())[0]

actif_obj = st.session_state["portefeuille_dossiers"][st.session_state["dossier_actif_nom"]]
st.session_state["dossier_client"] = actif_obj["fiche"]
if "journal_central" not in st.session_state:
    st.session_state["journal_central"] = actif_obj["journal"]
if "titres_ouverts" not in st.session_state:
    st.session_state["titres_ouverts"] = actif_obj["titres"]

if "liste_banques_caisses" not in st.session_state:
    st.session_state["liste_banques_caisses"] = [
        "52101 - BOA (Bank of Africa)", "52102 - CBAO Groupe Attijariwafa Bank", "52103 - Société Générale (SG)",
        "52104 - Ecobank", "52105 - Orabank", "52106 - Coris Bank International", "52107 - BICIS / Sunu Bank",
        "52108 - BHS", "52109 - UBA", "52110 - Banque Atlantique", "52111 - NSIA Banque",
        "52112 - La Banque Agricole (LBA)", "52113 - BIS", "52114 - BDK", "52115 - FBNBank",
        "57100 - Caisse Principale Espèces", "52199 - Mobile Money (Wave / Orange Money)"
    ]
if "mises_a_jour_validees" not in st.session_state:
    st.session_state["mises_a_jour_validees"] = ["SYSCOHADA Révisé 2026", "Barèmes DGID e-Tax & DSN IPRES/CSS"]

def detecter_identite_document(texte_brut, nom_fichier):
    if not texte_brut or nom_fichier in st.session_state["fichiers_scannes_identite"]:
        return
    st.session_state["fichiers_scannes_identite"].add(nom_fichier)
    lignes = [l.strip() for l in texte_brut.split("\n") if len(l.strip()) >= 3]
    raison_soc = ""
    for l in lignes[:12]:
        if re.search(r'\b(SARL|SUARL|SA|SAS|SNC|GIE|ETS|ETABLISSEMENTS|SOCIETE|GROUPE|CABINET|CLINIQUE)\b', l, re.IGNORECASE):
            raison_soc = re.sub(r'^(raison sociale|societe|entreprise|client|doit)\s*[:.-]*\s*', '', l, flags=re.IGNORECASE).strip()[:55]
            break
    if not raison_soc and lignes:
        candidat = lignes[0]
        if not re.match(r'^(facture|devis|balance|grand livre|releve|date|page)', candidat, re.IGNORECASE):
            raison_soc = candidat[:50]

    m_ninea = re.search(r'(?:NINEA|NCC|IFU)\s*[:.-]*\s*([A-Z0-9\s-]{6,20})', texte_brut, re.IGNORECASE)
    ninea_val = m_ninea.group(1).strip() if m_ninea else ""
    m_rccm = re.search(r'(?:RCCM|RC)\s*[:.-]*\s*([A-Z0-9\s/-]{6,25})', texte_brut, re.IGNORECASE)
    rccm_val = m_rccm.group(1).strip() if m_rccm else ""
    m_adr = re.search(r'(?:Adresse|Sis à|Sise à|BP|Quartier|Rue|Avenue|Dakar|Abidjan)[^\n]{3,60}', texte_brut, re.IGNORECASE)
    adr_val = m_adr.group(0).strip() if m_adr else ""
    m_tel = re.search(r'(?:\+221|\+225|77|78|76|70|07|05|01)[\s.-]?\d{2}[\s.-]?\d{2,3}[\s.-]?\d{2}[\s.-]?\d{2}', texte_brut)
    tel_val = m_tel.group(0).strip() if m_tel else ""

    nom_actuel = st.session_state["dossier_client"].get("raison_sociale", "").lower()
    if raison_soc and raison_soc.lower() not in nom_actuel and raison_soc not in st.session_state["portefeuille_dossiers"]:
        st.session_state["proposition_nouveau_dossier"] = {
            "nom": raison_soc, "ninea": ninea_val, "rccm": rccm_val, "adresse": adr_val, "contact": tel_val, "source": nom_fichier
        }

def controler_et_assainir_fichier(fichier):
    if fichier.getvalue()[:8].startswith((b'MZ', b'\x7fELF', b'#!')):
        raise ValueError(f"⛔ Alerte Sécurité : Signature binaire interdite dans '{fichier.name}'.")
    log_securite("IMPORT_FICHIER", f"Lecture sécurisée : {fichier.name}", "OK")

def neutraliser_injections_df(df):
    if df.empty: return df
    df_c = df.copy()
    for col in df_c.select_dtypes(include=['object']).columns:
        df_c[col] = df_c[col].apply(lambda x: "'" + str(x) if isinstance(x, str) and str(x).strip().startswith(('=CMD', '=HYPERLINK', '+CMD', '-CMD')) else x)
    return df_c

def lire_un_fichier(fichier):
    controler_et_assainir_fichier(fichier)
    nom_low = fichier.name.lower()
    if nom_low.endswith('.pdf'):
        toutes_lignes, texte_brut, texte_complet = [], [], ""
        with pdfplumber.open(fichier) as pdf:
            for page in pdf.pages:
                for tab in page.extract_tables():
                    for ligne in tab:
                        lp = [cell.replace('\n', ' ').strip() if cell else '' for cell in ligne]
                        if any(lp): toutes_lignes.append(lp)
                txt = page.extract_text()
                if txt:
                    texte_complet += txt + "\n"
                    for line in txt.split('\n'):
                        m_d = re.match(r'^(\d{2}[/-]\d{2}(?:[/-]\d{2,4})?)\s+(.+)$', line.strip())
                        if m_d:
                            mnts = re.findall(r'[\d\s\xa0]+[.,]\d{2}|\b\d{1,3}(?:[\s\xa0]\d{3})+\b', m_d.group(2))
                            lib = m_d.group(2)
                            for m in mnts: lib = lib.replace(m, '').strip()
                            texte_brut.append([m_d.group(1), lib, mnts[0] if len(mnts) >= 1 else '0', mnts[1] if len(mnts) >= 2 else '0'])
        detecter_identite_document(texte_complet, fichier.name)
        if toutes_lignes and max(len(l) for l in toutes_lignes) >= 3:
            mc = max(len(l) for l in toutes_lignes)
            ln = [l + [''] * (mc - len(l)) for l in toutes_lignes]
            df = pd.DataFrame(ln[1:], columns=ln[0])
            df.columns = [f"Col_{i+1}_{c}" if c else f"Colonne_{i+1}" for i, c in enumerate(df.columns)]
            return neutraliser_injections_df(df)
        elif texte_brut:
            return neutraliser_injections_df(pd.DataFrame(texte_brut, columns=["Date_Detectee", "Libelle_Detecte", "Montant_1", "Montant_2"]))
        return pd.DataFrame()
    elif nom_low.endswith(('.csv', '.txt')):
        contenu_txt = fichier.getvalue().decode("utf-8", errors="ignore")
        detecter_identite_document(contenu_txt[:1500], fichier.name)
        fichier.seek(0)
        return neutraliser_injections_df(pd.read_csv(fichier, sep=None, engine='python'))
    else:
        df_b = pd.read_excel(fichier, header=None)
        entete_txt = "\n".join([" ".join([str(x) for x in r.values if pd.notna(x)]) for _, r in df_b.head(10).iterrows()])
        detecter_identite_document(entete_txt, fichier.name)
        mots = ['date', 'débit', 'debit', 'crédit', 'credit', 'document', 'num. doc', 'transaction', 'account', 'facture', 'compte', 'montant']
        best_r, max_h = 0, 0
        for i, row in df_b.head(20).iterrows():
            vals = [str(x).strip().lower() for x in row.values if pd.notna(x)]
            hits = sum(1 for v in vals if any(mc in v for mc in mots))
            if hits > max_h: max_h, best_r = hits, i
        df_c = pd.read_excel(fichier, header=best_r)
        df_c.columns = [str(c).strip() if not str(c).startswith('Unnamed') else f"Col_{idx}" for idx, c in enumerate(df_c.columns)]
        return neutraliser_injections_df(df_c)

def lire_plusieurs_fichiers(liste_fichiers):
    if not liste_fichiers: return pd.DataFrame()
    dfs = []
    for f in liste_fichiers:
        try:
            df_t = lire_un_fichier(f)
            if not df_t.empty:
                df_t['Fichier_Source'] = f.name
                dfs.append(df_t)
        except Exception as e:
            st.error(str(e))
    return pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()

def trouver_index_colonne(colonnes, mots_prioritaires, fallback_idx=0):
    cl = [str(c).lower().strip() for c in colonnes]
    for m in mots_prioritaires:
        for i, c in enumerate(cl):
            if m == c: return i
    for m in mots_prioritaires:
        for i, c in enumerate(cl):
            if m in c: return i
    return min(fallback_idx, len(colonnes) - 1)

def nettoyer_montant(val):
    if pd.isna(val) or str(val).strip() in ['', '-', 'None', 'nan', 'NaN']: return 0.0
    txt = str(val).replace(' ', '').replace('\xa0', '').replace('FCFA', '').replace('XOF', '')
    if ',' in txt and '.' in txt: txt = txt.replace('.', '').replace(',', '.')
    elif ',' in txt: txt = txt.replace(',', '.')
    try: return abs(float(txt))
    except Exception: return 0.0

def extraire_solde_automatique(df, col_deb, col_cred):
    mask_s = df.astype(str).apply(lambda r: r.str.contains('solde final|solde clôture|solde cloture|ending balance', case=False, na=False)).any(axis=1)
    if mask_s.any():
        tot_r = sum(nettoyer_montant(r[col_deb]) - nettoyer_montant(r[col_cred]) for _, r in df[mask_s].iterrows())
        if tot_r != 0: return tot_r, "Repéré sur ligne 'Solde final'"
    df_m = df[~df.astype(str).apply(lambda r: r.str.contains('solde final|total', case=False, na=False)).any(axis=1)]
    return (df_m[col_deb].apply(nettoyer_montant).sum() - df_m[col_cred].apply(nettoyer_montant).sum()), "Calculé (Débit - Crédit)"

def normaliser_num_facture(val, date_val=""):
    if pd.isna(val): return ""
    s = str(val).strip().upper()
    if s.endswith('.0'): s = s[:-2]
    s = s.rstrip('.')
    m = re.search(r'(\d{2}/\d{5,7})', s)
    if m: return m.group(1)
    m_num = re.fullmatch(r'(\d{5,7})', s)
    if m_num and date_val:
        m_yr = re.search(r'20(\d{2})', str(date_val))
        if m_yr: return f"{m_yr.group(1)}/{m_num.group(1)}"
    return s

def convertir_date_propre(val):
    if pd.isna(val) or str(val).strip() == '': return ""
    s = str(val).strip()
    try:
        num = float(s)
        if 35000 < num < 60000: return (pd.to_datetime('1899-12-30') + pd.to_timedelta(num, unit='D')).strftime('%d/%m/%Y')
    except Exception: pass
    return s[:10]

def nettoyer_texte_pdf(txt):
    rep = {'€': 'EUR', '’': "'", '–': '-', '—': '-', '•': '-', '✅': '[OK]', '⚠️': '[!]', '❌': '[X]', '📥': '[+]', '→': '->', 'º': 'o', '🔴': '[URGENT]', '🟠': '[ACTION]', '🟢': '[NORMAL]'}
    s = str(txt)
    for k, v in rep.items(): s = s.replace(k, v)
    return s.encode('latin-1', 'replace').decode('latin-1')

def enregistrer_operation_comptable(lignes_ecritures, mode_treso="Non réglé (À crédit)"):
    df_n = pd.DataFrame(lignes_ecritures)
    df_n["Mode_Tresorerie"] = mode_treso
    st.session_state["journal_central"] = pd.concat([st.session_state["journal_central"], df_n[["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit", "Mode_Tresorerie"]]], ignore_index=True)
    st.session_state["portefeuille_dossiers"][st.session_state["dossier_actif_nom"]]["journal"] = st.session_state["journal_central"]

def creer_titre_ouvert(type_titre, piece, tiers, dt_em, echeance_jours, montant_ttc, deja_regle=0.0):
    try: dt_e = (pd.to_datetime(dt_em, dayfirst=True, errors='coerce') + timedelta(days=int(echeance_jours))).strftime("%d/%m/%Y")
    except Exception: dt_e = dt_em
    reste = max(0.0, float(montant_ttc) - float(deja_regle))
    statut = "🟢 Soldé" if reste < 1 else ("🟠 Partiel" if deja_regle > 0 else "🔴 Impayé (Ouvert)")
    nouv = pd.DataFrame([{"Type": type_titre, "Piece": str(piece), "Tiers": str(tiers), "Date_Emission": str(dt_em), "Date_Echeance": dt_e, "Montant_TTC": float(montant_ttc), "Montant_Regle": float(deja_regle), "Reste_A_Payer": reste, "Statut": statut}])
    st.session_state["titres_ouverts"] = pd.concat([st.session_state["titres_ouverts"], nouv], ignore_index=True)
    st.session_state["portefeuille_dossiers"][st.session_state["dossier_actif_nom"]]["titres"] = st.session_state["titres_ouverts"]

# ==============================================================================
# 3. BARRE LATÉRALE (MULTI-DOSSIERS, FICHE COMPLÈTE & SUPPRESSION 1 CLIC)
# ==============================================================================
with st.sidebar:
    st.success("🛡️ Bouclier Sécurité & Multi-Dossiers")
    pays_actif = st.radio("🌍 Juridiction :", ["SN Sénégal (DGID / IPRES)", "CI Côte d'Ivoire (DGI / CNPS)"])
    st.divider()

    st.subheader("🗂️ Portefeuille Dossiers Clients")
    noms_dossiers = list(st.session_state["portefeuille_dossiers"].keys())
    idx_act = noms_dossiers.index(st.session_state["dossier_actif_nom"]) if st.session_state["dossier_actif_nom"] in noms_dossiers else 0
    choix_dos = st.selectbox("Dossier ouvert :", noms_dossiers, index=idx_act, key="sel_portefeuille_dos")
    if choix_dos != st.session_state["dossier_actif_nom"]:
        st.session_state["portefeuille_dossiers"][st.session_state["dossier_actif_nom"]]["journal"] = st.session_state["journal_central"]
        st.session_state["portefeuille_dossiers"][st.session_state["dossier_actif_nom"]]["titres"] = st.session_state["titres_ouverts"]
        st.session_state["dossier_actif_nom"] = choix_dos
        st.session_state["journal_central"] = st.session_state["portefeuille_dossiers"][choix_dos]["journal"]
        st.session_state["titres_ouverts"] = st.session_state["portefeuille_dossiers"][choix_dos]["titres"]
        st.rerun()

    if st.button("➕ Créer un nouveau dossier vierge", key="btn_new_dos_vierge"):
        nouv_nom = f"Nouveau Client {len(noms_dossiers) + 1}"
        st.session_state["portefeuille_dossiers"][nouv_nom] = nouveau_dossier_vierge(nouv_nom)
        st.session_state["dossier_actif_nom"] = nouv_nom
        st.session_state["journal_central"] = st.session_state["portefeuille_dossiers"][nouv_nom]["journal"]
        st.session_state["titres_ouverts"] = st.session_state["portefeuille_dossiers"][nouv_nom]["titres"]
        st.rerun()

    st.divider()
    pole_actif = st.radio("🧭 Pôle Métier :", [
        "🏢 1. Dossier Client & Cœur Comptable",
        "📒 2. Comptabilité, Factures & Tiers",
        "💰 3. Finances, Banques & Trésorerie",
        "👥 4. RH, Paie & Déclarations (e-Tax/DSN)",
        "🤖 5. Direction, Courbes, IA & Veille"
    ])
    st.divider()

    with st.expander("📝 Fiche Complète du Client (Modifiable)", expanded=True):
        dos = st.session_state["dossier_client"]
        dos["raison_sociale"] = st.text_input("Raison Sociale :", value=str(dos.get("raison_sociale", "")))
        dos["identifiant_fiscal"] = st.text_input("NINEA / NCC :", value=str(dos.get("identifiant_fiscal", "")))
        dos["rccm"] = st.text_input("RCCM / RC :", value=str(dos.get("rccm", "")))
        dos["adresse"] = st.text_input("Adresse complète :", value=str(dos.get("adresse", "")))
        dos["contact"] = st.text_input("Téléphone / Email :", value=str(dos.get("contact", "")))
        dos["secteur"] = st.selectbox("Cadre juridique :", ["Commerce / BTP / Services (Droit OHADA)", "Compagnie Assurance / Courtier (Code CIMA)"], index=0 if "OHADA" in dos.get("secteur", "") else 1)
        dos["regime_depart"] = st.selectbox("Situation départ :", ["Reprise comptabilité existante (Balance)", "Démarrage à zéro (Transition Informel -> Formel)"], index=0 if "Reprise" in dos.get("regime_depart", "") else 1)
        dos["exercice"] = st.text_input("Exercice :", value=str(dos.get("exercice", "2026")))

    buf_dos = io.BytesIO()
    with pd.ExcelWriter(buf_dos, engine="openpyxl") as writer:
        pd.DataFrame([dos]).to_excel(writer, sheet_name="Fiche_Client", index=False)
        st.session_state["journal_central"].to_excel(writer, sheet_name="Journal_Central", index=False)
        st.session_state["titres_ouverts"].to_excel(writer, sheet_name="Titres_Ouverts", index=False)
    st.download_button("💾 Sauvegarder ce Dossier (.xlsx)", data=buf_dos.getvalue(), file_name=f"Dossier_{dos['raison_sociale'].replace(' ', '_')}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")

    if st.button("🗑️ Effacer ce Dossier Client (Non signé)", key="btn_del_dos_client"):
        nom_suppr = st.session_state["dossier_actif_nom"]
        del st.session_state["portefeuille_dossiers"][nom_suppr]
        if not st.session_state["portefeuille_dossiers"]:
            st.session_state["portefeuille_dossiers"]["PME Client Démo"] = nouveau_dossier_vierge("PME Client Démo")
        nouv_act = list(st.session_state["portefeuille_dossiers"].keys())[0]
        st.session_state["dossier_actif_nom"] = nouv_act
        st.session_state["journal_central"] = st.session_state["portefeuille_dossiers"][nouv_act]["journal"]
        st.session_state["titres_ouverts"] = st.session_state["portefeuille_dossiers"][nouv_act]["titres"]
        log_securite("SUPPRESSION_DOSSIER", f"Dossier effacé en 1 clic : {nom_suppr}", "ALERTE")
        st.rerun()

    if st.button("🔒 Verrouiller Session"):
        vider_memoire_securisee()
        st.rerun()

prop = st.session_state.get("proposition_nouveau_dossier")
if prop is not None:
    with st.container(border=True):
        st.warning(f"🆕 **Nouvelle entreprise détectée sur `{prop['source']}` :** **{prop['nom']}** | NINEA/NCC : `{prop['ninea'] or 'À compléter'}` | Adresse : `{prop['adresse'] or 'À compléter'}`")
        st.caption("Voulez-vous créer et ouvrir un dossier dédié pour analyser cette entreprise ou entamer une collaboration ?")
        pc1, pc2, pc3 = st.columns([3, 1, 1])
        with pc1:
            nom_valide_prop = st.text_input("Confirmer ou ajuster la Raison Sociale :", value=prop["nom"], key="in_prop_nom")
        with pc2:
            st.write("")
            if st.button("✅ Oui, créer son dossier", type="primary", key="btn_ok_prop"):
                st.session_state["portefeuille_dossiers"][nom_valide_prop] = nouveau_dossier_vierge(
                    nom=nom_valide_prop, ninea=prop["ninea"], rccm=prop["rccm"], adresse=prop["adresse"], contact=prop["contact"]
                )
                st.session_state["dossier_actif_nom"] = nom_valide_prop
                st.session_state["journal_central"] = st.session_state["portefeuille_dossiers"][nom_valide_prop]["journal"]
                st.session_state["titres_ouverts"] = st.session_state["portefeuille_dossiers"][nom_valide_prop]["titres"]
                st.session_state["proposition_nouveau_dossier"] = None
                log_securite("CREATION_DOSSIER_AUTO", f"Création dossier client : {nom_valide_prop}", "OK")
                st.rerun()
        with pc3:
            st.write("")
            if st.button("❌ Ignorer", key="btn_no_prop"):
                st.session_state["proposition_nouveau_dossier"] = None
                st.rerun()

st.markdown(f'<div class="banniere-titre"><h1>📊 ERP Financier, Comptable & Audit SYSCOHADA — {dos["raison_sociale"]}</h1><p>NINEA/NCC : {dos.get("identifiant_fiscal") or "À compléter"} • Adresse : {dos.get("adresse") or "À compléter"} • Pôle : {pole_actif}</p></div>', unsafe_allow_html=True)

contexte = {
    "pays_actif": pays_actif, "dos": dos,
    "lire_un_fichier": lire_un_fichier, "lire_plusieurs_fichiers": lire_plusieurs_fichiers,
    "trouver_index_colonne": trouver_index_colonne, "nettoyer_montant": nettoyer_montant,
    "extraire_solde_automatique": extraire_solde_automatique, "normaliser_num_facture": normaliser_num_facture,
    "convertir_date_propre": convertir_date_propre, "nettoyer_texte_pdf": nettoyer_texte_pdf,
    "enregistrer_operation_comptable": enregistrer_operation_comptable, "creer_titre_ouvert": creer_titre_ouvert
}

if pole_actif == "🏢 1. Dossier Client & Cœur Comptable":
    import pole1_dossier
    pole1_dossier.afficher(contexte)
elif pole_actif == "📒 2. Comptabilité, Factures & Tiers":
    import pole2_compta
    pole2_compta.afficher(contexte)
elif pole_actif == "💰 3. Finances, Banques & Trésorerie":
    import pole3_finances
    pole3_finances.afficher(contexte)
elif pole_actif == "👥 4. RH, Paie & Déclarations (e-Tax/DSN)":
    import pole4_rh_fiscal
    pole4_rh_fiscal.afficher(contexte)
elif pole_actif == "🤖 5. Direction, Courbes, IA & Veille":
    import pole5_direction_ia
    pole5_direction_ia.afficher(contexte)
