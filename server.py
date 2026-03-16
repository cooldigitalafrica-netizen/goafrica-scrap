"""
GoAfrica Scraper - Serveur local Flask
======================================
Lance ce serveur une fois, puis ouvre goafrica_app.html dans ton navigateur.
Les boutons de l'app feront de vraies extractions GoAfrica.

Installation :
  pip install flask flask-cors requests beautifulsoup4 apscheduler phonenumbers

Lancement :
  python server.py

L'app sera accessible sur : http://localhost:5000
"""

import re
import time
import csv
import json
import random
import threading
import queue
import os
from pathlib import Path
from datetime import datetime
import concurrent.futures
import phonenumbers
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from apscheduler.schedulers.background import BackgroundScheduler
from io import StringIO, BytesIO
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

from flask import Flask, jsonify, request, Response, send_from_directory
from flask_cors import CORS
import requests as req_lib
from bs4 import BeautifulSoup

# ══════════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════════

BASE_URL       = "https://www.goafricaonline.com"
ANNUAIRE       = BASE_URL + "/annuaire"

# Configuration depuis variables d'environnement
OUTPUT_DIR     = Path(os.environ.get("DATA_DIR", "goafrica_data"))
LOG_DIR        = Path(os.environ.get("LOG_DIR", "logs"))
CATALOGUE_FILE = OUTPUT_DIR / "catalogue.json"

PAUSE_FICHE    = float(os.environ.get("PAUSE_FICHE", "1.5"))
PAUSE_LISTE    = float(os.environ.get("PAUSE_LISTE", "1.5"))
PAUSE_RETRY    = float(os.environ.get("PAUSE_RETRY", "10.0"))
PAUSE_BAN      = float(os.environ.get("PAUSE_BAN", "60.0"))
MAX_RETRIES    = int(os.environ.get("MAX_RETRIES", "4"))
MAX_THREADS    = int(os.environ.get("MAX_THREADS", "5"))

# Créer les répertoires nécessaires
OUTPUT_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

# Scheduler pour planification
scheduler = BackgroundScheduler()

# Config email (chargée depuis settings.json)
SETTINGS_FILE = OUTPUT_DIR / "settings.json"

def load_settings():
    """Charge les paramètres depuis le fichier et les variables d'environnement."""
    # Paramètres par défaut
    default_settings = {
        "email": {
            "enabled": os.environ.get("EMAIL_ENABLED", "false").lower() == "true",
            "smtp_host": os.environ.get("SMTP_HOST", "smtp.gmail.com"),
            "smtp_port": int(os.environ.get("SMTP_PORT", "587")),
            "user": os.environ.get("SMTP_USER", ""),
            "password": os.environ.get("SMTP_PASSWORD", ""),
            "to": os.environ.get("EMAIL_TO", ""),
            "attach_csv": os.environ.get("EMAIL_ATTACH_CSV", "true").lower() == "true"
        }
    }
    
    # Charger depuis le fichier si existe
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                file_settings = json.load(f)
                # Fusionner avec les variables d'environnement (env prioritaire)
                for key in default_settings:
                    if key in file_settings:
                        default_settings[key].update(file_settings[key])
        except Exception as e:
            print(f"Erreur lecture settings.json: {e}")
    
    return default_settings

def save_settings(data):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
scheduler.start()
scheduled_jobs = {}   # id -> infos planification

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

PAYS_CODES = {
    "ci": "Cote d'Ivoire",    "sn": "Senegal",           "cm": "Cameroun",
    "tg": "Togo",              "bj": "Benin",             "ml": "Mali",
    "bf": "Burkina Faso",      "gn": "Guinee",            "ma": "Maroc",
    "dz": "Algerie",           "tn": "Tunisie",           "ng": "Nigeria",
    "gh": "Ghana",             "ke": "Kenya",             "za": "Afrique du Sud",
    "cd": "Congo-Kinshasa",    "cg": "Congo-Brazzaville", "ga": "Gabon",
    "mg": "Madagascar",        "eg": "Egypte",            "ug": "Ouganda",
    "ao": "Angola",            "mz": "Mozambique",        "tz": "Tanzanie",
    "ne": "Niger",             "mr": "Mauritanie",        "td": "Tchad",
    "lr": "Liberia",           "sl": "Sierra Leone",      "gm": "Gambie",
    "gw": "Guinee-Bissau",     "km": "Comores",           "cv": "Cap-Vert",
    "bi": "Burundi",           "rw": "Rwanda",            "mw": "Malawi",
    "na": "Namibie",           "dj": "Djibouti",          "so": "Somalie",
    "et": "Ethiopie",          "cf": "Rep. Centrafricaine",
}

FIELDNAMES = [
    "nom", "url_fiche", "categorie", "sous_categorie",
    "pays", "ville", "adresse",
    "telephone1", "telephone2", "telephone3",
    "site_web", "note", "nb_avis", "premium", "description"
]

# ══════════════════════════════════════════════════════════════════
# ETAT GLOBAL DES JOBS
# ══════════════════════════════════════════════════════════════════

jobs = {}          # job_id -> état du job
_req_count = 0

def new_job(job_id, slugs, max_pages, pause, resume, country_code="", threads=1, enrich=False, geocode=False):
    jobs[job_id] = {
        "id": job_id,
        "status": "running",       # running | stopped | done | error
        "slugs": slugs,
        "slug_current": "",
        "max_pages": max_pages,
        "pause": pause,
        "resume": resume,
        "country_code": country_code,
        "threads": threads,
        "enrich": enrich,
        "geocode": geocode,
        "done": 0,
        "errors": 0,
        "pages_done": 0,
        "total_pages": 0,
        "log": [],                 # liste de {type, msg, ts}
        "results": [],             # entreprises extraites
        "started_at": datetime.now().isoformat(),
        "finished_at": None,
        "stop_requested": False,
    }
    return jobs[job_id]


# ══════════════════════════════════════════════════════════════════
# SCRAPING (reprend les fonctions du v6)
# ══════════════════════════════════════════════════════════════════

def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Referer": "https://www.goafricaonline.com/annuaire",
    }


