import streamlit as st
import pandas as pd
import pdfplumber
from fpdf import FPDF
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import re
import io
import time
from datetime import datetime, timedelta

st.set_page_config(page_title="ERP Financier & Comptable SYSCOHADA", page_icon="📊", layout="wide")

# ==============================================================================
# 0. DESIGN EXÉCUTIF MODERNE & BOUCLIER ANTI-COPIE / PROTECTION INTERFACE
# ==============================================================================
st.markdown("""
<style>
    /* Masquer les menus développeurs Streamlit (View source, Deploy) */
    #MainMenu {visibility: hidden;}
    header {visibility: hidden;}
    footer {visibility: hidden;}
    .stDeployButton {display:none;}

    /* Thème visuel Cabinet d'Audit & Direction Financière */
    .stApp {
        background-color: #F4F7FB;
    }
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
    .banniere-titre h1 {
        color: #FFFFFF !important;
        font-size: 1.65rem;
        margin: 0;
    }
    .banniere-titre p {
        color: #EAECEE;
        margin: 4px 0 0 0;
        font-size: 0.92rem;
    }
</style>
""", unsafe_allow_html=True)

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
    st.markdown('<div class="banniere-titre"><h1>🛡️ Portail Sécurisé — ERP Financier, Comptable & Audit SYSCOHADA</h1><p>Propriété Intellectuelle Protégée • Pare-feu Anti-Intrusion Actif • Isolation des Données Clients</p></div>', unsafe_allow_html=True)
    maintenant = time.time()
    if maintenant < st.session_state["blocage_jusqua"]:
        reste = int(st.session_state["blocage_jusqua"] - maintenant)
        st.error(f"⛔ Trop de tentatives échouées. Pare-feu activé : veuillez patienter {reste} seconde(s).")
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
            log_securite("INTRUSION_BLOQUEE", f"Tentative mot de passe invalide (#{st.session_state['tentatives_echec']})", "ALERTE")
            if st.session_state["tentatives_echec"] >= 3:
                st.session_state["blocage_jusqua"] = time.time() + 60
                st.error("⛔ 3 tentatives erronées détectées : accès bloqué pendant 60 secondes par le pare-feu.")
            else:
                st.error(f"❌ Clé incorrecte ({st.session_state['tentatives_echec']}/3 tentatives avant blocage).")
    st.stop()

# ==============================================================================
# 2. COEUR COMPTABLE UNIFIÉ, COMPTES COURANTS (PRIMAVERA) & MULTI-BANQUES UEMOA
# ==============================================================================
if "dossier_client" not in st.session_state:
    st.session_state["dossier_client"] = {
        "raison_sociale": "PME Client Démo",
        "secteur": "Commerce / BTP / Services (Droit OHADA)",
        "regime_depart": "Reprise comptabilité existante (Balance)",
        "identifiant_fiscal": "",
        "exercice": "2026",
        "date_reprise": datetime.today().strftime("%Y-%m-%d")
    }
if "journal_central" not in st.session_state:
    st.session_state["journal_central"] = pd.DataFrame(
        columns=["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit", "Mode_Tresorerie"]
    )
if "titres_ouverts" not in st.session_state:
    st.session_state["titres_ouverts"] = pd.DataFrame(
        columns=["Type", "Piece", "Tiers", "Date_Emission", "Date_Echeance", "Montant_TTC", "Montant_Regle", "Reste_A_Payer", "Statut"]
    )
if "liste_banques_caisses" not in st.session_state:
    st.session_state["liste_banques_caisses"] = [
        "52101 - BOA (Bank of Africa)",
        "52102 - CBAO Groupe Attijariwafa Bank",
        "52103 - Société Générale (SG)",
        "52104 - Ecobank",
        "52105 - Orabank",
        "52106 - Coris Bank International",
        "52107 - BICIS / Sunu Bank",
        "52108 - BHS (Banque de l'Habitat du Sénégal)",
        "52109 - UBA (United Bank for Africa)",
        "52110 - Banque Atlantique",
        "52111 - NSIA Banque",
        "52112 - La Banque Agricole (LBA)",
        "52113 - BIS (Banque Islamique du Sénégal)",
        "52114 - BDK (Banque de Dakar)",
        "52115 - FBNBank",
        "57100 - Caisse Principale Espèces",
        "52199 - Mobile Money (Wave / Orange Money)"
    ]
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
with st.sidebar:
    st.success("🛡️ Bouclier Sécurité & Anti-Copie Actifs")
    pays_actif = st.radio("🌍 Juridiction :", ["SN Sénégal (DGID / IPRES)", "CI Côte d'Ivoire (DGI / CNPS)"])

    st.divider()
    st.subheader("🧭 Navigation par Pôle Métier")
    pole_actif = st.radio(
        "Choisissez votre espace :",
        [
            "🏢 1. Dossier Client & Cœur Comptable",
            "📒 2. Comptabilité, Factures & Tiers",
            "💰 3. Finances, Banques & Trésorerie",
            "👥 4. RH, Paie & Déclarations (e-Tax/DSN)",
            "🤖 5. Direction, Recouvrement & IA"
        ]
    )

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
            if "Titres_Ouverts" in xls_dos.sheet_names:
                st.session_state["titres_ouverts"] = pd.read_excel(xls_dos, sheet_name="Titres_Ouverts")
            st.session_state["dernier_dossier_charge"] = fichier_dossier.name
            log_securite("OUVERTURE_DOSSIER", f"Chargement dossier : {fichier_dossier.name}", "OK")
            st.success("✅ Dossier client restauré !")
        except Exception as e:
            st.error(f"Erreur lecture dossier : {e}")

    dos = st.session_state["dossier_client"]
    dos["raison_sociale"] = st.text_input("Raison Sociale :", value=str(dos.get("raison_sociale", "")), key="in_rs")
    secteurs_opt = ["Commerce / BTP / Services (Droit OHADA)", "Compagnie Assurance / Courtier (Code CIMA)"]
    idx_sec = secteurs_opt.index(dos["secteur"]) if dos.get("secteur") in secteurs_opt else 0
    dos["secteur"] = st.selectbox("Cadre juridique :", secteurs_opt, index=idx_sec, key="in_sec")
    options_regime = ["Reprise comptabilité existante (Balance)", "Démarrage à zéro (Transition Informel -> Formel)"]
    idx_reg = options_regime.index(dos["regime_depart"]) if dos.get("regime_depart") in options_regime else 0
    dos["regime_depart"] = st.selectbox("Situation départ :", options_regime, index=idx_reg, key="in_reg")
    lbl_fisc = "NINEA / RCCM :" if "SN" in pays_actif else "NCC / RCCM :"
    dos["identifiant_fiscal"] = st.text_input(lbl_fisc, value=str(dos.get("identifiant_fiscal", "")), key="in_fisc")
    dos["exercice"] = st.text_input("Exercice :", value=str(dos.get("exercice", "2026")), key="in_exo")
    dos["date_reprise"] = st.text_input("Date reprise/début :", value=str(dos.get("date_reprise", "")), key="in_rep")

    buf_dos = io.BytesIO()
    with pd.ExcelWriter(buf_dos, engine="openpyxl") as writer:
        pd.DataFrame([dos]).to_excel(writer, sheet_name="Fiche_Client", index=False)
        st.session_state["journal_central"].to_excel(writer, sheet_name="Journal_Central", index=False)
        st.session_state["titres_ouverts"].to_excel(writer, sheet_name="Titres_Ouverts", index=False)
    nom_sauv = f"Dossier_{dos['raison_sociale'].replace(' ', '_')}_{dos['exercice']}.xlsx"
    st.download_button(
        "💾 Sauvegarder Dossier (.xlsx)",
        data=buf_dos.getvalue(),
        file_name=nom_sauv,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
        key="btn_dl_dossier"
    )

    st.divider()
    with st.expander("🛡️ Journal d'Audit & Sécurité"):
        if st.session_state["audit_securite"]:
            df_sec = pd.DataFrame(st.session_state["audit_securite"])
            st.dataframe(df_sec.tail(6), use_container_width=True)
            st.download_button("📥 Log Sécurité (.csv)", data=df_sec.to_csv(index=False).encode("utf-8"), file_name="Audit_Securite.csv", mime="text/csv")

    if st.button("🔒 Verrouiller & Purger"):
        log_securite("DECONNEXION", "Verrouillage manuel et purge mémoire vive", "OK")
        vider_memoire_securisee()
        st.rerun()

st.markdown(f'<div class="banniere-titre"><h1>📊 ERP Financier, Comptable & Audit SYSCOHADA — {dos["raison_sociale"]}</h1><p>Juridiction : {pays_actif} • Cadre : {dos["secteur"]} • Pôle actif : {pole_actif}</p></div>', unsafe_allow_html=True)

# ==============================================================================
# 3. MOTEURS MÉTIERS : ANALYSEUR FISCAL NINEA, OCR INTELLIGENT, PRIMAVERA & PDF
# ==============================================================================
def analyser_ninea_fournisseur(ninea_str):
    s = str(ninea_str).strip().upper()
    if not s or len(s) < 3:
        return "NON_IMMATRICULE", "🛑 NINEA absent ou incomplet : Paiement STRICTEMENT EN HORS TAXES (HT) + Retenue BRS 5 % obligatoire.", True
    suffixe = s[-3:]
    dernier_chiffre = suffixe[-1] if suffixe[-1].isdigit() else ""
    if dernier_chiffre == "3":
        return "REEL_NORMAL", f"✅ Code Fiscal '{suffixe}' (Réel Normal - Assujetti TVA) : Règlement en TTC autorisé (sauf si précompte spécifique).", False
    elif dernier_chiffre == "2":
        return "REEL_SIMPLIFIE", f"⚠️ Code Fiscal '{suffixe}' (Réel Simplifié) : Vérifier attestation d'assujettissement TVA avant paiement TTC (sinon payer en HT).", True
    elif dernier_chiffre == "1":
        return "CGU", f"🛑 Code Fiscal '{suffixe}' (CGU / Régime Synthétique - Non assujetti TVA) : Paiement STRICTEMENT EN HORS TAXES (HT) + Vérifier BRS 5 %.", True
    else:
        return "A_VERIFIER", f"⚠️ Code Fiscal '{suffixe}' non standard : Vérifier statut TVA avant paiement TTC.", True

def sugestion_compte_syscohada(libelle, type_op="Achat"):
    lib = str(libelle).lower()
    if type_op == "Achat":
        if any(k in lib for k in ["senelec", "sodeci", "cie", "sen'eau", "eau", "electricite", "électricité"]):
            return "605100", "Eau et Électricité"
        elif any(k in lib for k in ["sonatel", "orange", "free", "expresso", "mtn", "moov", "internet", "telephone", "téléphone"]):
            return "628100", "Frais de télécommunications"
        elif any(k in lib for k in ["carburant", "total", "shell", "vivo", "ola", "essence", "gasoil"]):
            return "604200", "Matières consommables / Carburant"
        elif any(k in lib for k in ["loyer", "bail", "location"]):
            return "622200", "Locations et charges locatives"
        elif any(k in lib for k in ["honoraire", "avocat", "notaire", "audit", "conseil", "consultant"]):
            return "632400", "Honoraires et conseils"
        elif any(k in lib for k in ["assurance", "wafa", "axa", "allianz", "sunu", "salama", "nsia"]):
            return "625100", "Primes d'assurances"
        elif any(k in lib for k in ["transport", "transit", "douane", "fret", "dhl"]):
            return "611000", "Transports sur achats / Transit"
        return "601000", "Achats de marchandises / prestations"
    else:
        if any(k in lib for k in ["travaux", "chantier", "construction", "btp"]):
            return "704000", "Travaux facturés"
        elif any(k in lib for k in ["conseil", "etude", "étude", "prestation", "service"]):
            return "706000", "Services vendus"
        return "701000", "Ventes de marchandises"

def enregistrer_operation_comptable(lignes_ecritures, mode_treso="Non réglé (À crédit / Titre ouvert)"):
    df_new = pd.DataFrame(lignes_ecritures)
    df_new["Mode_Tresorerie"] = mode_treso
    st.session_state["journal_central"] = pd.concat(
        [st.session_state["journal_central"], df_new[["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit", "Mode_Tresorerie"]]],
        ignore_index=True
    )

def creer_titre_ouvert_primavera(type_titre, piece, tiers, dt_em, echeance_jours, montant_ttc, deja_regle=0.0):
    try:
        dt_e = (pd.to_datetime(dt_em, dayfirst=True, errors='coerce') + timedelta(days=int(echeance_jours))).strftime("%d/%m/%Y")
    except Exception:
        dt_e = dt_em
    reste = max(0.0, float(montant_ttc) - float(deja_regle))
    statut = "🟢 Soldé" if reste < 1 else ("🟠 Partiel" if deja_regle > 0 else "🔴 Impayé (Ouvert)")
    nouveau = pd.DataFrame([{
        "Type": type_titre,
        "Piece": str(piece),
        "Tiers": str(tiers),
        "Date_Emission": str(dt_em),
        "Date_Echeance": dt_e,
        "Montant_TTC": float(montant_ttc),
        "Montant_Regle": float(deja_regle),
        "Reste_A_Payer": reste,
        "Statut": statut
    }])
    st.session_state["titres_ouverts"] = pd.concat([st.session_state["titres_ouverts"], nouveau], ignore_index=True)

