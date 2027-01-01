import streamlit as st
import pandas as pd
import io
import os
import re
import json
import shutil
import pdfplumber
from datetime import datetime, timedelta
from PIL import Image

try:
    import pytesseract
except Exception:
    pytesseract = None

import pole1_dossier
import pole2_compta
import pole3_finances
import pole4_rh_fiscal
import pole5_direction_ia
import pole6_consultation_ia
import pole7_ingenierie_fin

FICHIER_DB_LOCAL = "aksion_finex_db.json"

st.set_page_config(
    page_title="AKSION FINEX — Audit, Finance & Conseil SYSCOHADA",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded"
)

CODES_JOURNAUX_CLASSEMENT = {
    "AN": "00",
    "AC": "10",
    "VE": "20",
    "BQ": "30",
    "CA": "40",
    "OD": "50"
}

COLONNES_JOURNAL_CENTRAL = [
    "Chrono_Classement", "Date", "Journal", "Piece",
    "Compte", "Libelle", "Debit", "Credit", "Mode_Tresorerie"
]

st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #0F2537 0%, #1B4F72 100%);
        padding: 1.2rem 1.8rem;
        border-radius: 10px;
        color: white;
        margin-bottom: 1.2rem;
        border-left: 6px solid #D4AC0D;
    }
    .main-header h1 {
        margin: 0;
        font-size: 1.65rem;
        font-weight: 700;
        color: #FFFFFF;
    }
    .main-header p {
        margin: 0.3rem 0 0 0;
        font-size: 0.92rem;
        color: #D6EAF8;
    }
    div[data-testid="metric-container"] {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        padding: 12px 14px;
        border-radius: 8px;
        border-left: 4px solid #1B4F72;
    }