def is_blocked(response, soup):
    if response.status_code in (403, 429, 503):
        return True, f"HTTP {response.status_code}"
    text = soup.get_text().lower()
    for s in ["captcha", "access denied", "too many requests", "blocked", "rate limit"]:
        if s in text:
            return True, s
    if len(response.text) < 2000 and "/annuaire/" in response.url:
        return True, f"page courte ({len(response.text)} chars)"
    return False, ""


def fetch(url, job=None):
    global _req_count
    session = req_lib.Session()
    for attempt in range(MAX_RETRIES):
        try:
            if attempt > 0:
                wait = PAUSE_RETRY + random.uniform(0.5, 2.0)
                if job:
                    log(job, "warn", f"Retry {attempt+1}/{MAX_RETRIES} dans {wait:.1f}s...")
                time.sleep(wait)

            r = session.get(url, headers=get_headers(), timeout=20)
            soup = BeautifulSoup(r.text, "html.parser")

            blocked, reason = is_blocked(r, soup)
            if blocked:
                wait = PAUSE_BAN * (attempt + 1)
                if job:
                    log(job, "error", f"⚠️ BLOCAGE détecté : {reason} — pause {wait:.0f}s")
                    if job["stop_requested"]:
                        raise RuntimeError("Stop demandé")
                time.sleep(wait)
                continue

            r.raise_for_status()
            _req_count += 1
            if _req_count % 50 == 0:
                pause = random.uniform(3.0, 6.0)
                if job:
                    log(job, "info", f"Pause naturelle {pause:.1f}s...")
                time.sleep(pause)
            return soup

        except RuntimeError:
            raise
        except Exception as e:
            if attempt == MAX_RETRIES - 1:
                raise RuntimeError(f"Echec après {MAX_RETRIES} tentatives : {e}")
    raise RuntimeError("Echec fetch inconnu")


def get_total_pages(soup):
    pages = []
    for a in soup.find_all("a", href=re.compile(r'\?p=\d+')):
        m = re.search(r'\?p=(\d+)', a["href"])
        if m:
            pages.append(int(m.group(1)))
    return max(pages) if pages else 1


def get_total_results(soup):
    html = str(soup)
    for pat in [
        r'[\u279e\u2192>]\s*([\d][\d\s\u00a0\u202f]*)\s*r[eé]sultats?',
        r'([\d][\d\s\u00a0\u202f]{1,8})\s*r[eé]sultats?',
    ]:
        m = re.search(pat, html, re.IGNORECASE)
        if m:
            nb = int(re.sub(r'[\s\u00a0\u202f]', '', m.group(1)))
            if nb > 0:
                return nb
    return get_total_pages(soup) * 30


def extract_urls_from_list(soup):
    companies, seen = [], set()
    for h2 in soup.find_all("h2"):
        a = h2.find("a", href=True)
        if not a:
            continue
        href = a["href"]
        if not href.startswith("http"):
            href = BASE_URL + href
        if not re.search(r'/[a-z]{2}/\d+-.+', href):
            continue
        name = a.get_text(strip=True)
        if href not in seen and name:
            seen.add(href)
            companies.append({"nom": name, "url_fiche": href})
    return companies


def extract_fiche(url, categorie, sous_categorie, job=None):
    soup = fetch(url, job)
    text = soup.get_text(separator="\n", strip=True)
    data = {k: "" for k in FIELDNAMES}
    data.update({"url_fiche": url, "categorie": categorie,
                 "sous_categorie": sous_categorie, "premium": "Non"})

    h1 = soup.find("h1")
    if h1:
        data["nom"] = h1.get_text(strip=True)
    if "PREMIUM" in text:
        data["premium"] = "Oui"

    m = re.search(r'goafricaonline\.com/([a-z]{2})/', url)
    if m:
        data["pays"] = PAYS_CODES.get(m.group(1), m.group(1).upper())

    phones, seen_phones = [], set()
    for tag in soup.find_all("a", href=re.compile(r'^tel:')):
        num = tag.get_text(strip=True)
        if num and re.search(r'\d', num) and num not in seen_phones:
            seen_phones.add(num)
            phones.append(num)
    data["telephone1"] = phones[0] if len(phones) > 0 else ""
    data["telephone2"] = phones[1] if len(phones) > 1 else ""
    data["telephone3"] = phones[2] if len(phones) > 2 else ""

    EXCL = ["goafricaonline","facebook","twitter","linkedin","instagram",
            "youtube","google","maps","afrikad","mapitoo","whatsapp","tiktok"]
    for a in soup.find_all("a", href=True):
        h = a["href"]
        if h.startswith("http") and not any(x in h for x in EXCL):
            data["site_web"] = h.rstrip("/")
            break

    # Adresse : lire directement la balise <address> de GoAfrica
    addr_tag = soup.find("address")
    if addr_tag:
        parts = [p.strip() for p in addr_tag.stripped_strings if p.strip()]
        data["adresse"] = " | ".join(parts)

    # Ville : toujours le dernier segment de l'adresse, avant le " - "
    # Ex: "Rue X | Cocody | Abidjan - Côte d'Ivoire" → ville = "Abidjan"
    if data["adresse"]:
        last_seg = data["adresse"].split(" | ")[-1].strip()
        if " - " in last_seg:
            data["ville"] = last_seg.split(" - ")[0].strip()
        elif last_seg:
            data["ville"] = last_seg

    m = re.search(r'(\d+(?:\.\d+)?)\s*/\s*5', text)
    if m:
        data["note"] = m.group(1) + "/5"
    m = re.search(r'(\d+)\s*notes?\s+et\s+(\d+)\s*avis', text)
    if m:
        data["nb_avis"] = m.group(2)
    else:
        m = re.search(r'(\d+)\s*avis', text)
        if m:
            data["nb_avis"] = m.group(1)

    EXCL_D = ["go africa","cookie","mentions l","pack visibilit","annuaire",
              "reseau social","politique de","abonnez","portail","100%","made in africa"]
    for p in soup.find_all("p"):
        pt = p.get_text(strip=True)
        if len(pt) > 60 and not any(x in pt.lower() for x in EXCL_D):
            data["description"] = pt[:300]
            break

    return data



# ══════════════════════════════════════════════════════════════════
# ENRICHISSEMENT
# ══════════════════════════════════════════════════════════════════