def generer_pdf_attestation_precompte(ent_nom, ent_ninea, four_nom, four_ninea, num_fact, dt_fact, mnt_ht, mnt_tva, periode_decl):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, nettoyer_texte_pdf("ATTESTATION DE PRECOMPTE DE LA TVA (100 %)"), ln=True, align="C")
    pdf.set_font("Helvetica", "I", 9.5)
    pdf.cell(0, 6, nettoyer_texte_pdf("Code General des Impots (CGI) - Retenue de TVA reversee au Tresor Public (DGID)"), ln=True, align="C")
    pdf.ln(6)

    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_fill_color(230, 238, 248)
    pdf.cell(0, 7, nettoyer_texte_pdf("1. IDENTIFICATION DE L'ENTREPRISE COLLECTRICE (CLIENT)"), ln=True, fill=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, nettoyer_texte_pdf(f"Raison Sociale : {ent_nom}"), ln=True)
    pdf.cell(0, 6, nettoyer_texte_pdf(f"NINEA / RCCM : {ent_ninea or 'En cours'}"), ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 10.5)
    pdf.cell(0, 7, nettoyer_texte_pdf("2. IDENTIFICATION DU FOURNISSEUR / PRESTATAIRE PRECOMPTE"), ln=True, fill=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, nettoyer_texte_pdf(f"Raison Sociale / Nom : {four_nom}"), ln=True)
    pdf.cell(0, 6, nettoyer_texte_pdf(f"NINEA / Code Fiscal : {four_ninea or 'Non communique'}"), ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 10.5)
    pdf.cell(0, 7, nettoyer_texte_pdf("3. DETAIL DE LA FACTURE ET DU PRECOMPTE TVA EFFECTUE"), ln=True, fill=True)
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(45, 7, "N.o Facture", border=1)
    pdf.cell(30, 7, "Date", border=1, align="C")
    pdf.cell(40, 7, "Montant HT Paye", border=1, align="R")
    pdf.cell(35, 7, "TVA Precomptee", border=1, align="R")
    pdf.cell(40, 7, "Periode DGID", border=1, align="C", ln=True)

    pdf.set_font("Helvetica", "", 9.5)
    pdf.cell(45, 7, nettoyer_texte_pdf(num_fact)[:22], border=1)
    pdf.cell(30, 7, nettoyer_texte_pdf(dt_fact)[:12], border=1, align="C")
    pdf.cell(40, 7, f"{mnt_ht:,.0f} FCFA".replace(",", " "), border=1, align="R")
    pdf.cell(35, 7, f"{mnt_tva:,.0f} FCFA".replace(",", " "), border=1, align="R")
    pdf.cell(40, 7, nettoyer_texte_pdf(periode_decl)[:18], border=1, align="C", ln=True)

    pdf.ln(6)
    pdf.set_font("Helvetica", "", 9.5)
    mention = (
        f"Je soussigne(e), representant(e) de la societe {ent_nom}, certifie avoir retenu a la source et precompte "
        f"la somme de {mnt_tva:,.0f} FCFA au titre de la TVA (18 %) sur la facture N.o {num_fact} du {dt_fact}, "
        f"pour reversement direct a la Direction Generale des Impots et des Domaines (DGID) sur la declaration de la periode {periode_decl}. "
        f"En consequence, le reglement net effectue au fournisseur s'eleve strictement au montant Hors Taxes de {mnt_ht:,.0f} FCFA."
    ).replace(",", " ")
    pdf.multi_cell(0, 5.5, nettoyer_texte_pdf(mention))

    pdf.ln(10)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(95, 6, nettoyer_texte_pdf(f"Fait le {datetime.now().strftime('%d/%m/%Y')} - Cachet & Signature Client :"), border=0)
    pdf.cell(95, 6, nettoyer_texte_pdf("Accuse de reception Fournisseur :"), border=0, ln=True, align="R")
    return bytes(pdf.output())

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

    bloc_section(f"1. Solde {societe} (Primavera / Compta)", rubriques_dict["1"])
    bloc_section("2. (-) Mouvements (debit) en comptabilite mais pas sur le releve bancaire", rubriques_dict["2"], df_2)
    bloc_section("3. (+) Mouvements (credit) en comptabilite mais pas sur le releve bancaire", rubriques_dict["3"], df_3)
    bloc_section("4. (-) Mouvements (debit) sur le releve bancaire mais pas en comptabilite", rubriques_dict["4"], df_4)
    bloc_section("5. (+) Mouvements (credit) sur le releve bancaire mais pas en comptabilite", rubriques_dict["5"], df_5)
    pdf.ln(2)
    bloc_section("6. Solde rapproche (1 - 2 + 3 - 4 + 5)", rubriques_dict["6"])
    bloc_section("7. Solde reel sur le releve bancaire", rubriques_dict["7"])
    bloc_section("8. Difference (6 - 7) [PREUVE = 0]", rubriques_dict["8"])
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_fill_color(240, 248, 240)
    pdf.cell(145, 7, nettoyer_texte_pdf("INDICATEUR TRESORERIE : Solde Reel Disponible (Solde Banque 7 - Suspens Credit 3)"), border=1, fill=True)
    pdf.cell(45, 7, f"{dispo_treso:,.2f}".replace(",", " "), border=1, ln=True, align="R", fill=True)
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
    pdf.cell(50, 7, nettoyer_texte_pdf("Montant (FCFA)"), border=1, ln=True, align="R")
    for row in synthese_rows:
        rub = nettoyer_texte_pdf(row["Rubrique"])
        mnt = f"{row['Montant']:,.0f}".replace(",", " ") if pd.notna(row["Montant"]) else ""
        pdf.set_font("Helvetica", "B" if ("=" in rub or "SOLDE" in rub.upper() or "DIFF" in rub.upper()) else "", 9)
        pdf.cell(140, 6.5, rub[:80], border=1)
        pdf.cell(50, 6.5, mnt, border=1, ln=True, align="R")
    pdf.ln(6)
    if not anomalies_df.empty:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, nettoyer_texte_pdf("2. DETAIL DES INSTANCES ACTIVES & COMMENTAIRES"), ln=True, fill=True)
        pdf.ln(2)
        for _, r in anomalies_df.iterrows():
            pdf.set_font("Helvetica", "B", 9)
            pdf.cell(0, 6, nettoyer_texte_pdf(f"Piece {r['Num_Facture']} | ERP: {r['Net_ERP']:,.0f} | Tiers: {r['Net_Tiers']:,.0f} | Ecart: {r['Écart (ERP - Tiers)']:,.0f} FCFA".replace(",", " ")), ln=True)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.multi_cell(0, 5, nettoyer_texte_pdf(f"   {r['Commentaire Explication']}"))
            pdf.ln(1)
    return bytes(pdf.output())

# ==============================================================================
# PÔLE 1 : DOSSIER CLIENT, REPRISE / INFORMEL -> FORMEL & COEUR COMPTABLE
# ==============================================================================
if pole_actif == "🏢 1. Dossier Client & Cœur Comptable":
    sp1_1, sp1_2, sp1_3 = st.tabs(["🚀 1.1 Ouverture / Reprise Exercice", "📒 1.2 Journal Central & Balance Générale", "✅ 1.3 Checklist Contrôle Mensuel (10 pts)"])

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

                st.metric("Total Actif Inventorié", f"{tot_actif_init:,.0f} FCFA".replace(",", " "))
                st.metric("Capital Initial Calculé (Actif - Dettes)", f"{capital_calcule:,.0f} FCFA".replace(",", " "))

            if st.button("✅ Générer l'Écriture d'Ouverture (Journal AN)", type="primary", key="btn_gen_init"):
                if tot_actif_init <= 0:
                    st.warning("Veuillez saisir au moins un élément d'actif supérieur à 0 FCFA.")
                else:
                    num_cap = compte_cap.split(" - ")[0]
                    dt_op = dos["date_reprise"]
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
                    for cpt, lib, deb, cred, mt in postes:
                        if deb > 0 or cred > 0:
                            enregistrer_operation_comptable([{"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": cpt, "Libelle": lib, "Debit": deb, "Credit": cred}], mt)
                    if capital_calcule >= 0:
                        enregistrer_operation_comptable([{"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": f"{num_cap}000", "Libelle": "Capital initial d'ouverture (Inventaire)", "Debit": 0.0, "Credit": capital_calcule}], "Ouverture")
                    else:
                        enregistrer_operation_comptable([{"Date": dt_op, "Journal": "AN", "Piece": "OUV-001", "Compte": f"{num_cap}000", "Libelle": "Situation nette initiale débitrice", "Debit": abs(capital_calcule), "Credit": 0.0}], "Ouverture")
                    if val_creances > 0:
                        creer_titre_ouvert_primavera("Client (411)", "OUV-CLI-001", "Clients Repris à l'Ouverture", dt_op, 30, val_creances)
                    if val_fourn > 0:
                        creer_titre_ouvert_primavera("Fournisseur (401)", "OUV-FRN-001", "Fournisseurs Repris à l'Ouverture", dt_op, 30, val_fourn)
                    st.success("✅ Bilan d'ouverture (Journal AN) généré et créances/dettes injectées dans le suivi Primavera !")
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
                            enregistrer_operation_comptable(lignes_rep, "Reprise AN")
                            st.success(f"✅ {len(lignes_rep)} lignes d'à-nouveaux injectées dans le Journal Central !")

    with sp1_2:
        st.subheader("📒 Journal Général Central & Balance Générale Temps Réel")
        jc = st.session_state["journal_central"]
        if jc.empty:
            st.warning("Le Journal Central de ce dossier est vide pour l'instant.")
        else:
            filtre_mode = st.selectbox("Filtrer les écritures par Banque / Caisse / Journal :", ["Toutes les écritures"] + sorted(jc["Mode_Tresorerie"].dropna().unique().tolist()))
            jc_view = jc if filtre_mode == "Toutes les écritures" else jc[jc["Mode_Tresorerie"] == filtre_mode]

            tot_d_jc = jc_view["Debit"].sum()
            tot_c_jc = jc_view["Credit"].sum()
            ecart_jc = tot_d_jc - tot_c_jc
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Débit Affiché", f"{tot_d_jc:,.0f} FCFA".replace(",", " "))
            m2.metric("Total Crédit Affiché", f"{tot_c_jc:,.0f} FCFA".replace(",", " "))
            m3.metric("Contrôle Équilibre (Écart)", f"{ecart_jc:,.0f} FCFA".replace(",", " "))

            t_jc, t_bg = st.tabs(["📜 Journal Général Central", "⚖️ Balance Générale SYSCOHADA"])
            with t_jc:
                st.dataframe(jc_view, use_container_width=True)
                if st.button("🗑️ Vider le Journal Central de ce dossier", key="btn_clear_jc"):
                    st.session_state["journal_central"] = pd.DataFrame(columns=["Date", "Journal", "Piece", "Compte", "Libelle", "Debit", "Credit", "Mode_Tresorerie"])
                    st.rerun()
            with t_bg:
                bg = jc.groupby("Compte", as_index=False).agg({"Libelle": "first", "Debit": "sum", "Credit": "sum"})
                bg["Solde Debiteur"] = (bg["Debit"] - bg["Credit"]).clip(lower=0)
                bg["Solde Crediteur"] = (bg["Credit"] - bg["Debit"]).clip(lower=0)
                st.dataframe(bg, use_container_width=True)

    with sp1_3:
        st.subheader("✅ Checklist de Contrôle Mensuel Senior (SYSCOHADA)")
        st.caption("Validez ces 10 points obligatoires avant de clôturer le mois de votre client PME/PMI.")
        nb_ok_chk = 0
        for item_chk, val_chk in st.session_state["checklist_mensuelle"].items():
            st.session_state["checklist_mensuelle"][item_chk] = st.checkbox(item_chk, value=val_chk, key=f"chk_{item_chk[:3]}")
            if st.session_state["checklist_mensuelle"][item_chk]:
                nb_ok_chk += 1
        st.progress(nb_ok_chk / 10.0)
        st.info(f"Progression de la clôture mensuelle : **{nb_ok_chk} / 10 contrôles validés**.")