</style>
""", unsafe_allow_html=True)

if "authentifie" not in st.session_state:
    st.session_state["authentifie"] = False

if not st.session_state["authentifie"]:
    c_auth1, c_auth2, c_auth3 = st.columns([1, 2, 1])
    with c_auth2:
        try:
            st.image("logo_aksion_bleu.jpg", width=210)
        except Exception:
            pass
        st.markdown("""
        <div class="main-header">
            <h1>🔐 AKSION FINEX — ACCÈS SÉCURISÉ</h1>
            <p>Audit • Finance • Conseil SYSCOHADA | Espace Privé Réservé</p>
        </div>
        """, unsafe_allow_html=True)
        with st.form("form_login_pro"):
            st.subheader("Veuillez vous identifier")
            user_in = st.text_input("Identifiant :", placeholder="Votre identifiant")
            pwd_in = st.text_input("Mot de passe :", type="password", placeholder="Votre mot de passe")
            submit_login = st.form_submit_button("🔓 Se connecter à l'espace de travail", type="primary", use_container_width=True)
            if submit_login:
                valid_user = st.secrets.get("APP_USER", "")
                valid_pwd = st.secrets.get("APP_PASSWORD", "")
                if valid_user and valid_pwd and user_in == valid_user and pwd_in == valid_pwd:
                    st.session_state["authentifie"] = True
                    st.rerun()
                else:
                    st.error("❌ Identifiant ou mot de passe incorrect.")
    st.stop()
def init_etat_dossier_vide():
    return {
        "journal_central": pd.DataFrame(columns=COLONNES_JOURNAL_CENTRAL),
        "titres_ouverts": pd.DataFrame(columns=["Type", "Piece", "Tiers", "Date_Emission", "Echeance", "Montant_TTC", "Regle", "Reste_A_Payer", "Statut"]),
        "liste_banques_caisses": ["52101 - BOA (Bank of Africa)", "52102 - CBAO / Attijariwafa", "52103 - Ecobank / SGBS", "52199 - Mobile Money (Wave / OM)", "57100 - Caisse Principale Espèces"],
        "soldes_initiaux_treso": {"52101 - BOA (Bank of Africa)": 0.0, "52102 - CBAO / Attijariwafa": 0.0, "52103 - Ecobank / SGBS": 0.0, "52199 - Mobile Money (Wave / OM)": 0.0, "57100 - Caisse Principale Espèces": 0.0},
        "mises_a_jour_validees": ["MAJ-2026-01", "MAJ-2026-02", "MAJ-2026-03"]
    }

def serialiser_dossiers():
    export = {}
    for cle, d in st.session_state["dossiers_clients"].items():
        data_d = d.get("data", {})
        export[cle] = {
            **{k: v for k, v in d.items() if k != "data"},
            "data": {
                "journal_central": data_d["journal_central"].to_dict(orient="records") if isinstance(data_d.get("journal_central"), pd.DataFrame) else [],
                "titres_ouverts": data_d["titres_ouverts"].to_dict(orient="records") if isinstance(data_d.get("titres_ouverts"), pd.DataFrame) else [],
                "liste_banques_caisses": data_d.get("liste_banques_caisses", []),
                "soldes_initiaux_treso": data_d.get("soldes_initiaux_treso", {}),
                "mises_a_jour_validees": data_d.get("mises_a_jour_validees", [])
            }
        }
    return json.dumps(export, ensure_ascii=False, indent=2)

def charger_dossiers_depuis_json(contenu_json):
    raw = json.loads(contenu_json)
    restored = {}
    for cle, d in raw.items():
        dd = d.get("data", {})
        jc = pd.DataFrame(dd.get("journal_central", []))
        if jc.empty:
            jc = pd.DataFrame(columns=COLONNES_JOURNAL_CENTRAL)
        to = pd.DataFrame(dd.get("titres_ouverts", []))
        if to.empty:
            to = pd.DataFrame(columns=["Type", "Piece", "Tiers", "Date_Emission", "Echeance", "Montant_TTC", "Regle", "Reste_A_Payer", "Statut"])
        restored[cle] = {
            **{k: v for k, v in d.items() if k != "data"},
            "data": {
                "journal_central": jc,
                "titres_ouverts": to,
                "liste_banques_caisses": dd.get("liste_banques_caisses", init_etat_dossier_vide()["liste_banques_caisses"]),
                "soldes_initiaux_treso": dd.get("soldes_initiaux_treso", init_etat_dossier_vide()["soldes_initiaux_treso"]),
                "mises_a_jour_validees": dd.get("mises_a_jour_validees", ["MAJ-2026-01"])
            }
        }
    return restored

if "dossiers_clients" not in st.session_state:
    if os.path.exists(FICHIER_DB_LOCAL):
        try:
            with open(FICHIER_DB_LOCAL, "r", encoding="utf-8") as f_db:
                st.session_state["dossiers_clients"] = charger_dossiers_depuis_json(f_db.read())
        except Exception:
            st.session_state["dossiers_clients"] = {}
    if not st.session_state.get("dossiers_clients"):
        st.session_state["dossiers_clients"] = {
            "AKSION FINEX — Dossier Démo PME": {
                "raison_sociale": "AKSION FINEX ADVISORY",
                "secteur": "Cabinet de Conseil / Profession Libérale",
                "pays": "Sénégal (SN - OHADA / CGI / IPRES-CSS)",
                "identifiant_fiscal": "",
                "rccm": "",
                "adresse": "Dakar, Sénégal",
                "regime_depart": "Démarrage à zéro (Transition Informel -> Formel)",
                "exercice": "2026",
                "data": init_etat_dossier_vide()
            }
        }

if "dossier_actif_cle" not in st.session_state or st.session_state["dossier_actif_cle"] not in st.session_state["dossiers_clients"]:
    st.session_state["dossier_actif_cle"] = list(st.session_state["dossiers_clients"].keys())[0]

def charger_dossier_dans_session(cle_dossier):
    d = st.session_state["dossiers_clients"][cle_dossier]["data"]
    jc = d["journal_central"]
    if "Chrono_Classement" not in jc.columns:
        jc = jc.copy()
        jc.insert(0, "Chrono_Classement", "")
    st.session_state["journal_central"] = jc
    st.session_state["titres_ouverts"] = d["titres_ouverts"]
    st.session_state["liste_banques_caisses"] = d["liste_banques_caisses"]
    st.session_state["soldes_initiaux_treso"] = d["soldes_initiaux_treso"]
    st.session_state["mises_a_jour_validees"] = d["mises_a_jour_validees"]

def sauvegarder_session_dans_dossier(cle_dossier):
    if cle_dossier in st.session_state["dossiers_clients"]:
        st.session_state["dossiers_clients"][cle_dossier]["data"] = {
            "journal_central": st.session_state["journal_central"],
            "titres_ouverts": st.session_state["titres_ouverts"],
            "liste_banques_caisses": st.session_state["liste_banques_caisses"],
            "soldes_initiaux_treso": st.session_state["soldes_initiaux_treso"],
            "mises_a_jour_validees": st.session_state["mises_a_jour_validees"]
        }
        try:
            with open(FICHIER_DB_LOCAL, "w", encoding="utf-8") as f_out:
                f_out.write(serialiser_dossiers())
        except Exception:
            pass

if "journal_central" not in st.session_state:
    charger_dossier_dans_session(st.session_state["dossier_actif_cle"])

def nettoyer_montant(val):
    if pd.isna(val):
        return 0.0
    s = str(val).strip()
    if s in ["", "-", "None", "nan", "NaN", "FCFA", "XOF"]:
        return 0.0
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1]
    if s.endswith("-"):
        neg = True
        s = s[:-1]
    s = re.sub(r'[^\d,.-]', '', s)
    if not s or s in ["-", ".", ","]:
        return 0.0
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts[-1]) in (1, 2):
            s = "".join(parts[:-1]) + "." + parts[-1]
        else:
            s = s.replace(",", "")
    try:
        res = float(s)
        return -res if neg else res
    except Exception:
        return 0.0

def nettoyer_texte_pdf(texte):
    if texte is None:
        return ""
    s = str(texte)
    remplacements = {
        "’": "'", "‘": "'", "“": '"', "”": '"',
        "–": "-", "—": "-", "…": "...", "•": "-",
        "€": "EUR", "\u00a0": " ", "\u202f": " ", "\n": " "
    }
    for k, v in remplacements.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "replace").decode("latin-1")
def detecter_identite_document(texte_brut, nom_fichier=""):
    if not texte_brut:
        return
    lignes = [l.strip() for l in texte_brut.split("\n") if len(l.strip()) >= 3]
    nom_trouve = ""
    ninea_trouve = ""
    rccm_trouve = ""
    adresse_trouvee = ""

    m_ninea = re.search(r'(?:NINEA|NCC|IFU)\s*[:.-]*\s*([A-Z0-9\s-]{6,22})', texte_brut, re.IGNORECASE)
    if m_ninea:
        ninea_trouve = m_ninea.group(1).strip().split("\n")[0][:22]

    m_rccm = re.search(r'(?:RCCM|RC|Registre de Commerce)\s*[:.-]*\s*([A-Z0-9\s/-]{6,26})', texte_brut, re.IGNORECASE)
    if m_rccm:
        rccm_trouve = m_rccm.group(1).strip().split("\n")[0][:26]

    for l in lignes[:18]:
        if re.search(r'\b(SARL|SUARL|SA|SAS|SNC|GIE|ETS|ETABLISSEMENTS|CABINET|SOCIETE|GROUPE|COMPAGNIE|ENTREPRISE)\b', l, re.IGNORECASE):
            if not any(m in l.lower() for m in ["balance", "releve", "relevé", "extrait", "compte", "page", "total"]):
                nom_trouve = re.sub(r'^(raison sociale|societe|société|entreprise|client)\s*[:.-]*\s*', '', l, flags=re.IGNORECASE).strip()
                break

    for l in lignes[:20]:
        if any(v in l.lower() for v in ["dakar", "abidjan", "thies", "thiès", "saint-louis", "kaolack", "ziguinchor", "rue ", "avenue ", "boulevard ", "bp ", "quartier", "zone industrielle", "almadies", "plateau", "yoff"]):
            adresse_trouvee = l[:65]
            break

    if nom_trouve or ninea_trouve or rccm_trouve:
        nom_final = nom_trouve if nom_trouve else (nom_fichier.split(".")[0].replace("_", " ").upper() if nom_fichier else "Nouveau Client Détecté")
        dos_act = st.session_state["dossiers_clients"][st.session_state["dossier_actif_cle"]]
        if nom_final.lower()[:12] != dos_act["raison_sociale"].lower()[:12]:
            st.session_state["proposition_nouveau_dossier"] = {
                "nom": nom_final,
                "ninea": ninea_trouve,
                "rccm": rccm_trouve,
                "adresse": adresse_trouvee,
                "source": nom_fichier
            }

def trouver_index_colonne(colonnes, mots_cles, defaut=0):
    for i, col in enumerate(colonnes):
        c_low = str(col).lower().strip()
        for mc in mots_cles:
            if mc in c_low:
                return i
    return min(defaut, max(0, len(colonnes) - 1))

def convertir_date_propre(val):
    if pd.isna(val):
        return ""
    s = str(val).strip()
    if " " in s and ("-" in s or "/" in s):
        s = s.split(" ")[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%d/%m/%Y")
        except Exception:
            pass
    return s

def extraire_solde_automatique(df, col_deb, col_cred):
    solde_trouve = None
    for _, row in df.iterrows():
        ligne_txt = " ".join([str(v).lower() for v in row.values if pd.notna(v)])
        if any(mot in ligne_txt for mot in ["solde final", "solde clôture", "solde cloture", "solde au", "ending balance", "nouveau solde"]):
            d = nettoyer_montant(row[col_deb])
            c = nettoyer_montant(row[col_cred])
            if d > 0 or c > 0:
                solde_trouve = d - c
    if solde_trouve is not None:
        return solde_trouve, True
    tot_d = df[col_deb].apply(nettoyer_montant).sum()
    tot_c = df[col_cred].apply(nettoyer_montant).sum()
    return (tot_d - tot_c), False

def parser_texte_en_dataframe(texte_brut):
    lignes = [l.strip() for l in texte_brut.split("\n") if l.strip()]
    records = []
    for l in lignes:
        m_date = re.search(r'(\d{2}[/-]\d{2}[/-]\d{4}|\d{4}[/-]\d{2}[/-]\d{2})', l)
        montants = re.findall(r'(?<!\d[/-])\b\d{1,3}(?:[\s\xa0.,]\d{3})+(?:[.,]\d{2})?\b', l)
        if not montants:
            montants = re.findall(r'\b\d{4,}(?:[.,]\d{2})?\b', l)
        if m_date and montants:
            dt_str = m_date.group(1)
            vals = [nettoyer_montant(x) for x in montants if nettoyer_montant(x) > 0]
            if not vals:
                continue
            lib = l.replace(dt_str, "")
            for m_raw in montants:
                lib = lib.replace(m_raw, "")
            lib = re.sub(r'\s+', ' ', lib).strip(" -|;:")
            lib_low = lib.lower()
            deb, cred = 0.0, 0.0
            if len(vals) >= 2:
                deb, cred = vals[-2], vals[-1]
            else:
                v = vals[0]
                if any(k in lib_low for k in ["vir recu", "virement recu", "remise", "encaissement", "versement", "credit", "crédit", "client", "reglement client", "règlement client"]):
                    cred = v
                else:
                    deb = v
            records.append({"Date": dt_str, "Piece": "DOC-PDF", "Libelle": lib if lib else "Opération extraite", "Debit": deb, "Credit": cred})
        else:
            m_cpt = re.match(r'^(\d{3,8})\s+(.+?)\s+([\d\s.,-]+)$', l)
            if m_cpt:
                cpt = m_cpt.group(1)
                reste = m_cpt.group(2)
                nums = [nettoyer_montant(x) for x in re.findall(r'\d{1,3}(?:[\s.,]\d{3})*(?:[.,]\d{2})?', m_cpt.group(3))]
                nums = [n for n in nums if n > 0]
                if nums:
                    deb = nums[0] if len(nums) >= 1 else 0.0
                    cred = nums[1] if len(nums) >= 2 else 0.0
                    records.append({"Compte": cpt, "Libelle": reste.strip(), "Debit": deb, "Credit": cred})
    if records:
        return pd.DataFrame(records)
    return pd.DataFrame({"Texte_Brut": lignes})

def lire_un_fichier(fichier):
    nom = fichier.name.lower()
    try:
        if nom.endswith((".xlsx", ".xls")):
            df = pd.read_excel(fichier)
            detecter_identite_document(df.head(20).to_string(), fichier.name)
            return df
        elif nom.endswith(".csv"):
            contenu = fichier.getvalue().decode("utf-8", errors="ignore")
            detecter_identite_document(contenu[:2500], fichier.name)
            sep = ";" if contenu.count(";") >= contenu.count(",") else ","
            return pd.read_csv(io.StringIO(contenu), sep=sep)
        elif nom.endswith(".pdf"):
            tables_trouvees = []
            texte_complet = ""
            with pdfplumber.open(fichier) as pdf:
                for page in pdf.pages:
                    t = page.extract_text()
                    if t:
                        texte_complet += t + "\n"
                    tbls = page.extract_tables()
                    for tb in tbls:
                        if tb and len(tb) > 1:
                            df_tb = pd.DataFrame(tb[1:], columns=tb[0])
                            tables_trouvees.append(df_tb)
            detecter_identite_document(texte_complet[:3000], fichier.name)
            if tables_trouvees:
                df_concat = pd.concat(tables_trouvees, ignore_index=True)
                if len(df_concat.columns) >= 3 and len(df_concat) >= 2:
                    return df_concat
            if texte_complet.strip():
                return parser_texte_en_dataframe(texte_complet)
            return pd.DataFrame()
        elif nom.endswith((".png", ".jpg", ".jpeg")):
            if pytesseract is not None:
                img = Image.open(fichier)
                txt_ocr = pytesseract.image_to_string(img, lang="fra+eng")
                detecter_identite_document(txt_ocr[:3000], fichier.name)
                return parser_texte_en_dataframe(txt_ocr)
            else:
                st.warning("Moteur OCR image (Tesseract) non installé sur ce serveur. Préférez PDF, Excel ou CSV.")
                return pd.DataFrame()
        elif nom.endswith(".txt"):
            txt = fichier.getvalue().decode("utf-8", errors="ignore")
            detecter_identite_document(txt[:3000], fichier.name)
            return parser_texte_en_dataframe(txt)
    except Exception as e:
        st.error(f"Erreur de lecture du fichier {fichier.name} : {e}")
    return pd.DataFrame()

def lire_plusieurs_fichiers(liste_fichiers):
    if not liste_fichiers:
        return pd.DataFrame()
    dfs = []
    for f in liste_fichiers:
        df_i = lire_un_fichier(f)
        if not df_i.empty:
            df_i["_Source_Fichier"] = f.name
            dfs.append(df_i)
    if not dfs:
        return pd.DataFrame()
    return pd.concat(dfs, ignore_index=True)

def attribuer_chrono_classement(journal_code):
    j_up = str(journal_code or "OD").strip().upper()
    prefix_num = CODES_JOURNAUX_CLASSEMENT.get(j_up, "90")
    base = f"{j_up}-{prefix_num}"
    jc = st.session_state["journal_central"]
    if jc.empty or "Chrono_Classement" not in jc.columns:
        return f"{base}/001"
    existants = jc["Chrono_Classement"].dropna().astype(str)
    nums = []
    for c in existants:
        if c.startswith(base + "/"):
            try:
                nums.append(int(c.split("/")[1]))
            except Exception:
                pass
    prochain = (max(nums) + 1) if nums else 1
    return f"{base}/{prochain:03d}"

def enregistrer_operation_comptable(lignes_ecritures, mode_treso="Non précisé"):
    if not lignes_ecritures:
        return ""
    j_code = lignes_ecritures[0].get("Journal", "OD")
    chrono = attribuer_chrono_classement(j_code)
    for l in lignes_ecritures:
        l["Mode_Tresorerie"] = mode_treso
        if not l.get("Chrono_Classement"):
            l["Chrono_Classement"] = chrono
    df_new = pd.DataFrame(lignes_ecritures)
    st.session_state["journal_central"] = pd.concat([st.session_state["journal_central"], df_new], ignore_index=True)
    sauvegarder_session_dans_dossier(st.session_state["dossier_actif_cle"])
    return chrono

def creer_titre_ouvert(type_t, piece, tiers, date_em, delai_jours, montant_ttc):
    try:
        dt_e = datetime.strptime(convertir_date_propre(date_em), "%d/%m/%Y")
    except Exception:
        dt_e = datetime.today()
    dt_ech = (dt_e + timedelta(days=int(delai_jours))).strftime("%d/%m/%Y")
    new_t = pd.DataFrame([{
        "Type": type_t, "Piece": piece, "Tiers": tiers,
        "Date_Emission": dt_e.strftime("%d/%m/%Y"), "Echeance": dt_ech,
        "Montant_TTC": float(montant_ttc), "Regle": 0.0,
        "Reste_A_Payer": float(montant_ttc), "Statut": "À payer / À encaisser"
    }])
    st.session_state["titres_ouverts"] = pd.concat([st.session_state["titres_ouverts"], new_t], ignore_index=True)
    sauvegarder_session_dans_dossier(st.session_state["dossier_actif_cle"])

with st.sidebar:
    try:
        st.image("logo_aksion_bleu.jpg", use_container_width=True)
    except Exception:
        pass
    st.markdown("### 🗂️ Portefeuille Dossiers Clients")

    if st.button("🚪 Se déconnecter", use_container_width=True):
        st.session_state["authentifie"] = False
        st.rerun()

    if "proposition_nouveau_dossier" in st.session_state:
        prop = st.session_state["proposition_nouveau_dossier"]
        st.warning(f"✨ **Nouveau client détecté dans le document `{prop['source']}` :**\n\n- **Société :** {prop['nom']}\n- **NINEA :** {prop['ninea'] or 'Non précisé'}\n- **RCCM :** {prop['rccm'] or 'Non précisé'}")
        cp1, cp2 = st.columns(2)
        with cp1:
            if st.button("✅ Créer & Activer", type="primary", key="btn_acc_prop"):
                sauvegarder_session_dans_dossier(st.session_state["dossier_actif_cle"])
                cle_nv = f"{prop['nom'][:28]} (2026)"
                st.session_state["dossiers_clients"][cle_nv] = {
                    "raison_sociale": prop["nom"],
                    "secteur": "Commerce, Négoce & Prestations",
                    "pays": "Sénégal (SN - OHADA / CGI / IPRES-CSS)",
                    "identifiant_fiscal": prop["ninea"],
                    "rccm": prop["rccm"],
                    "adresse": prop["adresse"],
                    "regime_depart": "Reprise de comptabilité en cours d'exercice",
                    "exercice": "2026",
                    "data": init_etat_dossier_vide()
                }
                st.session_state["dossier_actif_cle"] = cle_nv
                charger_dossier_dans_session(cle_nv)
                del st.session_state["proposition_nouveau_dossier"]
                st.rerun()
        with cp2:
            if st.button("❌ Ignorer", key="btn_ign_prop"):
                del st.session_state["proposition_nouveau_dossier"]
                st.rerun()

    liste_cles_dossiers = list(st.session_state["dossiers_clients"].keys())
    dossier_selectionne = st.selectbox(
        "Dossier client actif :",
        liste_cles_dossiers,
        index=liste_cles_dossiers.index(st.session_state["dossier_actif_cle"])
    )
    if dossier_selectionne != st.session_state["dossier_actif_cle"]:
        sauvegarder_session_dans_dossier(st.session_state["dossier_actif_cle"])
        st.session_state["dossier_actif_cle"] = dossier_selectionne
        charger_dossier_dans_session(dossier_selectionne)
        st.rerun()

    dos_actif = st.session_state["dossiers_clients"][st.session_state["dossier_actif_cle"]]

    with st.expander("➕ Créer / Modifier la Fiche Client", expanded=False):
        mode_fiche = st.radio("Action :", ["Modifier le dossier actif", "Créer un nouveau client"], horizontal=True)
        nv_nom = st.text_input("Raison Sociale :", value="" if mode_fiche == "Créer un nouveau client" else dos_actif["raison_sociale"])
        nv_ninea = st.text_input("NINEA / NCC / IFU :", value="" if mode_fiche == "Créer un nouveau client" else dos_actif.get("identifiant_fiscal", ""))
        nv_rccm = st.text_input("RCCM / RC :", value="" if mode_fiche == "Créer un nouveau client" else dos_actif.get("rccm", ""))
        nv_adr = st.text_input("Adresse :", value="" if mode_fiche == "Créer un nouveau client" else dos_actif.get("adresse", ""))
        nv_secteur = st.selectbox("Secteur :", [
            "Commerce, Négoce & Prestations",
            "Courtage d'Assurance (Code CIMA)",
            "BTP, Immobilier & Industrie",
            "Cabinet de Conseil / Profession Libérale"
        ], index=0)
        nv_pays = st.selectbox("Juridiction :", [
            "Sénégal (SN - OHADA / CGI / IPRES-CSS)",
            "Côte d'Ivoire (CI - OHADA / CGI / CNPS)",
            "Zone UEMOA / CEMAC (OHADA Général)"
        ], index=0)
        nv_regime = st.selectbox("Mode de démarrage :", [
            "Démarrage à zéro (Transition Informel -> Formel)",
            "Reprise de comptabilité en cours d'exercice"
        ], index=0)
        nv_exo = st.text_input("Exercice comptable :", value="2026")
        if st.button("💾 Enregistrer la Fiche", type="primary"):
            if nv_nom.strip():
                if mode_fiche == "Créer un nouveau client":
                    sauvegarder_session_dans_dossier(st.session_state["dossier_actif_cle"])
                    cle_new = f"{nv_nom.strip()[:25]} ({nv_exo})"
                    st.session_state["dossiers_clients"][cle_new] = {
                        "raison_sociale": nv_nom.strip(),
                        "secteur": nv_secteur,
                        "pays": nv_pays,
                        "identifiant_fiscal": nv_ninea.strip(),
                        "rccm": nv_rccm.strip(),
                        "adresse": nv_adr.strip(),
                        "regime_depart": nv_regime,
                        "exercice": nv_exo.strip(),
                        "data": init_etat_dossier_vide()
                    }
                    st.session_state["dossier_actif_cle"] = cle_new
                    charger_dossier_dans_session(cle_new)
                else:
                    dos_actif.update({
                        "raison_sociale": nv_nom.strip(),
                        "secteur": nv_secteur,
                        "pays": nv_pays,
                        "identifiant_fiscal": nv_ninea.strip(),
                        "rccm": nv_rccm.strip(),
                        "adresse": nv_adr.strip(),
                        "regime_depart": nv_regime,
                        "exercice": nv_exo.strip()
                    })
                sauvegarder_session_dans_dossier(st.session_state["dossier_actif_cle"])
                st.success("✅ Fiche client enregistrée !")
                st.rerun()
    st.divider()
    pole_choisi = st.radio(
        "🧭 NAVIGATION PAR PÔLE MÉTIER :",
        [
            "🏢 1. Dossier, Reprise & États SYSCOHADA",
            "📒 2. Comptabilité, Factures & Tiers",
            "🏦 3. Trésorerie, Banques & Prévisions",
            "👥 4. RH, Paie & Déclarations (e-Tax/DSN)",
            "🤖 5. Direction, Courbes, IA & Veille",
            "🩺 6. Consultation Client, Devis & IA",
            "🏦 7. DAF, Banque d'Affaires & Placements"
        ]
    )

    st.divider()
    st.caption(f"📁 **Dossier :** {dos_actif['raison_sociale']}")
    st.caption(f"🆔 **NINEA/NCC :** {dos_actif.get('identifiant_fiscal') or 'Non renseigné'}")
    st.caption(f"🏛️ **RCCM :** {dos_actif.get('rccm') or 'Non renseigné'}")

    st.divider()
    with st.expander("🛡️ Sécurité, Sauvegarde & Santé PC", expanded=False):
        try:
            total_d, used_d, free_d = shutil.disk_usage(".")
            pct_libre = round((free_d / total_d) * 100, 1)
            st.caption(f"💽 **Disque libre :** {free_d // (1024**3)} Go ({pct_libre} %)")
            if pct_libre < 10:
                st.error("⚠️ Espace disque critique (< 10 %) : risque de ralentissement ou panne !")
        except Exception:
            pass

        st.download_button(
            "💾 Télécharger Sauvegarde Complète (.json)",
            data=serialiser_dossiers().encode("utf-8"),
            file_name=f"AKSION_FINEX_Backup_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
            mime="application/json",
            use_container_width=True
        )
        f_rest = st.file_uploader("♻️ Restaurer une sauvegarde (.json)", type=["json"], key="up_restore_db")
        if f_rest is not None:
            if st.button("✅ Confirmer la restauration", type="primary", use_container_width=True):
                st.session_state["dossiers_clients"] = charger_dossiers_depuis_json(f_rest.getvalue().decode("utf-8"))
                st.session_state["dossier_actif_cle"] = list(st.session_state["dossiers_clients"].keys())[0]
                charger_dossier_dans_session(st.session_state["dossier_actif_cle"])
                sauvegarder_session_dans_dossier(st.session_state["dossier_actif_cle"])
                st.success("✅ Base complète restaurée !")
                st.rerun()

col_hdr_logo, col_hdr_txt = st.columns([1, 5])
with col_hdr_logo:
    try:
        st.image("logo_aksion_bleu.jpg", use_container_width=True)
    except Exception:
        pass
with col_hdr_txt:
    st.markdown(f"""
    <div class="main-header">
        <h1>⚖️ AKSION FINEX — {dos_actif['raison_sociale'].upper()}</h1>
        <p><b>Audit • Finance • Conseil SYSCOHADA</b> | <b>Secteur :</b> {dos_actif['secteur']} | <b>Exercice :</b> {dos_actif['exercice']}</p>
    </div>
    """, unsafe_allow_html=True)

contexte = {
    "dos": dos_actif,
    "pays_actif": dos_actif["pays"],
    "lire_un_fichier": lire_un_fichier,
    "lire_plusieurs_fichiers": lire_plusieurs_fichiers,
    "trouver_index_colonne": trouver_index_colonne,
    "nettoyer_montant": nettoyer_montant,
    "convertir_date_propre": convertir_date_propre,
    "extraire_solde_automatique": extraire_solde_automatique,
    "nettoyer_texte_pdf": nettoyer_texte_pdf,
    "enregistrer_operation_comptable": enregistrer_operation_comptable,
    "creer_titre_ouvert": creer_titre_ouvert,
    "detecter_identite_document": detecter_identite_document,
    "attribuer_chrono_classement": attribuer_chrono_classement,
    "init_etat_dossier_vide": init_etat_dossier_vide,
    "charger_dossier_dans_session": charger_dossier_dans_session,
    "sauvegarder_session_dans_dossier": sauvegarder_session_dans_dossier
}

if pole_choisi.startswith("🏢 1."):
    pole1_dossier.afficher(contexte)
elif pole_choisi.startswith("📒 2."):
    pole2_compta.afficher(contexte)
elif pole_choisi.startswith("🏦 3."):
    pole3_finances.afficher(contexte)
elif pole_choisi.startswith("👥 4."):
    pole4_rh_fiscal.afficher(contexte)
elif pole_choisi.startswith("🤖 5."):
    pole5_direction_ia.afficher(contexte)
elif pole_choisi.startswith("🩺 6."):
    pole6_consultation_ia.afficher(contexte)
elif pole_choisi.startswith("🏦 7."):
    pole7_ingenierie_fin.afficher(contexte)

sauvegarder_session_dans_dossier(st.session_state["dossier_actif_cle"])