COUNTRY_PHONE_MAP = {
    "ci":"CI","sn":"SN","cm":"CM","tg":"TG","bj":"BJ","ml":"ML",
    "bf":"BF","gn":"GN","ma":"MA","dz":"DZ","tn":"TN","ng":"NG",
    "gh":"GH","ke":"KE","za":"ZA","cd":"CD","cg":"CG","ga":"GA",
    "mg":"MG","eg":"EG","ne":"NE","td":"TD","mr":"MR","lr":"LR",
    "sl":"SL","gm":"GM","bi":"BI","rw":"RW","na":"NA","dj":"DJ",
    "et":"ET","mu":"MU","ao":"AO","mz":"MZ","tz":"TZ","ug":"UG",
}

def validate_phone(phone_str, country_code=""):
    """Valide et formate un numéro de téléphone."""
    if not phone_str or not phone_str.strip():
        return {"raw": phone_str, "valid": False, "formatted": "", "country": ""}
    try:
        region = COUNTRY_PHONE_MAP.get(country_code.lower(), None)
        parsed = phonenumbers.parse(phone_str, region)
        valid = phonenumbers.is_valid_number(parsed)
        formatted = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL) if valid else phone_str
        country = phonenumbers.region_code_for_number(parsed) if valid else ""
        return {"raw": phone_str, "valid": valid, "formatted": formatted, "country": country}
    except Exception:
        return {"raw": phone_str, "valid": False, "formatted": phone_str, "country": ""}


def geocode_address(address, ville, pays):
    """Géocode une adresse via Nominatim (OpenStreetMap, gratuit, sans clé API)."""
    if not address and not ville:
        return {"lat": None, "lng": None, "geocoded": False}
    query = ", ".join(filter(None, [address.split("|")[0].strip() if address else "", ville, pays]))
    if not query.strip():
        return {"lat": None, "lng": None, "geocoded": False}
    try:
        r = req_lib.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "format": "json", "limit": 1},
            headers={"User-Agent": "GoAfricaScraper/1.0"},
            timeout=5
        )
        data = r.json()
        if data:
            return {"lat": float(data[0]["lat"]), "lng": float(data[0]["lon"]), "geocoded": True}
    except Exception:
        pass
    return {"lat": None, "lng": None, "geocoded": False}


def enrich_row(row, country_code="", do_geocode=False):
    """Enrichit une ligne CSV avec validation téléphone + géocodage optionnel."""
    cc = country_code or ""
    # Validation téléphones
    for field in ["telephone1", "telephone2", "telephone3"]:
        val = row.get(field, "")
        if val:
            result = validate_phone(val, cc)
            if result["valid"]:
                row[field] = result["formatted"]
            row[f"{field}_valid"] = "Oui" if result["valid"] else "Non"
    # Géocodage
    if do_geocode:
        geo = geocode_address(row.get("adresse",""), row.get("ville",""), row.get("pays",""))
        row["latitude"]  = str(geo["lat"]) if geo["lat"] else ""
        row["longitude"] = str(geo["lng"]) if geo["lng"] else ""
    return row