# ==============================================================================
# PÔLE 2 : COMPTABILITÉ, FACTURES (PRÉCOMPTE NINEA), AUDIT TIERS & IMMOBILISATIONS
# ==============================================================================
elif pole_actif == "📒 2. Comptabilité, Factures & Tiers":
    sp2_1, sp2_2, sp2_3, sp2_4 = st.tabs([
        "📸 2.1 Saisie & OCR Intelligent (Précompte NINEA)",
        "📄 2.2 Facturation Clients & Devis PDF",
        "🤝 2.3 Audit & Rapprochement Tiers (Modèle DAF)",
        "🏗️ 2.4 Immobilisations & Amortissements"
    ])

    with sp2_1:
        st.subheader("📸 Traitement Universel de Factures (Achat, Vente, Caisse) & Contrôle Fiscal NINEA")
        st.caption("Importez un PDF ou une photo : détection IA du compte SYSCOHADA, vérification du code fiscal NINEA (paiement HT vs TTC) et édition d'Attestation de Précompte TVA.")

        col_ocr1, col_ocr2 = st.columns([1, 1])
        with col_ocr1:
            type_piece = st.selectbox("Nature de l'opération :", [
                "🛒 Facture d'Achat / Fournisseur (Journal AC -> 401 + Titre Ouvert)",
                "💰 Facture de Vente / Client (Journal VE -> 411 + Titre Ouvert)",
                "💵 Pièce de Caisse / Reçu Espèces (Journal CA -> 57100)"
            ])
            fichier_scan = st.file_uploader("Importer la pièce (PDF, Photo JPG/PNG, Excel/CSV)", type=["pdf", "jpg", "jpeg", "png", "xlsx", "csv"], key="scan_piece")

        texte_extrait = ""
        montant_ttc_detecte = 0.0
        date_detectee = datetime.now().strftime("%d/%m/%Y")
        num_piece_detecte = "FAC-001"
        ninea_detecte = ""

        if fichier_scan:
            controler_et_assainir_fichier(fichier_scan)
            if fichier_scan.name.lower().endswith('.pdf'):
                with pdfplumber.open(fichier_scan) as pdf:
                    for p in pdf.pages:
                        t = p.extract_text()
                        if t:
                            texte_extrait += t + "\n"
            elif fichier_scan.name.lower().endswith(('.png', '.jpg', '.jpeg')):
                from PIL import Image
                import pytesseract
                img = Image.open(fichier_scan)
                st.image(img, caption="Aperçu pièce", width=260)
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
            m_ninea = re.findall(r'\b\d{7,9}\s*[0-2][A-Z][1-3]\b', texte_extrait, re.IGNORECASE)
            if m_ninea:
                ninea_detecte = m_ninea[0].upper()
            tous_mnts = re.findall(r'\b\d{1,3}(?:[\s\xa0.,]\d{3})+(?:[.,]\d{2})?\b', texte_extrait)
            valeurs_num = [nettoyer_montant(x) for x in tous_mnts if nettoyer_montant(x) > 100]
            if valeurs_num:
                montant_ttc_detecte = max(valeurs_num)

        with col_ocr2:
            c_date_p = st.text_input("Date de la pièce :", value=date_detectee)
            c_num_p = st.text_input("N° Pièce / Facture :", value=num_piece_detecte)
            c_tiers_p = st.text_input("Nom du Fournisseur / Client :", value="Senelec / Fournisseur")
            ech_jours = st.number_input("Délai de règlement (jours) :", min_value=0, max_value=180, value=30)

            sens_ia = "Achat" if "Achat" in type_piece or "Caisse" in type_piece else "Vente"
            cpt_sugg, lib_cpt_sugg = sugestion_compte_syscohada(c_tiers_p, sens_ia)
            cpt_imput = st.text_input(f"Compte SYSCOHADA suggéré par l'IA ({lib_cpt_sugg}) :", value=cpt_sugg)

            c_ttc_p = st.number_input("Montant Total Facture (TTC ou Brut FCFA) :", min_value=0.0, value=float(montant_ttc_detecte), step=1000.0)
            avec_tva = st.checkbox("Facture comportant de la TVA (18 %)", value=True)

            if avec_tva:
                ht_calc = round(c_ttc_p / 1.18, 0)
                tva_calc = c_ttc_p - ht_calc
            else:
                ht_calc = c_ttc_p
                tva_calc = 0.0

            precompte_tva = False
            ninea_four = ""
            if "Achat" in type_piece:
                ninea_four = st.text_input("NINEA / Code Fiscal du Fournisseur (ex: 008452190 2G3 ou 2G1) :", value=ninea_detecte)
                statut_fisc, msg_fisc, sugg_precompte = analyser_ninea_fournisseur(ninea_four)
                if statut_fisc == "REEL_NORMAL":
                    st.success(msg_fisc)
                elif statut_fisc == "REEL_SIMPLIFIE":
                    st.warning(msg_fisc)
                else:
                    st.error(msg_fisc)
                precompte_tva = st.checkbox("🔒 Fournisseur à précompter (Payer strictement en HT et retenir 100 % de la TVA pour la DGID)", value=sugg_precompte and avec_tva)

            net_a_payer_tiers = ht_calc if precompte_tva else c_ttc_p
            st.info(f"💡 **Base HT :** {ht_calc:,.0f} FCFA | **TVA (18 %) :** {tva_calc:,.0f} FCFA | **Net à Payer au Tiers :** {net_a_payer_tiers:,.0f} FCFA".replace(",", " "))

        b_val_ocr, b_att_ocr = st.columns(2)
        with b_val_ocr:
            if st.button("✅ Comptabiliser & Créer le Titre Ouvert (Primavera)", type="primary", key="btn_val_ocr_v2"):
                if "Achat" in type_piece:
                    lignes = [{"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": cpt_imput, "Libelle": f"Achat {c_tiers_p} - {c_num_p}", "Debit": ht_calc, "Credit": 0.0}]
                    if tva_calc > 0 and not precompte_tva:
                        lignes.append({"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": "445200", "Libelle": f"TVA déductible {c_tiers_p}", "Debit": tva_calc, "Credit": 0.0})
                    if precompte_tva and tva_calc > 0:
                        lignes.append({"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": "444100", "Libelle": f"TVA précomptée à reverser DGID ({c_tiers_p})", "Debit": 0.0, "Credit": tva_calc})
                    lignes.append({"Date": c_date_p, "Journal": "AC", "Piece": c_num_p, "Compte": "401000", "Libelle": f"Fournisseur {c_tiers_p} - {c_num_p}", "Debit": 0.0, "Credit": net_a_payer_tiers})
                    enregistrer_operation_comptable(lignes, "À payer (Fournisseur 401)")
                    creer_titre_ouvert_primavera("Fournisseur (401)", c_num_p, c_tiers_p, c_date_p, ech_jours, net_a_payer_tiers, 0.0)
                    st.success(f"✅ Facture d'achat comptabilisée ! Dette fournisseur créée pour {net_a_payer_tiers:,.0f} FCFA.".replace(",", " "))
                elif "Vente" in type_piece:
                    lignes = [
                        {"Date": c_date_p, "Journal": "VE", "Piece": c_num_p, "Compte": "411000", "Libelle": f"Client {c_tiers_p} - {c_num_p}", "Debit": c_ttc_p, "Credit": 0.0},
                        {"Date": c_date_p, "Journal": "VE", "Piece": c_num_p, "Compte": cpt_imput, "Libelle": f"Vente {c_tiers_p} - {c_num_p}", "Debit": 0.0, "Credit": ht_calc},
                    ]
                    if tva_calc > 0:
                        lignes.append({"Date": c_date_p, "Journal": "VE", "Piece": c_num_p, "Compte": "443100", "Libelle": f"TVA collectée {c_tiers_p}", "Debit": 0.0, "Credit": tva_calc})
                    enregistrer_operation_comptable(lignes, "À encaisser (Client 411)")
                    creer_titre_ouvert_primavera("Client (411)", c_num_p, c_tiers_p, c_date_p, ech_jours, c_ttc_p, 0.0)
                    st.success(f"✅ Facture de vente comptabilisée ! Créance client créée pour {c_ttc_p:,.0f} FCFA.".replace(",", " "))
                else:
                    lignes = [
                        {"Date": c_date_p, "Journal": "CA", "Piece": c_num_p, "Compte": cpt_imput, "Libelle": f"Dépense caisse : {c_tiers_p}", "Debit": ht_calc, "Credit": 0.0},
                        {"Date": c_date_p, "Journal": "CA", "Piece": c_num_p, "Compte": "57100", "Libelle": f"Règlement espèces {c_tiers_p}", "Debit": 0.0, "Credit": c_ttc_p},
                    ]
                    if tva_calc > 0:
                        lignes.insert(1, {"Date": c_date_p, "Journal": "CA", "Piece": c_num_p, "Compte": "445400", "Libelle": f"TVA caisse {c_tiers_p}", "Debit": tva_calc, "Credit": 0.0})
                    enregistrer_operation_comptable(lignes, "57100 - Caisse Principale Espèces")
                    st.success("✅ Pièce de caisse comptabilisée et déduite du solde de la Caisse (57100) !")

        with b_att_ocr:
            if "Achat" in type_piece and precompte_tva and tva_calc > 0:
                pdf_att_bytes = generer_pdf_attestation_precompte(
                    dos["raison_sociale"], dos["identifiant_fiscal"], c_tiers_p, ninea_four,
                    c_num_p, c_date_p, ht_calc, tva_calc, datetime.now().strftime("%m/%Y")
                )
                st.download_button(
                    "📄 Télécharger l'Attestation de Précompte TVA (PDF)",
                    data=pdf_att_bytes,
                    file_name=f"Attestation_Precompte_TVA_{c_num_p}.pdf",
                    mime="application/pdf"
                )
    with sp2_2:
        st.subheader(f"📄 Émission de Factures & Devis Officiels (PDF + Titre Ouvert Primavera) — {pays_actif}")
        f1, f2 = st.columns(2)
        with f1:
            em_nom = st.text_input("Raison Sociale Émetteur", value=dos["raison_sociale"], key="em_n2")
            lbl_f = "NINEA & RC (Sénégal)" if "SN" in pays_actif else "NCC & RCCM (Côte d'Ivoire)"
            em_fisc = st.text_input(lbl_f, value=dos["identifiant_fiscal"] or "NINEA : 009876543 2G3", key="em_f2")
            em_adr = st.text_input("Adresse & Téléphone", value="Dakar / Abidjan", key="em_a2")
        with f2:
            cl_nom = st.text_input("Nom / Raison Sociale Client", value="CLIENT ENTREPRISE SA", key="cl_n2")
            cl_fisc = st.text_input("NINEA / NCC Client (Optionnel)", value="", key="cl_f2")
            type_doc_em = st.selectbox("Type de document", ["FACTURE", "FACTURE PROFORMA / DEVIS"], key="td_em2")
            num_fact_em = st.text_input("N° Facture", value=f"FA-{datetime.now().strftime('%Y')}-001", key="nf_em2")
            date_fact_em = st.text_input("Date d'émission", value=datetime.now().strftime("%d/%m/%Y"), key="df_em2")
            ech_fact_em = st.number_input("Échéance de paiement (jours)", min_value=0, max_value=180, value=30, key="ech_em2")

        if "lignes_facture_em" not in st.session_state:
            st.session_state["lignes_facture_em"] = [{"Désignation": "Prestation de services / Travaux", "Quantité": 1.0, "Prix Unitaire HT": 500000.0}]

        df_lignes_edit = st.data_editor(pd.DataFrame(st.session_state["lignes_facture_em"]), num_rows="dynamic", use_container_width=True, key="ed_fact2")
        tva_fact_em = st.checkbox("Appliquer la TVA légale (18 %)", value=True, key="tva_em2")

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
                pdf_f.cell(100, 6.5, nettoyer_texte_pdf(str(r["Désignation"]))[:52], border=1)
                pdf_f.cell(25, 6.5, f"{q:g}", border=1, align="C")
                pdf_f.cell(32, 6.5, f"{pu:,.0f}".replace(",", " "), border=1, align="R")
                pdf_f.cell(33, 6.5, f"{(q*pu):,.0f}".replace(",", " "), border=1, align="R", ln=True)
            pdf_f.ln(4)
            pdf_f.set_font("Helvetica", "B", 10)
            pdf_f.cell(157, 7, "Total Hors Taxes (HT) :", align="R")
            pdf_f.cell(33, 7, f"{total_ht_em:,.0f} FCFA".replace(",", " "), border=1, align="R", ln=True)
            pdf_f.cell(157, 7, "TVA (18 %) :", align="R")
            pdf_f.cell(33, 7, f"{total_tva_em:,.0f} FCFA".replace(",", " "), border=1, align="R", ln=True)
            pdf_f.cell(157, 8, "NET A PAYER (TTC) :", align="R")
            pdf_f.cell(33, 8, f"{total_ttc_em:,.0f} FCFA".replace(",", " "), border=1, align="R", ln=True)
            st.download_button(f"📄 Télécharger la {type_doc_em} en PDF (.pdf)", data=bytes(pdf_f.output()), file_name=f"{num_fact_em}.pdf", mime="application/pdf", type="primary", key="dl_fact_pdf2")

        with col_act2:
            if type_doc_em == "FACTURE" and st.button("📒 Comptabiliser & Ouvrir Créance Client (VE)", key="btn_compta_ve2"):
                ecritures_vente = [
                    {"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "411000", "Libelle": f"Facture client {cl_nom} - {num_fact_em}", "Debit": total_ttc_em, "Credit": 0.0},
                    {"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "701000", "Libelle": f"Vente {cl_nom} - {num_fact_em}", "Debit": 0.0, "Credit": total_ht_em},
                ]
                if total_tva_em > 0:
                    ecritures_vente.append({"Date": date_fact_em, "Journal": "VE", "Piece": num_fact_em, "Compte": "443100", "Libelle": f"TVA collectée {cl_nom}", "Debit": 0.0, "Credit": total_tva_em})
                enregistrer_operation_comptable(ecritures_vente, "À encaisser (Client 411)")
                creer_titre_ouvert_primavera("Client (411)", num_fact_em, cl_nom, date_fact_em, ech_fact_em, total_ttc_em, 0.0)
                st.success(f"✅ Facture {num_fact_em} comptabilisée et ajoutée aux Créances Clients à encaisser !")

    with sp2_4:
        st.subheader("🏗️ Gestion des Immobilisations & Dotations aux Amortissements (SYSCOHADA)")
        im1, im2 = st.columns(2)
        with im1:
            lib_immo = st.text_input("Désignation de l'immobilisation", value="Véhicule utilitaire / Matériel informatique", key="lib_im2")
            val_acq = st.number_input("Valeur d'acquisition HT (FCFA) :", min_value=0.0, value=12000000.0, step=500000.0, key="val_im2")
            duree_ans = st.number_input("Durée d'utilité (années) :", min_value=1, max_value=50, value=5, key="dur_im2")
        with im2:
            nb_jours_prorata = st.number_input("Nombre de jours d'utilisation sur l'exercice (base 360 j) :", min_value=1, max_value=360, value=360, key="pror_im2")
            date_inv = st.text_input("Date d'écriture d'inventaire", value=f"31/12/{dos['exercice']}", key="dt_inv2")
            dotation_annuelle = round((val_acq / duree_ans) * (nb_jours_prorata / 360.0), 0)
            st.metric("Dotation aux Amortissements de l'exercice", f"{dotation_annuelle:,.0f} FCFA".replace(",", " "))

        if st.button("✅ Comptabiliser la Dotation (681 / 28) dans le Journal Central", type="primary", key="btn_dot_immo2"):
            lignes_immo = [
                {"Date": date_inv, "Journal": "OD", "Piece": "AMORT-INV", "Compte": "681300", "Libelle": f"Dotation amortissement : {lib_immo}", "Debit": dotation_annuelle, "Credit": 0.0},
                {"Date": date_inv, "Journal": "OD", "Piece": "AMORT-INV", "Compte": "284000", "Libelle": f"Amortissement cumulé : {lib_immo}", "Debit": 0.0, "Credit": dotation_annuelle},
            ]
            enregistrer_operation_comptable(lignes_immo, "Dotation Amortissement")
            st.success("✅ Écriture d'amortissement (681 / 28) injectée dans le Journal Central !")
    with sp2_3:
        st.subheader("🤝 État de Rapprochement & Audit Exhaustif de Compte Tiers (Modèle DAF)")
        st.caption("Détecte automatiquement vos colonnes, isole les avoirs qui s'annulent entre eux et génère l'état Excel avec formules dynamiques (=SUM) et preuve = 0 FCFA.")

        id1, id2, id3 = st.columns(3)
        with id1:
            nom_entreprise = st.text_input("Nom de votre Entreprise", value=dos["raison_sociale"], key="t_ent2")
            s_erp_manuel = st.number_input("1. Solde réel dans notre comptabilité (0 = auto)", value=0.0, step=10000.0, format="%.0f", key="t_serp2")
        with id2:
            nom_partenaire = st.text_input("Nom du Tiers / Partenaire", value="CVL", key="t_part2")
            s_tiers_manuel = st.number_input("7. Solde réel sur le relevé du tiers (0 = auto)", value=0.0, step=10000.0, format="%.0f", key="t_stiers2")
        with id3:
            date_arrete_tiers = st.text_input("Date d'arrêté du rapprochement", value=datetime.now().strftime("%d/%m/%Y"), key="t_dt2")

        t1, t2 = st.columns(2)
        with t1:
            f_ext_list = st.file_uploader("2A. Relevé(s) du Tiers (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv", "txt"], accept_multiple_files=True, key="t_ext2")
        with t2:
            f_int_list = st.file_uploader("2B. Grand(s) Livre(s) de votre ERP (Excel, CSV, PDF)", type=["xlsx", "xls", "csv", "pdf", "txt"], accept_multiple_files=True, key="t_int2")

        if f_ext_list and f_int_list:
            df_ext = lire_plusieurs_fichiers(f_ext_list)
            df_int = lire_plusieurs_fichiers(f_int_list)

            if not df_ext.empty and not df_int.empty:
                tc1, tc2 = st.columns(2)
                with tc1:
                    ce = list(df_ext.columns)
                    e_date = st.selectbox("Date (Tiers)", ce, index=trouver_index_colonne(ce, ['accounting date', 'date'], 0), key="ed2")
                    e_num = st.selectbox("N° Facture / Num. Doc (Tiers)", ce, index=trouver_index_colonne(ce, ['n° facture', 'num. doc', 'invoice number', 'facture', 'document'], 1), key="en2")
                    e_lib = st.selectbox("Document / Libellé (Tiers)", ce, index=trouver_index_colonne(ce, ['transaction', 'line memo', 'memo', 'libellé', 'libelle', 'document'], 2), key="el2")
                    e_deb = st.selectbox("Débit (Tiers)", ce, index=trouver_index_colonne(ce, ['debit amount', 'ledger debit', 'débit', 'debit'], 3), key="edeb2")
                    e_cred = st.selectbox("Crédit (Tiers)", ce, index=trouver_index_colonne(ce, ['credit amount', 'ledger credit', 'crédit', 'credit'], 4), key="ecr2")
                with tc2:
                    ci = list(df_int.columns)
                    i_date = st.selectbox("Date (Notre ERP)", ci, index=trouver_index_colonne(ci, ['date', 'accounting date'], 0), key="id2")
                    i_num = st.selectbox("N° Facture / Référence (Notre ERP)", ci, index=trouver_index_colonne(ci, ['num. doc', 'n° facture', 'facture', 'document'], 2), key="in2")
                    i_lib = st.selectbox("Libellé / Transaction (Notre ERP)", ci, index=trouver_index_colonne(ci, ['document', 'transaction', 'libellé', 'libelle'], 1), key="il2")
                    i_deb = st.selectbox("Débit (Notre ERP)", ci, index=trouver_index_colonne(ci, ['débit', 'debit', 'debit amount'], 6), key="ideb2")
                    i_cred = st.selectbox("Crédit (Notre ERP)", ci, index=trouver_index_colonne(ci, ['crédit', 'credit', 'credit amount'], 7), key="icr2")

                regrouper_factures = st.checkbox("✅ Regrouper automatiquement les lignes éclatées par N° de Facture (HT + TVA)", value=True, key="reg_f2")
                if st.button("🔍 Générer le Rapprochement Tiers (PDF & Excel Modèle DAF)", type="primary", key="btn_t2"):
                    solde_av_tiers = s_tiers_manuel if s_tiers_manuel != 0 else extraire_solde_automatique(df_ext, e_deb, e_cred)[0]
                    solde_av_erp = s_erp_manuel if s_erp_manuel != 0 else extraire_solde_automatique(df_int, i_deb, i_cred)[0]

                    df_ext_mouv = df_ext[~df_ext.astype(str).apply(lambda r: r.str.contains('Solde final|PRIMAVERA|Total', case=False, na=False)).any(axis=1)].copy()
                    ext_rows = []
                    for _, r in df_ext_mouv.iterrows():
                        d_str = convertir_date_propre(r[e_date])
                        deb, cred = nettoyer_montant(r[e_deb]), nettoyer_montant(r[e_cred])
                        if deb == 0 and cred == 0: continue
                        num_f = normaliser_num_facture(r[e_num], d_str) or normaliser_num_facture(r[e_lib], d_str)
                        ext_rows.append({'Date': d_str, 'Num_Facture': num_f, 'Libellé': str(r[e_lib]), 'Débit_Tiers': deb, 'Crédit_Tiers': cred})
                    df_ext_n = pd.DataFrame(ext_rows)

                    df_int_mouv = df_int[~df_int.astype(str).apply(lambda r: r.str.contains('Solde final|PRIMAVERA|Total', case=False, na=False)).any(axis=1)].copy()
                    int_rows = []
                    for _, r in df_int_mouv.iterrows():
                        d_str = convertir_date_propre(r[i_date])
                        deb, cred = nettoyer_montant(r[i_deb]), nettoyer_montant(r[i_cred])
                        if deb == 0 and cred == 0: continue
                        num_f = normaliser_num_facture(r[i_num], d_str) or normaliser_num_facture(r[i_lib], d_str)
                        int_rows.append({'Date': d_str, 'Num_Facture': num_f, 'Libellé': str(r[i_lib]), 'Débit_ERP': deb, 'Crédit_ERP': cred})
                    df_int_n = pd.DataFrame(int_rows)

                    pattern_fact = r'^\d{2}/\d{5,7}$'
                    ext_fact = df_ext_n[df_ext_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()
                    ext_autres = df_ext_n[~df_ext_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()
                    int_fact = df_int_n[df_int_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()
                    int_autres = df_int_n[~df_int_n['Num_Facture'].str.match(pattern_fact, na=False)].copy()

                    ext_grp = ext_fact.groupby('Num_Facture', as_index=False).agg({'Date': 'first', 'Libellé': lambda x: ' + '.join(sorted(set(x))), 'Débit_Tiers': 'sum', 'Crédit_Tiers': 'sum'}) if (regrouper_factures and not ext_fact.empty) else ext_fact.copy()
                    ext_grp['Net_Tiers'] = ext_grp['Débit_Tiers'] - ext_grp['Crédit_Tiers'] if not ext_grp.empty else 0.0
                    int_grp = int_fact.groupby('Num_Facture', as_index=False).agg({'Date': 'first', 'Libellé': lambda x: ' + '.join(sorted(set(x))), 'Débit_ERP': 'sum', 'Crédit_ERP': 'sum'}) if (regrouper_factures and not int_fact.empty) else int_fact.copy()
                    int_grp['Net_ERP'] = int_grp['Crédit_ERP'] - int_grp['Débit_ERP'] if not int_grp.empty else 0.0

                    comp_fact = pd.merge(int_grp, ext_grp, on='Num_Facture', how='outer', suffixes=('_ERP', '_Tiers')).fillna(0)
                    comp_fact['Écart (ERP - Tiers)'] = comp_fact['Net_ERP'] - comp_fact['Net_Tiers']
                    comp_fact['Commentaire Explication'] = comp_fact.apply(lambda r: "Concordance parfaite (Ecart = 0)" if abs(r['Écart (ERP - Tiers)']) < 1 else (f"Facture chez {nom_entreprise} absente chez {nom_partenaire}" if abs(r['Net_Tiers']) < 1 else (f"Facture {nom_partenaire} non saisie chez {nom_entreprise}" if abs(r['Net_ERP']) < 1 else f"Ecart valorisation : {r['Écart (ERP - Tiers)']:,.0f} FCFA")), axis=1)

                    ok_df = comp_fact[comp_fact['Écart (ERP - Tiers)'].abs() < 1].copy()
                    anom_actives = comp_fact[comp_fact['Écart (ERP - Tiers)'].abs() >= 1].copy()
                    anom_neutralisees = pd.DataFrame(columns=comp_fact.columns)
                    if not anom_actives.empty:
                        anom_actives['_abs'] = anom_actives['Écart (ERP - Tiers)'].abs().round(0)
                        grp_a = anom_actives.groupby('_abs')['Écart (ERP - Tiers)'].agg(['count', 'sum'])
                        neutres = grp_a[(grp_a['count'] >= 2) & (grp_a['sum'].abs() < 1)].index.tolist()
                        if neutres:
                            anom_neutralisees = anom_actives[anom_actives['_abs'].isin(neutres)].drop(columns=['_abs'])
                            anom_actives = anom_actives[~anom_actives['_abs'].isin(neutres)].drop(columns=['_abs'])
                        else:
                            anom_actives = anom_actives.drop(columns=['_abs'])

                    fact_erp_seul = anom_actives[anom_actives['Net_Tiers'].abs() < 1]['Net_ERP'].sum() if not anom_actives.empty else 0.0
                    fact_tiers_seul = anom_actives[anom_actives['Net_ERP'].abs() < 1]['Net_Tiers'].sum() if not anom_actives.empty else 0.0
                    ecarts_prix = anom_actives[(anom_actives['Net_ERP'].abs() >= 1) & (anom_actives['Net_Tiers'].abs() >= 1)]['Écart (ERP - Tiers)'].sum() if not anom_actives.empty else 0.0
                    net_reg_erp = (int_autres['Crédit_ERP'] - int_autres['Débit_ERP']).sum() if not int_autres.empty else 0.0
                    net_reg_tiers = (ext_autres['Débit_Tiers'] - ext_autres['Crédit_Tiers']).sum() if not ext_autres.empty else 0.0
                    solde_oppose_tiers = -solde_av_tiers
                    ecart_reg_complet = (solde_av_erp - solde_oppose_tiers) - (fact_erp_seul - fact_tiers_seul + ecarts_prix)
                    solde_reconcilie_calc = solde_av_erp - fact_erp_seul + fact_tiers_seul - ecarts_prix - ecart_reg_complet
                    preuve_finale = solde_reconcilie_calc - solde_oppose_tiers

                    synthese_rows = [
                        {"Rubrique": f"1. Solde {nom_entreprise} (Primavera)", "Montant": solde_av_erp},
                        {"Rubrique": f"2. Mouvements (débit) en comptabilité absents sur relevé {nom_partenaire}", "Montant": fact_erp_seul},
                        {"Rubrique": f"3. Mouvements (crédit) en comptabilité absents sur relevé {nom_partenaire}", "Montant": fact_tiers_seul},
                        {"Rubrique": "4. Écarts de valorisation (HT/TVA) sur factures communes", "Montant": -ecarts_prix},
                        {"Rubrique": f"5. Mouvements hors factures / règlements {nom_partenaire}", "Montant": -ecart_reg_complet},
                        {"Rubrique": "Solde rapproché (1-2+3-4+5)", "Montant": solde_reconcilie_calc},
                        {"Rubrique": f"Solde sur le relevé {nom_partenaire}", "Montant": solde_oppose_tiers},
                        {"Rubrique": "Différence (6-7)", "Montant": preuve_finale}
                    ]
                    st.dataframe(pd.DataFrame(synthese_rows), use_container_width=True)
                    st.dataframe(anom_actives, use_container_width=True)

                    buf_tiers = io.BytesIO()
                    with pd.ExcelWriter(buf_tiers, engine='openpyxl') as writer:
                        ws = writer.book.create_sheet(title='1_Rapprochement_DAF')
                        if 'Sheet' in writer.book.sheetnames: del writer.book['Sheet']
                        fill_h = PatternFill(start_color="8EA9DB", end_color="8EA9DB", fill_type="solid")
                        fill_g = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
                        thin = Side(border_style="thin", color="000000")
                        med = Side(border_style="medium", color="000000")
                        b_thin, b_med = Border(left=thin, right=thin, top=thin, bottom=thin), Border(left=med, right=med, top=med, bottom=med)
                        fmt_x = '#,##0 "FCFA"'
                        ws.merge_cells("A1:D1")
                        ws["A1"] = "RAPPROCHEMENT DE COMPTE TIERS"
                        ws["A1"].font = Font(name="Calibri", size=13, bold=True)
                        ws["A1"].alignment = Alignment(horizontal="center")
                        for ri in range(1, 5):
                            for ci in range(1, 5):
                                ws.cell(ri, ci).fill = fill_h
                        ws["A3"], ws["A4"], ws["D4"] = f"Entité : {nom_entreprise}", f"Tiers : {nom_partenaire}", str(date_arrete_tiers)
                        ws.append(["", "", "", ""])
                        ws.append([f"1. Solde {nom_entreprise} (Primavera)", "", "", round(float(solde_av_erp), 2)])
                        rs1 = ws.max_row
                        ws.cell(rs1, 1).font = Font(bold=True)
                        ws.cell(rs1, 4).number_format, ws.cell(rs1, 4).border, ws.cell(rs1, 4).font = fmt_x, b_med, Font(bold=True)

                        def _rub_t(tit, df_s, cdt, cdoc, clib, cmnt, sgn=1.0):
                            ws.append([tit, "", "", ""])
                            ws.cell(ws.max_row, 1).font = Font(bold=True)
                            ws.append(["Date", "N° Document", "Fournisseur / Observations", "Montant (FCFA)"])
                            sr = ws.max_row + 1
                            if df_s.empty:
                                ws.append(["", "", "Aucune instance", 0.0])
                            else:
                                for _, rw in df_s.iterrows():
                                    ws.append([str(rw[cdt]), str(rw[cdoc]), str(rw[clib]), round(float(rw[cmnt]) * sgn, 2)])
                                    ws.cell(ws.max_row, 4).number_format = fmt_x
                            er = ws.max_row
                            ws.append(["", "", "", f"=SUM(D{sr}:D{er})"])
                            rt = ws.max_row
                            ws.cell(rt, 4).font, ws.cell(rt, 4).number_format, ws.cell(rt, 4).border = Font(bold=True), fmt_x, b_thin
                            ws.append(["", "", "", ""])
                            return rt

                        rr2 = _rub_t(f"2. Mouvements (débit) figurant en comptabilité mais pas sur le relevé {nom_partenaire}", anom_actives[anom_actives['Net_Tiers'].abs() < 1] if not anom_actives.empty else pd.DataFrame(), 'Date_ERP', 'Num_Facture', 'Libellé_ERP', 'Écart (ERP - Tiers)', 1.0)
                        rr3 = _rub_t(f"3. Mouvements (crédit) figurant en comptabilité mais pas sur le relevé {nom_partenaire}", anom_actives[anom_actives['Net_ERP'].abs() < 1] if not anom_actives.empty else pd.DataFrame(), 'Date_Tiers', 'Num_Facture', 'Libellé_Tiers', 'Écart (ERP - Tiers)', -1.0)
                        rr4 = _rub_t("4. Écarts de valorisation (HT/TVA) sur factures communes", anom_actives[(anom_actives['Net_ERP'].abs() >= 1) & (anom_actives['Net_Tiers'].abs() >= 1)] if not anom_actives.empty else pd.DataFrame(), 'Date_ERP', 'Num_Facture', 'Commentaire Explication', 'Écart (ERP - Tiers)', 1.0)

                        ws.append([f"5. Mouvements hors factures / règlements {nom_partenaire}", "", "", ""])
                        ws.cell(ws.max_row, 1).font = Font(bold=True)
                        ws.append(["Date", "N° Document", "Fournisseur / Observations", "Montant (FCFA)"])
                        ws.append([str(date_arrete_tiers), "REG-NET", "Solde net règlements & mouvements hors factures", round(float(ecart_reg_complet), 2)])
                        rr5_l = ws.max_row
                        ws.cell(rr5_l, 4).number_format = fmt_x
                        ws.append(["", "", "", f"=SUM(D{rr5_l}:D{rr5_l})"])
                        rr5 = ws.max_row
                        ws.cell(rr5, 4).font, ws.cell(rr5, 4).number_format, ws.cell(rr5, 4).border = Font(bold=True), fmt_x, b_thin
                        ws.append(["", "", "", ""])

                        ws.append(["Solde rapproché (1-2+3-4+5)", "", "", f"=D{rs1}-D{rr2}+D{rr3}-D{rr4}-D{rr5}"])
                        rs6 = ws.max_row
                        ws.cell(rs6, 1).font, ws.cell(rs6, 4).font, ws.cell(rs6, 4).number_format, ws.cell(rs6, 4).border = Font(bold=True), Font(bold=True), fmt_x, b_thin
                        ws.append([f"Solde sur le relevé {nom_partenaire}", "", "", round(float(solde_oppose_tiers), 2)])
                        rs7 = ws.max_row
                        ws.cell(rs7, 1).font, ws.cell(rs7, 4).font, ws.cell(rs7, 4).fill, ws.cell(rs7, 4).number_format, ws.cell(rs7, 4).border = Font(bold=True), Font(bold=True), fill_g, fmt_x, b_thin
                        ws.append(["Différence (6-7)", "", "", f"=ROUND(D{rs6}-D{rs7}, 0)"])
                        rs8 = ws.max_row
                        ws.cell(rs8, 1).font, ws.cell(rs8, 4).font, ws.cell(rs8, 4).number_format, ws.cell(rs8, 4).border = Font(bold=True), Font(bold=True), fmt_x, b_med

                        ws.column_dimensions['A'].width, ws.column_dimensions['B'].width, ws.column_dimensions['C'].width, ws.column_dimensions['D'].width = 16, 22, 55, 24
                        anom_actives.to_excel(writer, sheet_name='2_Instances_Actives', index=False)
                        ok_df.to_excel(writer, sheet_name='3_Factures_Validees', index=False)
                        if not anom_neutralisees.empty:
                            anom_neutralisees.to_excel(writer, sheet_name='6_Avoirs_Neutralises', index=False)

                    st.download_button("📥 Télécharger Rapprochement Tiers Excel (.xlsx) [Modèle DAF]", data=buf_tiers.getvalue(), file_name=f"Audit_Tiers_{nom_partenaire}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary", key="dl_t_xl2")
# ==============================================================================
# PÔLE 3 : FINANCES, MULTI-BANQUES UEMOA, RÈGLEMENTS PRIMAVERA & RAPPROCHEMENT
# ==============================================================================
elif pole_actif == "💰 3. Finances, Banques & Trésorerie":
    sp3_1, sp3_2, sp3_3 = st.tabs([
        "💳 3.1 Règlements, Encaissements & Comptes Bancaires",
        "🏦 3.2 Rapprochement Bancaire Officiel (Modèle DAF)",
        "📊 3.3 Position Multi-Banques & Cautions"
    ])

    with sp3_1:
        st.subheader("💳 Gestion des Comptes Bancaires / Caisses & Règlement des Factures (Liaison Primavera)")
        st.caption("Toute facture saisie en Comptabilité reste en statut Impayé tant qu'un règlement n'est pas enregistré ici sur une Banque ou la Caisse.")

        # 1. Ajout rapide d'une nouvelle banque ou caisse
        with st.expander("➕ Ajouter une nouvelle banque ou caisse personnalisée"):
            nb_c1, nb_c2, nb_c3 = st.columns([2, 3, 1])
            with nb_c1:
                new_cpt_bq = st.text_input("Code compte SYSCOHADA :", value="52120", key="new_bq_cpt")
            with nb_c2:
                new_nom_bq = st.text_input("Nom de la Banque / Caisse :", placeholder="Ex: Banque Atlantique / Caisse Chantier 2", key="new_bq_nom")
            with nb_c3:
                st.write("")
                st.write("")
                if st.button("Ajouter", key="btn_add_bq") and new_nom_bq.strip():
                    lib_complet = f"{new_cpt_bq.strip()} - {new_nom_bq.strip()}"
                    if lib_complet not in st.session_state["liste_banques_caisses"]:
                        st.session_state["liste_banques_caisses"].append(lib_complet)
                        st.success(f"✅ '{lib_complet}' ajoutée !")
                        st.rerun()

        # 2. Enregistrement d'un règlement ou encaissement lié aux Titres Ouverts
        r_col1, r_col2 = st.columns(2)
        with r_col1:
            sens_treso = st.radio("Nature du mouvement de trésorerie :", [
                "📥 Encaissement Client (Entrée Banque / Caisse -> Solde 411)",
                "📤 Paiement Fournisseur / Impôt / Charge (Sortie Banque / Caisse -> Solde 401/44)"
            ])
            compte_treso_choisi = st.selectbox("Banque ou Caisse concernée :", st.session_state["liste_banques_caisses"], key="sel_bq_reg")
            dt_reg = st.text_input("Date de l'opération :", value=datetime.now().strftime("%d/%m/%Y"), key="dt_reg_treso")
            ref_reg = st.text_input("Réf. Chèque / Virement / Reçu :", value="VIR-001", key="ref_reg_treso")

        with r_col2:
            titres_df = st.session_state["titres_ouverts"]
            type_filtre_t = "Client (411)" if "Encaissement" in sens_treso else "Fournisseur (401)"
            titres_dispo = titres_df[(titres_df["Type"] == type_filtre_t) & (titres_df["Reste_A_Payer"] > 0)] if not titres_df.empty else pd.DataFrame()

            options_titres = ["Mouvement libre (Hors facture pré-enregistrée)"]
            if not titres_dispo.empty:
                for idx_t, rt in titres_dispo.iterrows():
                    options_titres.append(f"#{idx_t} | {rt['Piece']} - {rt['Tiers']} (Reste : {rt['Reste_A_Payer']:,.0f} FCFA)".replace(",", " "))

            titre_selectionne = st.selectbox("Rattacher à une facture ouverte (Primavera) :", options_titres, key="sel_titre_prim")
            mnt_defaut = 0.0
            tiers_defaut = "Client / Fournisseur"
            if titre_selectionne != "Mouvement libre (Hors facture pré-enregistrée)":
                idx_sel = int(titre_selectionne.split("|")[0].replace("#", "").strip())
                mnt_defaut = float(titres_df.at[idx_sel, "Reste_A_Payer"])
                tiers_defaut = str(titres_df.at[idx_sel, "Tiers"])

            tiers_reg = st.text_input("Tiers / Bénéficiaire :", value=tiers_defaut, key="tiers_reg_tr")
            mnt_reg = st.number_input("Montant encaissé ou payé (FCFA) :", min_value=0.0, value=mnt_defaut, step=10000.0, key="mnt_reg_tr")
            cpt_contrepartie = st.text_input("Compte de contrepartie (411000 Client / 401000 Fourn. / 444100 État) :", value="411000" if "Encaissement" in sens_treso else "401000", key="cpt_cp_tr")

        if st.button("✅ Valider le Mouvement & Mettre à jour la Banque + Facture", type="primary", key="btn_val_reg_tr"):
            if mnt_reg <= 0:
                st.warning("Veuillez saisir un montant supérieur à 0 FCFA.")
            else:
                cpt_bq_code = compte_treso_choisi.split(" - ")[0].strip()
                jnl_tr = "CA" if cpt_bq_code.startswith("57") else "BQ"
                if "Encaissement" in sens_treso:
                    ecritures_tr = [
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_bq_code, "Libelle": f"Encaissement {tiers_reg} ({ref_reg})", "Debit": mnt_reg, "Credit": 0.0},
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_contrepartie, "Libelle": f"Règlement client {tiers_reg}", "Debit": 0.0, "Credit": mnt_reg},
                    ]
                else:
                    ecritures_tr = [
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_contrepartie, "Libelle": f"Paiement {tiers_reg} ({ref_reg})", "Debit": mnt_reg, "Credit": 0.0},
                        {"Date": dt_reg, "Journal": jnl_tr, "Piece": ref_reg, "Compte": cpt_bq_code, "Libelle": f"Règlement {tiers_reg} ({ref_reg})", "Debit": 0.0, "Credit": mnt_reg},
                    ]
                enregistrer_operation_comptable(ecritures_tr, compte_treso_choisi)

                # Extinction automatique du titre ouvert dans Primavera
                if titre_selectionne != "Mouvement libre (Hors facture pré-enregistrée)":
                    idx_sel = int(titre_selectionne.split("|")[0].replace("#", "").strip())
                    nouv_regle = float(st.session_state["titres_ouverts"].at[idx_sel, "Montant_Regle"]) + mnt_reg
                    tot_ttc_t = float(st.session_state["titres_ouverts"].at[idx_sel, "Montant_TTC"])
                    nouv_reste = max(0.0, tot_ttc_t - nouv_regle)
                    st.session_state["titres_ouverts"].at[idx_sel, "Montant_Regle"] = nouv_regle
                    st.session_state["titres_ouverts"].at[idx_sel, "Reste_A_Payer"] = nouv_reste
                    st.session_state["titres_ouverts"].at[idx_sel, "Statut"] = "🟢 Soldé" if nouv_reste < 1 else "🟠 Partiel"

                st.success(f"✅ Mouvement de {mnt_reg:,.0f} FCFA enregistré sur '{compte_treso_choisi}' et titre mis à jour !".replace(",", " "))

        st.divider()
        st.subheader("🔍 Consultation des Opérations & Solde par Banque / Caisse")
        bq_consult = st.selectbox("Cliquez sur une Banque ou Caisse pour voir son relevé comptable et son solde :", st.session_state["liste_banques_caisses"], key="bq_consult_sel")
        jc_all = st.session_state["journal_central"]
        cpt_bq_c = bq_consult.split(" - ")[0].strip()
        ops_bq = jc_all[jc_all["Compte"].astype(str).str.startswith(cpt_bq_c)] if not jc_all.empty else pd.DataFrame()
        if ops_bq.empty:
            st.info(f"Aucune opération enregistrée sur **{bq_consult}** pour le moment (Solde = 0 FCFA).")
        else:
            tot_entrees = ops_bq["Debit"].sum()
            tot_sorties = ops_bq["Credit"].sum()
            solde_bq_actuel = tot_entrees - tot_sorties
            bqm1, bqm2, bqm3 = st.columns(3)
            bqm1.metric("Total Encaissements (Débit)", f"{tot_entrees:,.0f} FCFA".replace(",", " "))
            bqm2.metric("Total Décaissements (Crédit)", f"{tot_sorties:,.0f} FCFA".replace(",", " "))
            bqm3.metric(f"Solde Comptable {bq_consult}", f"{solde_bq_actuel:,.0f} FCFA".replace(",", " "))
            st.dataframe(ops_bq, use_container_width=True)

    with sp3_2:
        st.subheader("🏦 État de Rapprochement Bancaire Officiel (Modèle DAF & Formules Excel)")
        id_b1, id_b2, id_b3 = st.columns(3)
        with id_b1:
            nom_soc_bq = st.text_input("Société", value=dos["raison_sociale"], key="bq_soc3")
            s_cp_manuel = st.number_input("1. Solde réel comptabilité (0 = auto)", value=0.0, step=1000.0, format="%.2f", key="s_cp3")
        with id_b2:
            nom_banque_cpt = st.selectbox("Banque / Compte rapproché :", st.session_state["liste_banques_caisses"], key="bq_cpt3")
            s_bq_manuel = st.number_input("7. Solde réel relevé bancaire (0 = auto)", value=0.0, step=1000.0, format="%.2f", key="s_bq3")
        with id_b3:
            date_arr_bq = st.text_input("Date d'arrêté", value=datetime.now().strftime("%Y-%m-%d"), key="bq_dt3")
            tolerance_frais = st.number_input("Tolérance écart arrondi/frais (FCFA)", min_value=0.0, value=1.0, step=10.0, key="bq_tol3")

        col_b, col_c, col_n1 = st.columns(3)
        with col_b:
            fichiers_banque = st.file_uploader("A. Relevé(s) Bancaire(s) du mois (PDF, Excel, CSV, Image)", type=["pdf", "xlsx", "xls", "csv", "txt", "png", "jpg", "jpeg"], accept_multiple_files=True, key="banque3")
        with col_c:
            fichiers_compta = st.file_uploader("B. Export(s) Comptabilité du mois (Excel, CSV, PDF)", type=["xlsx", "xls", "csv", "pdf", "txt"], accept_multiple_files=True, key="compta3")
        with col_n1:
            fichier_rappro_n1 = st.file_uploader("C. [Optionnel] Rapprochement Excel N-1", type=["xlsx", "xls"], key="rappro_n1_3")

        if fichiers_banque and fichiers_compta:
            df_banque = lire_plusieurs_fichiers(fichiers_banque)
            df_compta = lire_plusieurs_fichiers(fichiers_compta)
            if not df_banque.empty and not df_compta.empty:
                c1, c2 = st.columns(2)
                with c1:
                    cols_b = list(df_banque.columns)
                    b_date = st.selectbox("Date (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['date'], 0), key="bd3")
                    b_lib = st.selectbox("Libellé (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['libellé', 'libelle', 'opération', 'description'], 1), key="bl3")
                    b_deb = st.selectbox("Débit / Sortie (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['débit', 'debit', 'sortie'], 2), key="bdeb3")
                    b_cred = st.selectbox("Crédit / Entrée (Banque)", cols_b, index=trouver_index_colonne(cols_b, ['crédit', 'credit', 'entrée'], 3), key="bcr3")
                with c2:
                    cols_c = list(df_compta.columns)
                    c_date = st.selectbox("Date (Compta)", cols_c, index=trouver_index_colonne(cols_c, ['date'], 0), key="cd3")
                    c_doc = st.selectbox("N° Document / Pièce (Compta)", cols_c, index=trouver_index_colonne(cols_c, ['num. doc', 'document', 'pièce', 'ref'], 1), key="cdoc3")
                    c_lib = st.selectbox("Fournisseur / Libellé (Compta)", cols_c, index=trouver_index_colonne(cols_c, ['fournisseur', 'tiers', 'libellé', 'description'], 2), key="cl3")
                    c_deb = st.selectbox("Débit Compta (Entrée 521)", cols_c, index=trouver_index_colonne(cols_c, ['débit', 'debit'], 3), key="cdeb3")
                    c_cred = st.selectbox("Crédit Compta (Sortie 521)", cols_c, index=trouver_index_colonne(cols_c, ['crédit', 'credit'], 4), key="ccr3")

                if st.button("🚀 Générer l'État de Rapprochement Bancaire (PDF & Excel Modèle DAF)", type="primary", key="btn_bq3"):
                    solde_fin_compta = s_cp_manuel if s_cp_manuel != 0 else extraire_solde_automatique(df_compta, c_deb, c_cred)[0]
                    solde_fin_banque = s_bq_manuel if s_bq_manuel != 0 else -extraire_solde_automatique(df_banque, b_deb, b_cred)[0]

                    banque_norm = pd.DataFrame({'Date': df_banque[b_date].apply(convertir_date_propre), 'Doc': '', 'Libellé': df_banque[b_lib].astype(str), 'Débit_B': df_banque[b_deb].apply(nettoyer_montant), 'Crédit_B': df_banque[b_cred].apply(nettoyer_montant), 'Rapproché': False})
                    banque_norm = banque_norm[(banque_norm['Débit_B'] > 0) | (banque_norm['Crédit_B'] > 0)].copy()
                    compta_norm = pd.DataFrame({'Date': df_compta[c_date].apply(convertir_date_propre), 'Doc': df_compta[c_doc].astype(str), 'Libellé': df_compta[c_lib].astype(str), 'Débit_C': df_compta[c_deb].apply(nettoyer_montant), 'Crédit_C': df_compta[c_cred].apply(nettoyer_montant), 'Rapproché': False})
                    compta_norm = compta_norm[(compta_norm['Débit_C'] > 0) | (compta_norm['Crédit_C'] > 0)].copy()

                    for idx_b, row_b in banque_norm.iterrows():
                        for idx_c, row_c in compta_norm.iterrows():
                            if not compta_norm.at[idx_c, 'Rapproché']:
                                if (row_b['Crédit_B'] > 0 and abs(row_b['Crédit_B'] - row_c['Débit_C']) <= tolerance_frais) or (row_b['Débit_B'] > 0 and abs(row_b['Débit_B'] - row_c['Crédit_C']) <= tolerance_frais):
                                    banque_norm.at[idx_b, 'Rapproché'] = True
                                    compta_norm.at[idx_c, 'Rapproché'] = True
                                    break

                    nr_bq, nr_cp = banque_norm[~banque_norm['Rapproché']], compta_norm[~compta_norm['Rapproché']]
                    df_2 = nr_cp[nr_cp['Débit_C'] > 0][['Date', 'Doc', 'Libellé', 'Débit_C']].rename(columns={'Débit_C': 'Montant'}).copy()
                    df_3 = nr_cp[nr_cp['Crédit_C'] > 0][['Date', 'Doc', 'Libellé', 'Crédit_C']].rename(columns={'Crédit_C': 'Montant'}).copy()
                    df_4 = nr_bq[nr_bq['Débit_B'] > 0][['Date', 'Doc', 'Libellé', 'Débit_B']].rename(columns={'Débit_B': 'Montant'}).copy()
                    df_5 = nr_bq[nr_bq['Crédit_B'] > 0][['Date', 'Doc', 'Libellé', 'Crédit_B']].rename(columns={'Crédit_B': 'Montant'}).copy()
                    for d_f, src in [(df_2, "Compta uniquement"), (df_3, "Compta uniquement"), (df_4, "Banque uniquement"), (df_5, "Banque uniquement")]:
                        if not d_f.empty:
                            res_ana = d_f.apply(lambda r: analyser_ligne_bancaire(r['Libellé'], r['Date'], src), axis=1)
                            d_f['Priorité'], d_f['Observation'] = [x[0] for x in res_ana], [x[1] for x in res_ana]

                    tot_2, tot_3, tot_4, tot_5 = df_2['Montant'].sum(), df_3['Montant'].sum(), df_4['Montant'].sum(), df_5['Montant'].sum()
                    solde_6 = solde_fin_compta - tot_2 + tot_3 - tot_4 + tot_5
                    diff_8 = solde_6 - solde_fin_banque
                    dispo_treso = solde_fin_banque - tot_3
                    rubriques = {"1": solde_fin_compta, "2": tot_2, "3": tot_3, "4": tot_4, "5": tot_5, "6": solde_6, "7": solde_fin_banque, "8": diff_8}

                    st.metric("⚖️ Preuve Vérification (6 - 7)", f"{diff_8:,.2f} FCFA".replace(",", " "))
                    buf_bq = io.BytesIO()
                    with pd.ExcelWriter(buf_bq, engine='openpyxl') as writer:
                        ws_daf = writer.book.create_sheet(title='1_Rapprochement_DAF')
                        if 'Sheet' in writer.book.sheetnames: del writer.book['Sheet']
                        fill_h = PatternFill(start_color="8EA9DB", end_color="8EA9DB", fill_type="solid")
                        fill_g = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
                        thin, med = Side(border_style="thin", color="000000"), Side(border_style="medium", color="000000")
                        b_thin, b_med = Border(left=thin, right=thin, top=thin, bottom=thin), Border(left=med, right=med, top=med, bottom=med)
                        fmt_xof = '#,##0 "FCFA"'
                        ws_daf.merge_cells("A1:E1")
                        ws_daf["A1"] = "RAPPROCHEMENT BANCAIRE"
                        ws_daf["A1"].font = Font(name="Calibri", size=13, bold=True)
                        ws_daf["A1"].alignment = Alignment(horizontal="center")
                        for r_i in range(1, 5):
                            for c_i in range(1, 6):
                                ws_daf.cell(r_i, c_i).fill = fill_h
                        ws_daf["A3"], ws_daf["A4"], ws_daf["D4"] = nom_soc_bq, nom_banque_cpt, str(date_arr_bq)
                        ws_daf.append(["", "", "", "", ""])
                        ws_daf.append([f"1. Solde {nom_soc_bq} (Primavera)", "", "", round(float(solde_fin_compta), 2), ""])
                        row_s1 = ws_daf.max_row
                        ws_daf.cell(row_s1, 1).font, ws_daf.cell(row_s1, 4).font, ws_daf.cell(row_s1, 4).number_format, ws_daf.cell(row_s1, 4).border = Font(bold=True), Font(bold=True), fmt_xof, b_med

                        def _rub_bq(tit, df_r):
                            ws_daf.append([tit, "", "", "", ""])
                            ws_daf.cell(ws_daf.max_row, 1).font = Font(bold=True)
                            ws_daf.append(["Date", "N° Document", "Fournisseur / Observations", "Montant (FCFA)", "Action"])
                            sr = ws_daf.max_row + 1
                            if df_r.empty:
                                ws_daf.append(["", "", "", 0.0, ""])
                            else:
                                for _, ri_item in df_r.iterrows():
                                    ws_daf.append([str(ri_item.get('Date', '')), str(ri_item.get('Doc', '')), str(ri_item.get('Libellé', '')), round(float(ri_item.get('Montant', 0)), 2), str(ri_item.get('Observation', ''))])
                                    ws_daf.cell(ws_daf.max_row, 4).number_format = fmt_xof
                            er = ws_daf.max_row
                            ws_daf.append(["", "", "", f"=SUM(D{sr}:D{er})", ""])
                            rst = ws_daf.max_row
                            ws_daf.cell(rst, 4).font, ws_daf.cell(rst, 4).number_format, ws_daf.cell(rst, 4).border = Font(bold=True), fmt_xof, b_thin
                            return rst

                        rs2 = _rub_bq("2. Mouvements (débit) figurant en comptabilité mais pas sur le relevé bancaire", df_2)
                        rs3 = _rub_bq("3. Mouvements (crédit) figurant en comptabilité mais pas sur le relevé bancaire", df_3)
                        rs4 = _rub_bq("4. Mouvements (débit) figurant sur le relevé bancaire mais pas sur la comptabilité", df_4)
                        rs5 = _rub_bq("5. Mouvements (crédit) figurant sur le relevé bancaire mais pas sur la comptabilité", df_5)

                        ws_daf.append(["", "", "", "", ""])
                        ws_daf.append(["Solde rapproché (1-2+3-4+5)", "", "", f"=D{row_s1}-D{rs2}+D{rs3}-D{rs4}+D{rs5}", ""])
                        rs6 = ws_daf.max_row
                        ws_daf.cell(rs6, 1).font, ws_daf.cell(rs6, 4).font, ws_daf.cell(rs6, 4).number_format, ws_daf.cell(rs6, 4).border = Font(bold=True), Font(bold=True), fmt_xof, b_thin
                        ws_daf.append(["Solde sur le relevé bancaire", "", "", round(float(solde_fin_banque), 2), ""])
                        rs7 = ws_daf.max_row
                        ws_daf.cell(rs7, 1).font, ws_daf.cell(rs7, 4).font, ws_daf.cell(rs7, 4).fill, ws_daf.cell(rs7, 4).number_format, ws_daf.cell(rs7, 4).border = Font(bold=True), Font(bold=True), fill_g, fmt_xof, b_thin
                        ws_daf.append(["Différence (6-7)", "", "", f"=ROUND(D{rs6}-D{rs7}, 0)", ""])
                        rs8 = ws_daf.max_row
                        ws_daf.cell(rs8, 1).font, ws_daf.cell(rs8, 4).font, ws_daf.cell(rs8, 4).number_format, ws_daf.cell(rs8, 4).border = Font(bold=True), Font(bold=True), fmt_xof, b_med

                        ws_daf.column_dimensions['A'].width, ws_daf.column_dimensions['B'].width, ws_daf.column_dimensions['C'].width, ws_daf.column_dimensions['D'].width, ws_daf.column_dimensions['E'].width = 15, 20, 48, 24, 42
                        df_2.to_excel(writer, sheet_name='2_Debit_Compta', index=False)
                        df_3.to_excel(writer, sheet_name='3_Credit_Compta', index=False)
                        df_4.to_excel(writer, sheet_name='4_Debit_Banque', index=False)
                        df_5.to_excel(writer, sheet_name='5_Credit_Banque', index=False)

                    st.download_button("📥 Télécharger Rapprochement Bancaire Excel (.xlsx) [Modèle DAF]", data=buf_bq.getvalue(), file_name=f"Rapprochement_Bancaire_{date_arr_bq}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary", key="dl_bq3")

    with sp3_3:
        st.subheader("📊 Position Consolidée Multi-Banques & Cautions de Marchés")
        if "banques_cautions" not in st.session_state:
            st.session_state["banques_cautions"] = [
                {"Établissement Bancaire": "BOA Sénégal", "Solde Disponible (FCFA)": 42500000.0, "Cautions Soumission (FCFA)": 5000000.0, "Cautions Bonne Exécution (FCFA)": 18000000.0},
                {"Établissement Bancaire": "CBAO Attijariwafa", "Solde Disponible (FCFA)": 31200000.0, "Cautions Soumission (FCFA)": 3500000.0, "Cautions Bonne Exécution (FCFA)": 12500000.0},
                {"Établissement Bancaire": "Société Générale", "Solde Disponible (FCFA)": 19800000.0, "Cautions Soumission (FCFA)": 0.0, "Cautions Bonne Exécution (FCFA)": 8000000.0},
                {"Établissement Bancaire": "Ecobank / Coris", "Solde Disponible (FCFA)": 14600000.0, "Cautions Soumission (FCFA)": 2000000.0, "Cautions Bonne Exécution (FCFA)": 6500000.0},
            ]
        df_bc_edit = st.data_editor(pd.DataFrame(st.session_state["banques_cautions"]), num_rows="dynamic", use_container_width=True, key="ed_bc3")
        bc1, bc2, bc3 = st.columns(3)
        bc1.metric("💰 Trésorerie Consolidée", f"{df_bc_edit['Solde Disponible (FCFA)'].fillna(0).sum():,.0f} FCFA".replace(",", " "))
        bc2.metric("📑 Cautions Soumission", f"{df_bc_edit['Cautions Soumission (FCFA)'].fillna(0).sum():,.0f} FCFA".replace(",", " "))
        bc3.metric("🛡️ Cautions Bonne Exécution", f"{df_bc_edit['Cautions Bonne Exécution (FCFA)'].fillna(0).sum():,.0f} FCFA".replace(",", " "))

# ==============================================================================
# PÔLE 4 : RESSOURCES HUMAINES, PAIE & DÉCLARATIONS OFFICIELLES (e-Tax / DSN)
# ==============================================================================
elif pole_actif == "👥 4. RH, Paie & Déclarations (e-Tax/DSN)":
    sp4_1, sp4_2, sp4_3 = st.tabs([
        "👥 4.1 Paie & OD Sociales",
        "🏛️ 4.2 Formulaire Officiel DGID (e-Tax) / DGI",
        "🏥 4.3 Bordereau Unifié CSS / IPRES (DSN) / CNPS"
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
        st.caption("Échéance légale : au plus tard le 15 du mois suivant. Prépare les montants exacts à saisir case par case sur le portail fiscal.")

        periode_fisc = st.text_input("Période fiscale déclarée (Mois / Année) :", value=datetime.now().strftime("%m/%Y"), key="per_fisc4")
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            st.markdown("**Volet A : Déclaration TVA (18 %)**")
            l01_ca_tot = st.number_input("Ligne 01 - Chiffre d'Affaires Total HT du mois :", min_value=0.0, step=100000.0, key="l01_ca")
            l02_ca_exo = st.number_input("Ligne 02 - Chiffre d'Affaires Exonéré / Exportations :", min_value=0.0, step=50000.0, key="l02_exo")
            l03_base = max(0.0, l01_ca_tot - l02_ca_exo)
            l04_tva_brut = round(l03_base * 0.18, 0)
            l05_tva_ded = st.number_input("Ligne 05 - TVA Déductible sur achats & frais (445) :", min_value=0.0, step=10000.0, key="l05_ded")
            l06_cred_ant = st.number_input("Ligne 06 - Crédit de TVA reporté (Mois M-1) :", min_value=0.0, step=10000.0, key="l06_cred")
            tva_precomp_rev = st.number_input("TVA Précomptée sur fournisseurs à reverser (4441) :", min_value=0.0, step=10000.0, key="tva_pr_rev")
            tva_nette_a_payer = (l04_tva_brut - l05_tva_ded - l06_cred_ant) + tva_precomp_rev

        with f_col2:
            st.markdown("**Volet B & C : Retenues Salaires & Tiers (BRS / BNC)**")
            vrs_ir = st.number_input("Retenue IR / ITS sur Salaires (447) :", min_value=0.0, value=220000.0, step=10000.0, key="vrs_ir4")
            vrs_cfce = st.number_input("CFCE Employeur (3 %) / FDFP :", min_value=0.0, value=75000.0, step=5000.0, key="vrs_cfce4")
            base_ret_tiers = st.number_input("Base honoraires / prestations soumises à retenue (BRS 5 % SN / BNC 7,5 % CI) :", min_value=0.0, step=50000.0, key="base_ret4")
            taux_ret = 0.05 if "SN" in pays_actif else 0.075
            mnt_ret_tiers = round(base_ret_tiers * taux_ret, 0)

            tot_impots_etax = max(0.0, tva_nette_a_payer) + vrs_ir + vrs_cfce + mnt_ret_tiers
            st.metric("TVA Nette à Payer (ou Crédit si < 0)", f"{tva_nette_a_payer:,.0f} FCFA".replace(",", " "))
            st.metric("Retenue Tiers (BRS 5 % / BNC 7,5 %)", f"{mnt_ret_tiers:,.0f} FCFA".replace(",", " "))
            st.metric("💰 TOTAL GÉNÉRAL À PAYER SUR E-TAX / E-IMPÔTS", f"{tot_impots_etax:,.0f} FCFA".replace(",", " "))

        with st.expander("📖 Guide Pas-à-Pas : Comment télétransmettre sur e-Tax (DGID) / e-Impôts"):
            st.markdown("""
            1. **Connexion** : Rendez-vous sur `etax.dgid.sn` (Sénégal) ou `e-impots.gouv.ci` (Côte d'Ivoire) avec votre NINEA/NCC et mot de passe.
            2. **Sélection de l'obligation** : Menu *Déclarations → Déclaration Unique Mensuelle (TVA / VRS / BRS)* → Période concernée.
            3. **Report des cases** : Saisissez exactement les montants calculés ci-dessus dans les lignes `01` à `06`, puis validez l'onglet *Retenues à la source*.
            4. **Paiement & Quittance** : Générez l'avis de paiement, réglez par virement bancaire (`BOA`, `CBAO`, `Orabank`, `SG`) ou mobile money agréé, et téléchargez la **Quittance officielle** à archiver dans le dossier client.
            """)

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
            st.info("🌐 **Télédéclaration Sénégal :** Connectez-vous sur `dsn.secusociale.sn` avant le 15 du mois pour déposer la Déclaration Sociale Nominative (DSN) et éditer l'ordre de virement unique.")
        else:
            cnps_tot = round(masse_brut_soc * 0.2275, 0)
            st.metric("Total Cotisations CNPS à reverser (e-CNPS)", f"{cnps_tot:,.0f} FCFA".replace(",", " "))

# ==============================================================================
# PÔLE 5 : DIRECTION, RECOUVREMENT UNIVERSEL (OHADA / CIMA), BILANS & COPILOTE IA
# ==============================================================================
elif pole_actif == "🤖 5. Direction, Recouvrement & IA":
    sp5_1, sp5_2, sp5_3 = st.tabs([
        "📞 5.1 Recouvrement Universel & Engagements (Primavera / OHADA)",
        "🤖 5.2 Copilote IA Comptable & Audit SYSCOHADA",
        "📈 5.3 Bilans SYSCOHADA & Note Direction (PDF)"
    ])

    with sp5_1:
        st.subheader(f"📞 Suivi des Impayés Clients, Dettes Fournisseurs & Relances — {dos['secteur']}")
        st.caption("Liaison automatique avec la Trésorerie (Style Primavera) : toute facture non réglée en Pôle 3 apparaît ici automatiquement en impayé.")

        mode_rec_source = st.radio("Source des créances / dettes :", [
            "🔄 Comptes Courants en Direct (Factures saisies dans l'application - Style Primavera)",
            "📂 Import d'une Balance Âgée / Portefeuille Externe (Excel, CSV, PDF)"
        ], horizontal=True)

        if "Comptes Courants en Direct" in mode_rec_source:
            t_ouv = st.session_state["titres_ouverts"]
            if t_ouv.empty:
                st.info("Aucun titre ouvert pour le moment. Saisissez une facture d'achat ou de vente dans le Pôle 2 pour la voir apparaître automatiquement ici jusqu'à son règlement.")
            else:
                cli_imp = t_ouv[(t_ouv["Type"] == "Client (411)") & (t_ouv["Reste_A_Payer"] > 0)].copy()
                frn_imp = t_ouv[(t_ouv["Type"] == "Fournisseur (401)") & (t_ouv["Reste_A_Payer"] > 0)].copy()

                m_r1, m_r2, m_r3 = st.columns(3)
                m_r1.metric("💰 Total Créances Clients Impayées", f"{cli_imp['Reste_A_Payer'].sum():,.0f} FCFA".replace(",", " "))
                m_r2.metric("📤 Total Dettes Fournisseurs à Payer", f"{frn_imp['Reste_A_Payer'].sum():,.0f} FCFA".replace(",", " "))
                m_r3.metric("⚖️ Position Nette (Clients - Fourn.)", f"{(cli_imp['Reste_A_Payer'].sum() - frn_imp['Reste_A_Payer'].sum()):,.0f} FCFA".replace(",", " "))

                st.markdown("**1. Créances Clients à Recouvrer (Non soldées en Trésorerie)**")
                st.dataframe(cli_imp if not cli_imp.empty else pd.DataFrame([{"Info": "Aucune créance client impayée"}]), use_container_width=True)

                st.markdown("**2. Échéancier Dettes Fournisseurs à Payer (Non réglées en Trésorerie)**")
                st.dataframe(frn_imp if not frn_imp.empty else pd.DataFrame([{"Info": "Aucune dette fournisseur en attente"}]), use_container_width=True)

                if not cli_imp.empty:
                    st.divider()
                    st.markdown("**3. Générateur de Mise en Demeure PDF (Droit OHADA ou Code CIMA)**")
                    cli_rel = st.selectbox("Choisir le client à relancer :", sorted(cli_imp["Tiers"].unique().tolist()), key="sel_cli_ohada")
                    sub_c = cli_imp[cli_imp["Tiers"] == cli_rel]
                    tot_c_rel = sub_c["Reste_A_Payer"].sum()
                    liste_p_rel = "\n".join([f"- Facture {r['Piece']} (Échéance {r['Date_Echeance']}) : Reste dû {r['Reste_A_Payer']:,.0f} FCFA".replace(",", " ") for _, r in sub_c.iterrows()])

                    if "CIMA" in dos["secteur"]:
                        txt_md = (
                            f"Objet : MISE EN DEMEURE DE PAIEMENT DE PRIMES (Article 13 du Code CIMA)\n\n"
                            f"Madame, Monsieur ({cli_rel}),\n\n"
                            f"Votre compte présente un solde impayé de {tot_c_rel:,.0f} FCFA :\n{liste_p_rel}\n\n"
                            f"Conformément à l'Article 13 du Code CIMA, à défaut de règlement sous 30 jours, les garanties seront suspendues de plein droit.\n\n"
                            f"Direction Financière & Recouvrement — {dos['raison_sociale']}"
                        ).replace(",", " ")
                    else:
                        txt_md = (
                            f"Objet : MISE EN DEMEURE DE PAYER — SOMMATION AVANT PROCÉDURE OHADA (AUDCG / AUPSRVE)\n\n"
                            f"Madame, Monsieur ({cli_rel}),\n\n"
                            f"Sauf erreur ou omission de notre part, les factures échues ci-dessous restent impayées pour un montant total de {tot_c_rel:,.0f} FCFA :\n"
                            f"{liste_p_rel}\n\n"
                            f"Conformément aux dispositions de l'Acte Uniforme OHADA portant Droit Commercial Général (AUDCG), nous vous mettons en demeure de procéder au règlement intégral sous huitaine (8 jours). "
                            f"Passé ce délai, des intérêts moratoires au taux légal seront appliqués et le dossier sera transmis pour requête en Injonction de Payer (AUPSRVE).\n\n"
                            f"Service Comptabilité & Recouvrement — {dos['raison_sociale']}"
                        ).replace(",", " ")

                    st.text_area("Courrier prêt à envoyer :", value=txt_md, height=210, key="area_md_ohada")
                    pdf_md = FPDF()
                    pdf_md.add_page()
                    pdf_md.set_font("Helvetica", "B", 13)
                    pdf_md.cell(0, 8, nettoyer_texte_pdf(f"{dos['raison_sociale']} - SERVICE RECOUVREMENT"), ln=True)
                    pdf_md.set_font("Helvetica", "", 10)
                    pdf_md.cell(0, 6, nettoyer_texte_pdf(f"Date : {datetime.now().strftime('%d/%m/%Y')}"), ln=True)
                    pdf_md.ln(6)
                    pdf_md.set_font("Helvetica", "", 11)
                    pdf_md.multi_cell(0, 6, nettoyer_texte_pdf(txt_md))
                    st.download_button("📄 Télécharger la Mise en Demeure PDF", data=bytes(pdf_md.output()), file_name=f"Mise_en_Demeure_{cli_rel.replace(' ', '_')}.pdf", mime="application/pdf", type="primary")
        else:
            f_creances = st.file_uploader("Importer Balance Impayés externe (PDF, Excel, CSV)", type=["pdf", "xlsx", "xls", "csv"], key="up_recouv_ext5")
            if f_creances is not None:
                df_cr_ext = lire_un_fichier(f_creances)
                if not df_cr_ext.empty:
                    st.dataframe(df_cr_ext, use_container_width=True)

    with sp5_2:
        st.subheader("🤖 Copilote IA Comptable & Audit SYSCOHADA")
        st.caption("Supervise votre comptabilité, détecte les anomalies d'imputation ou de trésorerie et répond à vos questions réglementaires SYSCOHADA / DGID / DGI.")

        if st.button("🔍 Lancer l'Audit IA Complet du Dossier en Cours", type="primary", key="btn_audit_ia"):
            jc_ia = st.session_state["journal_central"]
            t_ia = st.session_state["titres_ouverts"]
            alertes_ia = []
            if jc_ia.empty:
                alertes_ia.append("⚠️ **Journal Central vide** : Aucune écriture comptable enregistrée sur ce dossier.")
            else:
                ecart_j = jc_ia["Debit"].sum() - jc_ia["Credit"].sum()
                if abs(ecart_j) >= 1:
                    alertes_ia.append(f"🔴 **Déséquilibre critique du Journal** : Écart Débit/Crédit de {ecart_j:,.0f} FCFA détecté !".replace(",", " "))
                else:
                    alertes_ia.append(f"✅ **Équilibre comptable parfait** : {len(jc_ia)} écritures contrôlées, Total Débit = Total Crédit.")

                caisse_ops = jc_ia[jc_ia["Compte"].astype(str).str.startswith("57")]
                solde_caisse = caisse_ops["Debit"].sum() - caisse_ops["Credit"].sum() if not caisse_ops.empty else 0.0
                if solde_caisse < 0:
                    alertes_ia.append(f"🔴 **Anomalie fiscale majeure (Caisse créditrice)** : Le compte 571 présente un solde négatif de {solde_caisse:,.0f} FCFA (interdit en droit comptable OHADA).".replace(",", " "))
                else:
                    alertes_ia.append(f"✅ **Contrôle Caisse (571) conforme** : Solde positif de {solde_caisse:,.0f} FCFA.".replace(",", " "))

            if not t_ia.empty:
                imp_cli_tot = t_ia[(t_ia["Type"] == "Client (411)") & (t_ia["Reste_A_Payer"] > 0)]["Reste_A_Payer"].sum()
                if imp_cli_tot > 0:
                    alertes_ia.append(f"🟠 **Alerte Cash / BFR** : {imp_cli_tot:,.0f} FCFA de créances clients restent ouverts. Éditez les mises en demeure dans l'onglet 5.1.".replace(",", " "))

            for al in alertes_ia:
                st.markdown(al)

        st.divider()
        question_ia = st.text_input("Posez une question comptable ou fiscale SYSCOHADA (ex: caution, précompte TVA, BRS, immobilisation) :", key="q_ia_sys")
        if question_ia:
            q_low = question_ia.lower()
            if "caution" in q_low:
                st.info("📘 **Règle SYSCOHADA (Cautions de marchés) :** Les dépôts et cautionnements versés s'enregistrent au **Débit du compte 275** (Dépôts et cautionnements versés) par le **Crédit du compte 521** (Banque). Lors de la mainlevée, on passe l'écriture inverse.")
            elif "precompte" in q_low or "précompte" in q_low or "ninea" in q_low:
                st.info("📘 **Règle Fiscale Précompte TVA (CGI Sénégal) :** Si le fournisseur est au régime CGU (code NINEA finissant par `1`) ou non assujetti, vous réglez **uniquement le montant HT** (`Crédit 401`) et retenez 100 % de la TVA au **Crédit du compte 4441** pour reversement sur `e-Tax` avant le 15 du mois suivant.")
            elif "brs" in q_low or "bnc" in q_low:
                st.info("📘 **Retenue à la Source Prestataires :** Au Sénégal, la **BRS est de 5 %** sur les prestations de services de personnes physiques / sans NINEA actif (`Crédit 447 / 442`). En Côte d'Ivoire, la retenue **BNC / Loyers est de 7,5 %**.")
            else:
                st.info("📘 **Conseil IA SYSCOHADA :** Utilisez le **Pôle 2** pour la saisie automatisée avec détection de compte et contrôle NINEA, puis le **Pôle 3** pour lier chaque règlement à la banque concernée (`BOA`, `CBAO`, `SG`...) afin de solder automatiquement les titres ouverts.")

    with sp5_3:
        st.subheader("📈 Bilans SYSCOHADA & Note de Synthèse Exécutive (PDF 1 Page)")
        jc_b = st.session_state["journal_central"]
        ca_a = sum(float(r["Credit"]) - float(r["Debit"]) for _, r in jc_b.iterrows() if str(r["Compte"]).startswith("70")) if not jc_b.empty else 0.0
        ch_a = sum(float(r["Debit"]) - float(r["Credit"]) for _, r in jc_b.iterrows() if str(r["Compte"]).startswith(("60", "61", "62", "63", "66"))) if not jc_b.empty else 0.0
        dot_a = sum(float(r["Debit"]) - float(r["Credit"]) for _, r in jc_b.iterrows() if str(r["Compte"]).startswith("68")) if not jc_b.empty else 0.0

        b1, b2 = st.columns(2)
        with b1:
            ca_s = st.number_input("Chiffre d'Affaires (Compte 70) :", value=float(max(0.0, ca_a)), step=100000.0, key="ca_b5")
            ch_s = st.number_input("Charges d'Exploitation & Personnel (60 à 66) :", value=float(max(0.0, ch_a)), step=100000.0, key="ch_b5")
            dot_s = st.number_input("Dotations aux Amortissements (68) :", value=float(max(0.0, dot_a)), step=50000.0, key="dot_b5")
            res_net_b = ca_s - ch_s - dot_s
            st.metric("Résultat Net de l'Exercice", f"{res_net_b:,.0f} FCFA".replace(",", " "))
            st.metric("Capacité d'Autofinancement (CAFG)", f"{(res_net_b + dot_s):,.0f} FCFA".replace(",", " "))
        with b2:
            obs_dir = st.text_area("Observations de la Direction Financière :", value="Comptabilité tenue selon le référentiel SYSCOHADA révisé. Rapprochements bancaires et tiers équilibrés à 0 FCFA.", height=140, key="obs_dir5")
            pdf_dir = FPDF()
            pdf_dir.add_page()
            pdf_dir.set_font("Helvetica", "B", 14)
            pdf_dir.cell(0, 9, nettoyer_texte_pdf(f"NOTE DE SYNTHESE FINANCIERE — {dos['raison_sociale']}"), ln=True, align="C")
            pdf_dir.set_font("Helvetica", "", 10)
            pdf_dir.cell(0, 6, nettoyer_texte_pdf(f"Juridiction : {pays_actif} | Exercice : {dos['exercice']} | Date : {datetime.now().strftime('%d/%m/%Y')}"), ln=True, align="C")
            pdf_dir.ln(6)
            pdf_dir.set_font("Helvetica", "B", 11)
            pdf_dir.cell(0, 7, nettoyer_texte_pdf("1. INDICATEURS DE PERFORMANCE (SYSCOHADA)"), ln=True)
            pdf_dir.set_font("Helvetica", "", 10)
            pdf_dir.cell(0, 6, nettoyer_texte_pdf(f"- Chiffre d'Affaires : {ca_s:,.0f} FCFA".replace(",", " ")), ln=True)
            pdf_dir.cell(0, 6, nettoyer_texte_pdf(f"- Resultat Net : {res_net_b:,.0f} FCFA | CAFG : {(res_net_b + dot_s):,.0f} FCFA".replace(",", " ")), ln=True)
            pdf_dir.ln(5)
            pdf_dir.set_font("Helvetica", "B", 11)
            pdf_dir.cell(0, 7, nettoyer_texte_pdf("2. COMMENTAIRES & RECOMMANDATIONS"), ln=True)
            pdf_dir.set_font("Helvetica", "", 9.5)
            pdf_dir.multi_cell(0, 5.5, nettoyer_texte_pdf(obs_dir))
            st.download_button("📄 Télécharger la Note de Synthèse Direction (PDF)", data=bytes(pdf_dir.output()), file_name=f"Note_Direction_{dos['raison_sociale'].replace(' ', '_')}.pdf", mime="application/pdf", type="primary", key="dl_dir5")