def enrich_csv(slug, country_code="", do_geocode=False, job=None):
    """Enrichit un CSV existant en place."""
    csv_file = OUTPUT_DIR / f"{slug}.csv"
    if not csv_file.exists():
        return 0
    rows = []
    with open(csv_file, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        base_fields = reader.fieldnames or FIELDNAMES
        for row in reader:
            rows.append(row)

    # Nouveaux champs
    extra = ["telephone1_valid","telephone2_valid","telephone3_valid"]
    if do_geocode:
        extra += ["latitude","longitude"]
    all_fields = [f for f in base_fields if f not in extra] + extra

    enriched = 0
    for i, row in enumerate(rows):
        rows[i] = enrich_row(row, country_code, do_geocode)
        enriched += 1
        if job and i % 10 == 0:
            log(job, "info", f"  Enrichissement {i+1}/{len(rows)}...")

    out_file = OUTPUT_DIR / f"{slug}_enriched.csv"
    with open(out_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=all_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return enriched



# ══════════════════════════════════════════════════════════════════
# EMAIL
# ══════════════════════════════════════════════════════════════════

def send_email_report(job, settings=None):
    """Envoie un email de fin d'extraction avec rapport et CSV en pièce jointe."""
    if not settings:
        settings = load_settings()
    cfg = settings.get("email", {})
    if not cfg.get("user") or not cfg.get("to"):
        return False, "Email non configuré (expéditeur et destinataire requis)"
    if not cfg.get("password"):
        return False, "Mot de passe manquant"

    try:
        slugs  = job.get("slugs", [])
        done   = job.get("done", 0)
        errors = job.get("errors", 0)
        status = job.get("status", "?")
        started  = job.get("started_at", "")[:19].replace("T", " ")
        finished = job.get("finished_at", "")[:19].replace("T", " ")

        # Corps HTML
        status_icon = "✅" if status == "done" else "⛔"
        rows_html = "".join(
            f"<tr><td style='padding:6px 10px;border-bottom:1px solid #eee'>{s}</td>"
            f"<td style='padding:6px 10px;border-bottom:1px solid #eee;text-align:right'>"
            f"{(OUTPUT_DIR/f'{s}.csv').exists() and sum(1 for _ in open(OUTPUT_DIR/f'{s}.csv',encoding='utf-8-sig'))-1 or 0:,}</td></tr>"
            for s in slugs
        )

        html_body = f"""
<div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto">
  <div style="background:#111;color:#fff;padding:20px 24px;border-radius:8px 8px 0 0">
    <h2 style="margin:0;font-size:18px">🌍 GoAfrica Scraper — Rapport d'extraction</h2>
    <p style="margin:6px 0 0;opacity:.7;font-size:13px">{finished}</p>
  </div>
  <div style="background:#fff;padding:24px;border:1px solid #eee;border-radius:0 0 8px 8px">
    <div style="display:flex;gap:16px;margin-bottom:20px">
      <div style="flex:1;background:#f8f8f8;border-radius:8px;padding:16px;text-align:center">
        <div style="font-size:28px;font-weight:700">{done:,}</div>
        <div style="font-size:12px;color:#888">Entreprises extraites</div>
      </div>
      <div style="flex:1;background:#f8f8f8;border-radius:8px;padding:16px;text-align:center">
        <div style="font-size:28px;font-weight:700">{len(slugs)}</div>
        <div style="font-size:12px;color:#888">Sous-catégories</div>
      </div>
      <div style="flex:1;background:#{'e8f5e9' if status=='done' else 'ffebee'};border-radius:8px;padding:16px;text-align:center">
        <div style="font-size:28px">{status_icon}</div>
        <div style="font-size:12px;color:#888">{'Terminé' if status=='done' else 'Arrêté'}</div>
      </div>
    </div>
    <table style="width:100%;border-collapse:collapse;margin-bottom:20px">
      <tr style="background:#f8f8f8">
        <th style="padding:8px 10px;text-align:left;font-size:12px;color:#888">Sous-catégorie</th>
        <th style="padding:8px 10px;text-align:right;font-size:12px;color:#888">Entreprises</th>
      </tr>
      {rows_html}
    </table>
    <p style="font-size:12px;color:#aaa;margin:0">
      Démarré : {started} · Terminé : {finished}
      {f' · {errors} erreurs' if errors > 0 else ''}
    </p>
  </div>
</div>"""

        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"{status_icon} GoAfrica — {done:,} entreprises extraites"
        msg["From"]    = cfg["user"]
        msg["To"]      = cfg["to"]
        msg.attach(MIMEText(html_body, "html"))

        # Pièce jointe CSV si demandé
        if cfg.get("attach_csv"):
            for slug in slugs:
                csv_file = OUTPUT_DIR / f"{slug}.csv"
                if csv_file.exists() and csv_file.stat().st_size < 5 * 1024 * 1024:  # max 5MB
                    with open(csv_file, "rb") as f:
                        part = MIMEBase("application", "octet-stream")
                        part.set_payload(f.read())
                    encoders.encode_base64(part)
                    part.add_header("Content-Disposition", f"attachment; filename={csv_file.name}")
                    msg.attach(part)

        ctx = ssl.create_default_context()
        with smtplib.SMTP(cfg["smtp_host"], int(cfg["smtp_port"])) as server:
            server.starttls(context=ctx)
            server.login(cfg["user"], cfg["password"])
            server.sendmail(cfg["user"], cfg["to"], msg.as_string())

        return True, "Email envoyé avec succès"
    except Exception as e:
        return False, str(e)

# ══════════════════════════════════════════════════════════════════
# WORKER (thread d'extraction)
# ══════════════════════════════════════════════════════════════════

def log(job, type_, msg):
    """Ajoute un message au log du job."""
    job["log"].append({"type": type_, "msg": msg, "ts": datetime.now().strftime("%H:%M:%S")})


def load_progress(slug):
    f = OUTPUT_DIR / f"{slug}_progress.json"
    if f.exists():
        with open(f, encoding="utf-8") as fp:
            return json.load(fp)
    return {"last_list_page": 0, "processed_urls": [], "total_extracted": 0}


def save_progress(slug, progress):
    f = OUTPUT_DIR / f"{slug}_progress.json"
    with open(f, "w", encoding="utf-8") as fp:
        json.dump(progress, fp, ensure_ascii=False, indent=2)


def worker(job):
    """Thread d'extraction — tourne en arrière-plan."""
    try:
        for slug in job["slugs"]:
            if job["stop_requested"]:
                break

            cc = job.get("country_code", "")
            if cc:
                url = f"{BASE_URL}/{cc}/annuaire/{slug}"
            else:
                url = f"{ANNUAIRE}/{slug}"
            job["slug_current"] = slug
            log(job, "info", f"━━ Début : {slug}")

            # Déterminer catégorie/sous-catégorie depuis le catalogue
            categorie, sous_categorie = slug, slug.replace("-", " ").title()
            if CATALOGUE_FILE.exists():
                with open(CATALOGUE_FILE, encoding="utf-8") as f:
                    cat_data = json.load(f)
                for cat in cat_data:
                    for sub in cat.get("sous_categories", []):
                        if sub["slug"] == slug:
                            categorie = cat["label"]
                            sous_categorie = sub["label"]
                            break

            try:
                soup1 = fetch(url, job)
            except Exception as e:
                log(job, "error", f"Impossible de charger {url} : {e}")
                job["errors"] += 1
                continue

            total_r = get_total_results(soup1)
            total_p = get_total_pages(soup1)
            max_p = job["max_pages"]
            if max_p and max_p > 0:
                total_p = min(total_p, max_p)

            job["total_pages"] = total_p
            log(job, "info", f"  {total_r:,} entreprises · {total_p} pages")

            # Progression / reprise
            if job["resume"]:
                progress = load_progress(slug)
                start_page = progress["last_list_page"] + 1
                processed = set(progress["processed_urls"])
                total_done_slug = progress["total_extracted"]
                log(job, "info", f"  Reprise page {start_page} ({total_done_slug} déjà extraites)")
            else:
                progress = {"last_list_page": 0, "processed_urls": [], "total_extracted": 0}
                start_page = 1
                processed = set()
                total_done_slug = 0

            csv_file = OUTPUT_DIR / f"{slug}.csv"
            file_mode = "a" if job["resume"] and csv_file.exists() else "w"

            # Si le fichier est verrouillé (ex: ouvert dans Excel), renommer et réessayer
            if csv_file.exists() and file_mode == "a":
                try:
                    csv_file.open("a").close()  # test rapide
                except PermissionError:
                    alt = OUTPUT_DIR / f"{slug}_{datetime.now().strftime('%H%M%S')}.csv"
                    log(job, "warn", f"  ⚠️ Fichier verrouillé, écriture dans {alt.name}")
                    csv_file = alt
                    file_mode = "w"

            with open(csv_file, file_mode, newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
                if file_mode == "w":
                    writer.writeheader()

                for page_num in range(start_page, total_p + 1):
                    if job["stop_requested"]:
                        log(job, "warn", "⛔ Arrêt demandé")
                        break

                    page_url = url if page_num == 1 else f"{url}?p={page_num}"
                    log(job, "info", f"  📄 Page {page_num}/{total_p}")
                    job["pages_done"] = page_num

                    try:
                        soup = soup1 if page_num == 1 else fetch(page_url, job)
                        companies = extract_urls_from_list(soup)
                    except Exception as e:
                        log(job, "error", f"  Page {page_num} échouée : {e}")
                        job["errors"] += 1
                        break

                    for company in companies:
                        if job["stop_requested"]:
                            break
                        fiche_url = company["url_fiche"]
                        if fiche_url in processed:
                            continue

                        try:
                            row = extract_fiche(fiche_url, categorie, sous_categorie, job)
                            writer.writerow(row)
                            f.flush()
                            job["results"].append(row)
                            job["done"] += 1
                            total_done_slug += 1
                            tel = row["telephone1"] or "—"
                            log(job, "ok", f"  ✓ {row['nom'][:40]} | {tel}")
                        except Exception as e:
                            job["errors"] += 1
                            log(job, "error", f"  ✗ {company['nom'][:35]} : {e}")
                            row = {k: "" for k in FIELDNAMES}
                            row.update({"nom": company["nom"], "url_fiche": fiche_url,
                                        "categorie": categorie, "sous_categorie": sous_categorie})
                            writer.writerow(row)

                        processed.add(fiche_url)
                        time.sleep(job["pause"] + random.uniform(0, 0.5))

                    progress.update({"last_list_page": page_num,
                                     "processed_urls": list(processed),
                                     "total_extracted": total_done_slug})
                    save_progress(slug, progress)

                    if page_num < total_p:
                        time.sleep(PAUSE_LISTE)

            log(job, "ok", f"  ✅ {sous_categorie} : {total_done_slug} entreprises → {csv_file.name}")

        job["status"] = "stopped" if job["stop_requested"] else "done"
        job["finished_at"] = datetime.now().isoformat()
        log(job, "ok" if job["status"] == "done" else "warn",
            f"{'✅ Extraction terminée' if job['status'] == 'done' else '⛔ Extraction arrêtée'} — {job['done']} entreprises")

    except Exception as e:
        job["status"] = "error"
        job["finished_at"] = datetime.now().isoformat()
        log(job, "error", f"Erreur fatale : {e}")


# ══════════════════════════════════════════════════════════════════
# FLASK APP
# ══════════════════════════════════════════════════════════════════

app = Flask(__name__, static_folder=".")

# Configuration CORS depuis variables d'environnement
cors_origins = os.environ.get("CORS_ORIGINS", "*").split(",")
CORS(app, origins=cors_origins)

# Configuration Flask
app.config['SECRET_KEY'] = os.environ.get("SECRET_KEY", "dev-key-change-in-production")
app.config['MAX_CONTENT_LENGTH'] = int(os.environ.get("MAX_FILE_SIZE", "50")) * 1024 * 1024  # MB


@app.route("/")
def index():
    """Sert l'application HTML directement."""
    return send_from_directory(".", "goafrica_app.html")


@app.route("/api/status")
def api_status():
    """Vérifie que le serveur tourne et si le catalogue existe."""
    return jsonify({
        "ok": True,
        "catalogue": CATALOGUE_FILE.exists(),
        "catalogue_path": str(CATALOGUE_FILE),
        "output_dir": str(OUTPUT_DIR.absolute()),
    })


@app.route("/api/catalogue")
def api_catalogue():
    """Retourne le catalogue JSON."""
    if not CATALOGUE_FILE.exists():
        return jsonify({"error": "catalogue.json introuvable. Lancez : python scrape_goafrica_v6.py --catalogue"}), 404
    with open(CATALOGUE_FILE, encoding="utf-8") as f:
        return jsonify(json.load(f))


@app.route("/api/catalogue/build", methods=["POST"])
def api_catalogue_build():
    """Lance la construction du catalogue en arrière-plan."""
    from scrape_goafrica_v6 import build_catalogue
    job_id = f"catalogue_{int(time.time())}"
    job = new_job(job_id, [], 0, PAUSE_FICHE, False)

    def run():
        try:
            log(job, "info", "Construction du catalogue en cours...")
            build_catalogue(with_counts=True)
            log(job, "ok", "✅ Catalogue construit !")
            job["status"] = "done"
        except Exception as e:
            log(job, "error", f"Erreur : {e}")
            job["status"] = "error"

    threading.Thread(target=run, daemon=True).start()
    return jsonify({"job_id": job_id})


@app.route("/api/extract", methods=["POST"])
def api_extract():
    """Lance une extraction réelle en arrière-plan."""
    data = request.json
    slugs        = data.get("slugs", [])
    max_pages    = int(data.get("max_pages", 0)) or None
    pause        = float(data.get("pause", 1.5))
    resume       = bool(data.get("resume", False))
    country_code = data.get("country_code", "").strip().lower()
    threads      = max(1, min(int(data.get("threads", 1)), 5))  # max 5 threads
    enrich       = bool(data.get("enrich", False))
    geocode      = bool(data.get("geocode", False))

    if not slugs:
        return jsonify({"error": "Aucun slug fourni"}), 400

    job_id = f"job_{int(time.time())}"
    job = new_job(job_id, slugs, max_pages, pause, resume, country_code, threads, enrich, geocode)

    if threads > 1:
        t = threading.Thread(target=worker_parallel, args=(job,), daemon=True)
    else:
        t = threading.Thread(target=worker, args=(job,), daemon=True)
    t.start()

    return jsonify({"job_id": job_id, "message": f"Extraction lancée ({threads} thread(s)) pour {len(slugs)} sous-catégorie(s)"})


@app.route("/api/job/<job_id>")
def api_job_status(job_id):
    """Retourne l'état d'un job (polling)."""
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job introuvable"}), 404
    return jsonify({
        "id":           job["id"],
        "status":       job["status"],
        "slug_current": job["slug_current"],
        "done":         job["done"],
        "errors":       job["errors"],
        "pages_done":   job["pages_done"],
        "total_pages":  job["total_pages"],
        "log":          job["log"][-100:],   # derniers 100 logs
        "results":      job["results"][-50:], # dernières 50 entreprises
        "started_at":   job["started_at"],
        "finished_at":  job["finished_at"],
    })


@app.route("/api/job/<job_id>/stop", methods=["POST"])
def api_job_stop(job_id):
    """Demande l'arrêt propre d'un job."""
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job introuvable"}), 404
    job["stop_requested"] = True
    return jsonify({"message": "Arrêt demandé"})




@app.route("/api/job/<job_id>/xlsx")
def api_job_xlsx(job_id):
    """Télécharge le fichier Excel d'un job avec mise en forme."""
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job introuvable"}), 404

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Entreprises"

    # En-têtes stylisés
    header_fill = PatternFill("solid", fgColor="1a1a1a")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    headers = ["Nom", "URL Fiche", "Catégorie", "Sous-catégorie", "Pays", "Ville",
               "Adresse", "Téléphone 1", "Téléphone 2", "Téléphone 3",
               "Site web", "Note", "Nb avis", "Premium", "Description"]
    col_widths = [35, 45, 25, 30, 18, 18, 50, 18, 18, 18, 35, 8, 8, 10, 60]

    for ci, (h, w) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=1, column=ci, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w
    ws.row_dimensions[1].height = 20
    ws.freeze_panes = "A2"

    # Données avec dédoublonnage sur url_fiche
    seen_urls = set()
    row_num = 2
    for slug in job["slugs"]:
        csv_file = OUTPUT_DIR / f"{slug}.csv"
        if not csv_file.exists():
            continue
        with open(csv_file, encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                url_fiche = row.get("url_fiche", "")
                if url_fiche in seen_urls:
                    continue
                seen_urls.add(url_fiche)
                values = [
                    row.get("nom",""), row.get("url_fiche",""),
                    row.get("categorie",""), row.get("sous_categorie",""),
                    row.get("pays",""), row.get("ville",""), row.get("adresse",""),
                    row.get("telephone1",""), row.get("telephone2",""), row.get("telephone3",""),
                    row.get("site_web",""), row.get("note",""), row.get("nb_avis",""),
                    row.get("premium",""), row.get("description","")
                ]
                for ci, val in enumerate(values, 1):
                    ws.cell(row=row_num, column=ci, value=val)
                row_num += 1

    # Zebra striping
    light_fill = PatternFill("solid", fgColor="F8F8F8")
    for r in range(2, row_num):
        if r % 2 == 0:
            for c in range(1, len(headers)+1):
                ws.cell(row=r, column=c).fill = light_fill

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    total = row_num - 2
    return Response(
        output.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=goafrica_{job_id}_{total}ent.xlsx"}
    )


@app.route("/api/job/<job_id>/csv")
def api_job_csv(job_id):
    """Télécharge le CSV d'un job terminé."""
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job introuvable"}), 404

    # Fusionner tous les CSV des slugs du job
    output = StringIO()
    output.write('\ufeff')  # BOM UTF-8 pour Excel
    writer = csv.DictWriter(output, fieldnames=FIELDNAMES)
    writer.writeheader()
    seen_urls = set()
    for slug in job["slugs"]:
        csv_file = OUTPUT_DIR / f"{slug}.csv"
        if csv_file.exists():
            with open(csv_file, encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    url = row.get("url_fiche","")
                    if url and url in seen_urls:
                        continue
                    seen_urls.add(url)
                    writer.writerow(row)

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=goafrica_{job_id}.csv"}
    )




# ══════════════════════════════════════════════════════════════════
# WORKER PARALLELE
# ══════════════════════════════════════════════════════════════════

def worker_parallel(job):
    """Worker multi-thread : extrait N sous-catégories en parallèle."""
    n = job.get("threads", 2)
    slugs = job["slugs"]
    log(job, "info", f"Mode parallèle : {n} threads pour {len(slugs)} sous-catégories")

    lock = threading.Lock()

    def run_one(slug):
        if job["stop_requested"]:
            return
        # Créer un sous-job temporaire pour ce slug
        sub = dict(job)
        sub["slugs"] = [slug]
        sub["log"] = []
        sub["results"] = []
        sub["done"] = 0
        sub["errors"] = 0
        sub["pages_done"] = 0
        sub["total_pages"] = 0
        sub["stop_requested"] = False
        sub["slug_current"] = slug

        worker(sub)  # extraction normale

        with lock:
            job["done"] += sub["done"]
            job["errors"] += sub["errors"]
            job["log"].extend(sub["log"])
            job["results"].extend(sub["results"][-10:])
            if job["stop_requested"]:
                sub["stop_requested"] = True

    with concurrent.futures.ThreadPoolExecutor(max_workers=n) as ex:
        futures = {ex.submit(run_one, slug): slug for slug in slugs}
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
            except Exception as e:
                log(job, "error", f"Thread erreur : {e}")

    # Enrichissement post-extraction si demandé
    if job.get("enrich") and not job["stop_requested"]:
        log(job, "info", "Enrichissement des données...")
        for slug in slugs:
            enrich_csv(slug, job.get("country_code",""), job.get("geocode", False), job)

    job["status"] = "stopped" if job["stop_requested"] else "done"
    job["finished_at"] = datetime.now().isoformat()
    log(job, "ok", f"✅ Terminé ({n} threads) — {job['done']} entreprises")


# ══════════════════════════════════════════════════════════════════
# ROUTES PLANIFICATION
# ══════════════════════════════════════════════════════════════════

@app.route("/api/schedule", methods=["POST"])
def api_schedule():
    """Planifie une extraction à une heure précise."""
    data = request.json
    slugs        = data.get("slugs", [])
    run_at       = data.get("run_at", "")     # format "HH:MM" ou datetime ISO
    repeat       = data.get("repeat", "once") # once | daily | weekly
    max_pages    = int(data.get("max_pages", 0)) or None
    pause        = float(data.get("pause", 1.5))
    country_code = data.get("country_code", "")
    threads      = max(1, min(int(data.get("threads", 1)), 5))
    enrich       = bool(data.get("enrich", False))
    geocode      = bool(data.get("geocode", False))

    if not slugs or not run_at:
        return jsonify({"error": "slugs et run_at requis"}), 400

    sched_id = f"sched_{int(time.time())}"

    def launch():
        job_id = f"job_{int(time.time())}"
        job = new_job(job_id, slugs, max_pages, pause, False, country_code, threads, enrich, geocode)
        log(job, "info", f"Démarré automatiquement par planification {sched_id}")
        t = threading.Thread(target=worker_parallel if threads > 1 else worker, args=(job,), daemon=True)
        t.start()
        scheduled_jobs[sched_id]["last_run"] = datetime.now().isoformat()
        scheduled_jobs[sched_id]["last_job_id"] = job_id

    # Parser l'heure
    try:
        if "T" in run_at:  # datetime complet ISO
            run_dt = datetime.fromisoformat(run_at)
            trigger = "date"
            trigger_args = {"run_date": run_dt}
        else:  # HH:MM
            h, m = map(int, run_at.split(":"))
            if repeat == "daily":
                trigger = "cron"
                trigger_args = {"hour": h, "minute": m}
            elif repeat == "weekly":
                trigger = "cron"
                trigger_args = {"day_of_week": datetime.now().weekday(), "hour": h, "minute": m}
            else:  # once : aujourd'hui à cette heure
                trigger = "cron"
                trigger_args = {"hour": h, "minute": m, "end_date": datetime.now().strftime("%Y-%m-%d 23:59:59")}
    except Exception as e:
        return jsonify({"error": f"Format heure invalide : {e}"}), 400

    apjob = scheduler.add_job(launch, trigger, id=sched_id, **trigger_args, misfire_grace_time=60)

    scheduled_jobs[sched_id] = {
        "id": sched_id,
        "slugs": slugs,
        "run_at": run_at,
        "repeat": repeat,
        "threads": threads,
        "country_code": country_code,
        "status": "scheduled",
        "last_run": None,
        "last_job_id": None,
        "created_at": datetime.now().isoformat(),
    }

    return jsonify({"sched_id": sched_id, "message": f"Extraction planifiée à {run_at} ({repeat})"})


@app.route("/api/schedule", methods=["GET"])
def api_schedule_list():
    """Liste les planifications actives."""
    return jsonify(list(scheduled_jobs.values()))


@app.route("/api/schedule/<sched_id>", methods=["DELETE"])
def api_schedule_delete(sched_id):
    """Supprime une planification."""
    try:
        scheduler.remove_job(sched_id)
    except Exception:
        pass
    scheduled_jobs.pop(sched_id, None)
    return jsonify({"message": "Planification supprimée"})


# ══════════════════════════════════════════════════════════════════
# ROUTE ENRICHISSEMENT
# ══════════════════════════════════════════════════════════════════

@app.route("/api/enrich", methods=["POST"])
def api_enrich():
    """Enrichit un ou plusieurs CSV existants."""
    data = request.json
    slugs        = data.get("slugs", [])
    country_code = data.get("country_code", "")
    do_geocode   = bool(data.get("geocode", False))

    if not slugs:
        return jsonify({"error": "slugs requis"}), 400

    job_id = f"enrich_{int(time.time())}"
    job = new_job(job_id, slugs, None, 0, False, country_code)
    job["status"] = "running"

    def run():
        total = 0
        for slug in slugs:
            log(job, "info", f"Enrichissement de {slug}...")
            n = enrich_csv(slug, country_code, do_geocode, job)
            total += n
            log(job, "ok", f"  ✅ {slug} : {n} lignes enrichies → {slug}_enriched.csv")
        job["done"] = total
        job["status"] = "done"
        job["finished_at"] = datetime.now().isoformat()
        log(job, "ok", f"✅ Enrichissement terminé — {total} entreprises")

    threading.Thread(target=run, daemon=True).start()
    return jsonify({"job_id": job_id, "message": f"Enrichissement lancé pour {len(slugs)} fichier(s)"})


@app.route("/api/validate_phone", methods=["POST"])
def api_validate_phone():
    """Valide un numéro de téléphone."""
    data = request.json
    phone = data.get("phone", "")
    cc = data.get("country_code", "")
    return jsonify(validate_phone(phone, cc))



# ══════════════════════════════════════════════════════════════════
# ROUTES EXPLOITATION DES DONNÉES
# ══════════════════════════════════════════════════════════════════

@app.route("/api/stats")
def api_stats():
    """Stats agrégées sur tous les CSV pour les graphiques."""
    stats = {
        "by_category": {},
        "by_country": {},
        "by_premium": {"Oui": 0, "Non": 0},
        "by_note": {},
        "total": 0,
        "with_phone": 0,
        "with_site": 0,
        "with_note": 0,
    }
    for csv_file in OUTPUT_DIR.glob("*.csv"):
        if "_enriched" in csv_file.name or "_progress" in csv_file.name:
            continue
        try:
            with open(csv_file, encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    stats["total"] += 1
                    cat = row.get("sous_categorie") or row.get("categorie") or "Autre"
                    stats["by_category"][cat] = stats["by_category"].get(cat, 0) + 1
                    pays = row.get("pays", "") or "Inconnu"
                    stats["by_country"][pays] = stats["by_country"].get(pays, 0) + 1
                    prem = row.get("premium", "Non")
                    stats["by_premium"][prem] = stats["by_premium"].get(prem, 0) + 1
                    if row.get("telephone1"):
                        stats["with_phone"] += 1
                    if row.get("site_web"):
                        stats["with_site"] += 1
                    if row.get("note"):
                        stats["with_note"] += 1
                        note_key = row["note"].split("/")[0]
                        stats["by_note"][note_key] = stats["by_note"].get(note_key, 0) + 1
        except Exception:
            continue
    # Trier par valeur décroissante
    stats["by_category"] = dict(sorted(stats["by_category"].items(), key=lambda x: -x[1])[:20])
    stats["by_country"]  = dict(sorted(stats["by_country"].items(),  key=lambda x: -x[1])[:20])
    return jsonify(stats)


@app.route("/api/search")
def api_search():
    """Recherche dans tous les CSV avec filtres."""
    q       = request.args.get("q", "").lower().strip()
    pays    = request.args.get("pays", "").strip()
    cat     = request.args.get("cat", "").strip()
    premium = request.args.get("premium", "").strip()
    limit   = int(request.args.get("limit", 100))
    offset  = int(request.args.get("offset", 0))

    results = []
    total   = 0

    for csv_file in OUTPUT_DIR.glob("*.csv"):
        if "_enriched" in csv_file.name or "_progress" in csv_file.name:
            continue
        try:
            with open(csv_file, encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    # Filtres
                    if q and q not in (row.get("nom","") + row.get("adresse","") + row.get("description","")).lower():
                        continue
                    if pays and pays.lower() not in row.get("pays","").lower():
                        continue
                    if cat and cat.lower() not in (row.get("sous_categorie","") + row.get("categorie","")).lower():
                        continue
                    if premium and row.get("premium","") != premium:
                        continue
                    total += 1
                    if total > offset and len(results) < limit:
                        results.append({
                            "nom":           row.get("nom",""),
                            "url_fiche":     row.get("url_fiche",""),
                            "sous_categorie":row.get("sous_categorie",""),
                            "pays":          row.get("pays",""),
                            "ville":         row.get("ville",""),
                            "telephone1":    row.get("telephone1",""),
                            "telephone2":    row.get("telephone2",""),
                            "site_web":      row.get("site_web",""),
                            "note":          row.get("note",""),
                            "premium":       row.get("premium",""),
                            "adresse":       row.get("adresse",""),
                        })
        except Exception:
            continue

    return jsonify({"total": total, "results": results, "offset": offset, "limit": limit})


@app.route("/api/settings", methods=["GET"])
def api_settings_get():
    """Retourne les paramètres (sans le mot de passe)."""
    s = load_settings()
    safe = dict(s)
    if "email" in safe:
        safe["email"] = dict(safe["email"])
        safe["email"]["password"] = "***" if safe["email"].get("password") else ""
    return jsonify(safe)


@app.route("/api/settings", methods=["POST"])
def api_settings_save():
    """Sauvegarde les paramètres."""
    data = request.json
    current = load_settings()
    # Ne pas écraser le mot de passe si on reçoit "***"
    if data.get("email", {}).get("password") == "***":
        data["email"]["password"] = current.get("email", {}).get("password", "")
    current.update(data)
    save_settings(current)
    return jsonify({"message": "Paramètres sauvegardés"})


@app.route("/api/email/test", methods=["POST"])
def api_email_test():
    """Envoie un email de test."""
    settings = load_settings()
    data = request.json
    if data:
        if data.get("email", {}).get("password") == "***":
            data["email"]["password"] = settings.get("email", {}).get("password", "")
        settings.update(data)
    # Créer un job fictif pour le test
    fake_job = {"slugs": ["test"], "done": 42, "errors": 0,
                "status": "done", "started_at": datetime.now().isoformat(),
                "finished_at": datetime.now().isoformat()}
    ok, msg = send_email_report(fake_job, settings)
    return jsonify({"ok": ok, "message": msg})

@app.route("/api/files")
def api_files():
    """Liste les CSV déjà extraits dans goafrica_data/."""
    files = []
    for f in sorted(OUTPUT_DIR.glob("*.csv")):
        lines = sum(1 for _ in open(f, encoding="utf-8-sig")) - 1  # -1 pour header
        files.append({
            "name": f.name,
            "slug": f.stem,
            "size_kb": round(f.stat().st_size / 1024, 1),
            "rows": lines,
            "modified": datetime.fromtimestamp(f.stat().st_mtime).strftime("%d/%m/%Y %H:%M"),
        })
    return jsonify(files)


@app.route("/api/files/<filename>")
def api_download_file(filename):
    """Télécharge un CSV existant."""
    return send_from_directory(OUTPUT_DIR, filename, as_attachment=True)

@app.route("/api/files/<filename>", methods=["DELETE"])
def api_delete_file(filename):
    """Supprime un fichier CSV et son fichier de progression."""
    # Sécurité : uniquement les .csv dans OUTPUT_DIR
    if not filename.endswith(".csv") or "/" in filename or "\\" in filename:
        return jsonify({"error": "Fichier invalide"}), 400
    f = OUTPUT_DIR / filename
    if not f.exists():
        return jsonify({"error": "Fichier introuvable"}), 404
    f.unlink()
    # Supprimer aussi le fichier de progression associé si existe
    slug = f.stem
    prog = OUTPUT_DIR / f"{slug}_progress.json"
    if prog.exists():
        prog.unlink()
    return jsonify({"message": f"{filename} supprimé"})

@app.route("/api/files", methods=["DELETE"])
def api_delete_all_files():
    """Supprime tous les CSV de goafrica_data/."""
    deleted = []
    for f in OUTPUT_DIR.glob("*.csv"):
        f.unlink()
        deleted.append(f.name)
    for f in OUTPUT_DIR.glob("*_progress.json"):
        f.unlink()
    return jsonify({"message": f"{len(deleted)} fichier(s) supprimé(s)", "deleted": deleted})


# ══════════════════════════════════════════════════════════════════
# LANCEMENT
# ══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import os
    
    # Configuration pour production
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV") != "production"
    
    print("\n" + "="*55)
    print("  GoAfrica Scraper — Serveur")
    print("="*55)
    print(f"  Port       : {port}")
    print(f"  Mode       : {'Production' if not debug else 'Development'}")
    print(f"  Données    : {OUTPUT_DIR.absolute()}")
    print(f"  Catalogue  : {'✅ Présent' if CATALOGUE_FILE.exists() else '⚠️  Absent (lancez --catalogue)'}")
    print("="*55)
    
    if debug:
        print("  Mode développement - http://localhost:5000")
        print("  Ctrl+C pour arrêter\n")
        app.run(host="0.0.0.0", port=port, debug=True, threaded=True)
    else:
        print("  Mode production - Utilise Gunicorn\n")
        # En production, on utilise Gunicorn
        from gunicorn.app.wsgiapp import WSGIApplication
        
        class StandaloneApplication(WSGIApplication):
            def __init__(self, app, options=None):
                self.options = options or {}
                self.application = app
                super().__init__()
            
            def load_config(self):
                for key, value in self.options.items():
                    self.cfg.set(key.lower(), value)
            
            def load(self):
                return self.application
        
        options = {
            'bind': f'0.0.0.0:{port}',
            'workers': 2,
            'worker_class': 'sync',
            'timeout': 120,
            'keepalive': 5,
            'max_requests': 1000,
            'max_requests_jitter': 100,
            'preload_app': True,
        }
        
        StandaloneApplication(app, options).run()