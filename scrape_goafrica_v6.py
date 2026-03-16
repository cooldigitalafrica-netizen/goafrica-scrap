"""
GoAfrica Scraper v6 - Auto-decouverte des sous-categories + extraction

Nouveautes v6 :
  - Mode --catalogue : crawle toutes les categories et exporte catalog.json
    (alimente l'application web avec les vraies sous-categories)
  - Mode --url       : extraction d'une sous-categorie (identique v5)
  - Mode --all       : enchaine toutes les sous-categories du catalogue

Installation :
  pip install requests beautifulsoup4

Usage :
  # 1. Construire le catalogue complet (a faire une fois)
  python scrape_goafrica_v6.py --catalogue

  # 2. Extraire une sous-categorie
  python scrape_goafrica_v6.py --url https://www.goafricaonline.com/annuaire/agences-de-communication

  # 3. Extraire UNE categorie entiere
  python scrape_goafrica_v6.py --url https://www.goafricaonline.com/annuaire/communication-publicite --all-subs

  # 4. Extraire TOUTES les categories (long !)
  python scrape_goafrica_v6.py --all

  # 5. Reprendre apres interruption
  python scrape_goafrica_v6.py --url https://www.goafricaonline.com/annuaire/agences-de-communication --resume

  # 6. Limiter a N pages pour test
  python scrape_goafrica_v6.py --url https://www.goafricaonline.com/annuaire/agences-de-communication --max-pages 1
"""

import re
import time
import csv
import json
import random
import argparse
from pathlib import Path
import requests
from bs4 import BeautifulSoup

# ── Configuration ──────────────────────────────────────────────
BASE_URL    = "https://www.goafricaonline.com"
ANNUAIRE    = BASE_URL + "/annuaire"

PAUSE_LISTE    = 1.5
PAUSE_FICHE    = 1.5
PAUSE_CATALOGUE= 1.0
PAUSE_RETRY    = 10.0  # apres echec avant retry
PAUSE_BAN      = 60.0  # pause longue si blocage detecte
MAX_RETRIES    = 4
OUTPUT_DIR     = Path("goafrica_data")
CATALOGUE_FILE = OUTPUT_DIR / "catalogue.json"

# Rotation de User-Agents (Chrome, Firefox, Edge, Safari)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

def get_headers():
    """Headers realistes avec User-Agent aleatoire."""
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Cache-Control": "max-age=0",
        "Referer": "https://www.goafricaonline.com/annuaire",
    }

# Compteur de requetes pour variation des pauses
_req_count = 0

# 32 categories principales connues
CATEGORIES_PRINCIPALES = [
    ("Communication, publicité",            "communication-publicite"),
    ("Bâtiment et construction",            "entreprises-batiment-construction"),
    ("Finances",                             "entreprises-finances"),
    ("Commerces",                            "commerces"),
    ("Automobile / Moto",                    "automobile-moto"),
    ("Informatique, internet",               "informatique-internet"),
    ("Immobilier",                           "professionnels-immobilier"),
    ("Comptabilité, juridique et conseil",   "comptabilite-juridique-conseil"),
    ("Tourisme et loisirs",                  "tourisme-et-loisirs"),
    ("Santé",                                "sante"),
    ("Administrations",                      "administrations"),
    ("Alimentation",                         "alimentation"),
    ("Animaux",                              "animaux"),
    ("Artisans",                             "artisans"),
    ("Maison et décoration",                 "maison-decoration"),
    ("Mode, vêtements et textiles",          "mode-vetements-textiles"),
    ("Télécommunications",                   "telecommunications"),
    ("Agroalimentaire",                      "entreprises-agroalimentaires"),
    ("Associations professionnelles",        "associations-professionnelles"),
    ("Autres",                               "autres"),
    ("Bien être",                            "bien-etre"),
    ("Emploi",                               "emploi"),
    ("Energie",                              "secteur-energie"),
    ("Formations, éducation",               "formations-education"),
    ("Hygiène",                              "produits-hygiene"),
    ("Import et export",                     "commerce-import-export"),
    ("Industries",                           "industries"),
    ("Sécurité",                             "societes-securite"),
    ("Services",                             "societes-services"),
    ("Sport",                                "sport"),
    ("Transports",                           "transports"),
    ("Urgence",                              "urgence"),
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
    "zm": "Zambie",            "zw": "Zimbabwe",          "bw": "Botswana",
    "na": "Namibie",           "sz": "Eswatini",          "ls": "Lesotho",
    "dj": "Djibouti",          "er": "Erythree",          "so": "Somalie",
    "sd": "Soudan",            "ly": "Libye",             "cf": "Rep. Centrafricaine",
    "gq": "Guinee Equatoriale","st": "Sao Tome",          "mu": "Maurice",
    "sc": "Seychelles",        "et": "Ethiopie",          "cf": "Rep. Centrafricaine",
}

FIELDNAMES = [
    "nom", "url_fiche", "categorie", "sous_categorie",
    "pays", "ville", "adresse",
    "telephone1", "telephone2", "telephone3",
    "site_web", "note", "nb_avis", "premium", "description"
]


# ══════════════════════════════════════════════════════════════════
# UTILITAIRES
# ══════════════════════════════════════════════════════════════════

def is_blocked(response, soup):
    """Detecte si GoAfrica a bloque la requete."""
    # Codes HTTP de blocage
    if response.status_code in (403, 429, 503):
        return True, f"HTTP {response.status_code}"
    # Page de captcha ou blocage dans le contenu
    text = soup.get_text().lower()
    signals = ["captcha", "access denied", "too many requests",
               "vous avez ete bloque", "blocked", "rate limit"]
    for s in signals:
        if s in text:
            return True, f"Signal blocage: '{s}'"
    # Page anormalement courte (< 2000 chars) pour une page liste
    if len(response.text) < 2000 and "/annuaire/" in response.url:
        return True, f"Page trop courte ({len(response.text)} chars)"
    return False, ""


def fetch(url):
    """Fetch avec retry, rotation User-Agent et detection de blocage."""
    global _req_count
    session = requests.Session()

    for attempt in range(MAX_RETRIES):
        try:
            # Pause variable : legere jitter pour eviter les patterns reguliers
            if attempt > 0:
                jitter = random.uniform(0.5, 2.0)
                wait = PAUSE_RETRY + jitter
                print(f" [attente {wait:.1f}s avant retry {attempt+1}/{MAX_RETRIES}]",
                      end="", flush=True)
                time.sleep(wait)

            r = session.get(url, headers=get_headers(), timeout=20)
            soup = BeautifulSoup(r.text, "html.parser")

            # Detection de blocage
            blocked, reason = is_blocked(r, soup)
            if blocked:
                print(f"\n  ⚠️  BLOCAGE DETECTE : {reason}")
                if attempt < MAX_RETRIES - 1:
                    wait = PAUSE_BAN * (attempt + 1)
                    print(f"  ⏳ Pause anti-ban de {wait:.0f}s...", flush=True)
                    time.sleep(wait)
                    continue
                else:
                    raise RuntimeError(f"Bloque apres {MAX_RETRIES} tentatives : {reason}")

            r.raise_for_status()

            # Toutes les N requetes, pause un peu plus longue (comportement humain)
            _req_count += 1
            if _req_count % 50 == 0:
                pause = random.uniform(3.0, 6.0)
                print(f"\n  [pause naturelle {pause:.1f}s apres {_req_count} requetes]", flush=True)
                time.sleep(pause)

            return soup

        except RuntimeError:
            raise
        except Exception as e:
            if attempt < MAX_RETRIES - 1:
                print(f" [erreur: {type(e).__name__}, retry {attempt+1}]",
                      end="", flush=True)
            else:
                raise RuntimeError(f"Echec fetch {url} apres {MAX_RETRIES} tentatives : {e}")


def get_total_pages(soup):
    pages = []
    for a in soup.find_all("a", href=re.compile(r'\?p=\d+')):
        m = re.search(r'\?p=(\d+)', a["href"])
        if m:
            pages.append(int(m.group(1)))
    return max(pages) if pages else 1


def get_total_results(soup):
    # Essai 1 : chercher dans le HTML brut (evite pb d'encodage get_text)
    html = str(soup)
    patterns = [
        r'[\u279e\u2192>]\s*([\d][\d\s\u00a0\u202f]*)\s*r[eé]sultats?',
        r'([\d][\d\s\u00a0\u202f]{1,8})\s*r[eé]sultats?',
        r'r[eé]sultats?\s*:\s*([\d][\d\s\u00a0\u202f]*)',
    ]
    for pat in patterns:
        m = re.search(pat, html, re.IGNORECASE)
        if m:
            nb = int(re.sub(r'[\s\u00a0\u202f]', '', m.group(1)))
            if nb > 0:
                return nb

    # Essai 2 : compter les liens de pagination pour estimer
    pages = get_total_pages(soup)
    if pages > 1:
        return pages * 30  # ~30 entreprises par page

    return 0


# ══════════════════════════════════════════════════════════════════
# MODE CATALOGUE : auto-decouverte des sous-categories
# ══════════════════════════════════════════════════════════════════

def discover_subcategories(cat_label, cat_slug):
    """
    Crawle la page d'une categorie principale et extrait
    toutes ses sous-categories (liens /annuaire/xxx).
    Retourne une liste de dicts {label, slug, nb_entreprises}.
    """
    url = f"{ANNUAIRE}/{cat_slug}"
    try:
        soup = fetch(url)
    except Exception as e:
        print(f"  ERREUR : {e}")
        return []

    subs = []
    seen = set()

    # Les sous-categories sont dans des balises <h3> avec un lien /annuaire/xxx
    for h3 in soup.find_all("h3"):
        a = h3.find("a", href=re.compile(r'/annuaire/[^/]+$'))
        if not a:
            continue
        href = a["href"]
        sub_slug = href.rstrip("/").split("/")[-1]

        # Exclure la categorie elle-meme et les doublons
        if sub_slug == cat_slug or sub_slug in seen:
            continue
        # Exclure les liens non pertinents
        if sub_slug in ("annuaire", "emploi", "pros", "explorer"):
            continue

        seen.add(sub_slug)
        label = a.get_text(strip=True)
        subs.append({
            "label": label,
            "slug": sub_slug,
            "url": f"{ANNUAIRE}/{sub_slug}",
            "nb_entreprises": None
        })

    return subs


def enrich_with_counts(subs):
    """
    Pour chaque sous-categorie, recupere le nombre d'entreprises
    en visitant la page et en lisant le compteur de resultats.
    """
    for sub in subs:
        try:
            soup = fetch(sub["url"])
            nb = get_total_results(soup)
            sub["nb_entreprises"] = nb if nb > 0 else None
            nb_str = f"{nb:,}" if nb else "?"
            print(f"    {sub['label']:<45} {nb_str:>8} entreprises")
        except Exception as e:
            print(f"    {sub['label']:<45} ERREUR: {e}")
        time.sleep(PAUSE_CATALOGUE)
    return subs


def build_catalogue(with_counts=True):
    """
    Crawle les 32 categories principales, decouvre toutes les
    sous-categories, et sauvegarde catalogue.json.
    """
    OUTPUT_DIR.mkdir(exist_ok=True)
    catalogue = []
    total_subs = 0

    print(f"\n{'='*60}")
    print(f"  GoAfrica Scraper v6 — Construction du catalogue")
    print(f"{'='*60}\n")

    for i, (cat_label, cat_slug) in enumerate(CATEGORIES_PRINCIPALES, 1):
        print(f"\n[{i:>2}/{len(CATEGORIES_PRINCIPALES)}] {cat_label}")
        print(f"  URL : {ANNUAIRE}/{cat_slug}")

        subs = discover_subcategories(cat_label, cat_slug)
        print(f"  -> {len(subs)} sous-categories trouvees")

        if with_counts and subs:
            print("  Recuperation des compteurs...")
            subs = enrich_with_counts(subs)

        total_subs_cat = sum(s["nb_entreprises"] or 0 for s in subs)
        catalogue.append({
            "label": cat_label,
            "slug": cat_slug,
            "url": f"{ANNUAIRE}/{cat_slug}",
            "nb_sous_categories": len(subs),
            "nb_entreprises_total": total_subs_cat if total_subs_cat > 0 else None,
            "sous_categories": subs
        })
        total_subs += len(subs)

        time.sleep(PAUSE_LISTE)

    # Sauvegarde catalogue.json
    with open(CATALOGUE_FILE, "w", encoding="utf-8") as f:
        json.dump(catalogue, f, ensure_ascii=False, indent=2)

    total_entreprises = sum(
        s["nb_entreprises"] or 0
        for cat in catalogue
        for s in cat["sous_categories"]
    )

    print(f"\n{'='*60}")
    print(f"  Catalogue construit !")
    print(f"  Categories      : {len(catalogue)}")
    print(f"  Sous-categories : {total_subs}")
    print(f"  Entreprises est.: {total_entreprises:,}")
    print(f"  Fichier         : {CATALOGUE_FILE}")
    print(f"{'='*60}\n")

    # Afficher le resume
    print(f"\n{'─'*60}")
    print(f"  {'CATEGORIE':<40} {'SOUS-CAT':>8} {'ENTREPRISES':>12}")
    print(f"{'─'*60}")
    for cat in catalogue:
        nb_e = cat["nb_entreprises_total"]
        nb_e_str = f"{nb_e:,}" if nb_e else "?"
        print(f"  {cat['label']:<40} {cat['nb_sous_categories']:>8} {nb_e_str:>12}")
    print(f"{'─'*60}")
    print(f"  {'TOTAL':<40} {total_subs:>8} {total_entreprises:>12,}")
    print(f"{'─'*60}\n")

    return catalogue


def load_catalogue():
    """Charge le catalogue existant ou le construit si absent."""
    if CATALOGUE_FILE.exists():
        with open(CATALOGUE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    print("  Catalogue non trouve. Lancez d'abord : python scrape_goafrica_v6.py --catalogue")
    return None


# ══════════════════════════════════════════════════════════════════
# EXTRACTION ENTREPRISES (identique v5)
# ══════════════════════════════════════════════════════════════════

def extract_urls_from_list(soup):
    companies = []
    seen = set()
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


def extract_fiche(url, categorie, sous_categorie):
    soup = fetch(url)
    text = soup.get_text(separator="\n", strip=True)

    data = {k: "" for k in FIELDNAMES}
    data["url_fiche"]      = url
    data["categorie"]      = categorie
    data["sous_categorie"] = sous_categorie
    data["premium"]        = "Non"

    # Nom
    h1 = soup.find("h1")
    if h1:
        data["nom"] = h1.get_text(strip=True)

    # Premium
    if "PREMIUM" in text:
        data["premium"] = "Oui"

    # Pays depuis code URL
    m = re.search(r'goafricaonline\.com/([a-z]{2})/', url)
    if m:
        data["pays"] = PAYS_CODES.get(m.group(1), m.group(1).upper())

    # Telephones
    phones, seen_phones = [], set()
    for tag in soup.find_all("a", href=re.compile(r'^tel:')):
        num = tag.get_text(strip=True)
        if num and re.search(r'\d', num) and num not in seen_phones:
            seen_phones.add(num)
            phones.append(num)
    data["telephone1"] = phones[0] if len(phones) > 0 else ""
    data["telephone2"] = phones[1] if len(phones) > 1 else ""
    data["telephone3"] = phones[2] if len(phones) > 2 else ""

    # Site web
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

    # Note et avis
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

    # Description
    EXCL_D = ["go africa","cookie","mentions l","pack visibilit","annuaire",
              "reseau social","politique de","abonnez","portail","100%",
              "made in africa","inscrivez"]
    for p in soup.find_all("p"):
        pt = p.get_text(strip=True)
        if len(pt) > 60 and not any(x in pt.lower() for x in EXCL_D):
            data["description"] = pt[:300]
            break

    return data


# ══════════════════════════════════════════════════════════════════
# PROGRESSION
# ══════════════════════════════════════════════════════════════════

def load_progress(f):
    if f.exists():
        with open(f, "r", encoding="utf-8") as fp:
            return json.load(fp)
    return {"last_list_page": 0, "processed_urls": [], "total_extracted": 0}


def save_progress(f, progress):
    with open(f, "w", encoding="utf-8") as fp:
        json.dump(progress, fp, ensure_ascii=False, indent=2)


# ══════════════════════════════════════════════════════════════════
# EXTRACTION D'UNE SOUS-CATEGORIE
# ══════════════════════════════════════════════════════════════════

def run_subcategory(url, categorie="", sous_categorie="", max_pages=None, resume=False):
    OUTPUT_DIR.mkdir(exist_ok=True)
    slug = url.rstrip("/").split("/")[-1]

    if not sous_categorie:
        sous_categorie = slug.replace("-", " ").title()

    csv_file      = OUTPUT_DIR / f"{slug}.csv"
    progress_file = OUTPUT_DIR / f"{slug}_progress.json"

    print(f"\n  {'─'*50}")
    print(f"  Sous-cat. : {sous_categorie}")
    print(f"  URL       : {url}")

    soup1   = fetch(url)
    total_r = get_total_results(soup1)
    total_p = get_total_pages(soup1)

    # Auto-detection de la categorie depuis le fil d'Ariane
    if not categorie:
        breadcrumbs = soup1.find_all("a", href=re.compile(r'/annuaire/[^/]+$'))
        if breadcrumbs:
            categorie = breadcrumbs[0].get_text(strip=True)

    if max_pages:
        total_p = min(total_p, max_pages)

    print(f"  Categorie : {categorie}")
    print(f"  Resultats : {total_r:,}  |  Pages : {total_p}")

    if resume:
        progress = load_progress(progress_file)
        print(f"  Reprise depuis page {progress['last_list_page'] + 1} "
              f"({progress['total_extracted']} deja extraites)")
    else:
        progress = {"last_list_page": 0, "processed_urls": [], "total_extracted": 0}

    start_page = progress["last_list_page"] + 1
    processed  = set(progress["processed_urls"])
    total_done = progress["total_extracted"]
    file_mode  = "a" if resume and csv_file.exists() else "w"

    with open(csv_file, file_mode, newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if file_mode == "w":
            writer.writeheader()

        for page_num in range(start_page, total_p + 1):
            page_url = url if page_num == 1 else f"{url}?p={page_num}"
            print(f"\n  Page {page_num:>4}/{total_p}  ({total_done:,} extraites)", flush=True)

            try:
                soup = soup1 if page_num == 1 else fetch(page_url)
                companies = extract_urls_from_list(soup)
                print(f"    -> {len(companies)} fiches trouvees")

                for i, company in enumerate(companies, 1):
                    fiche_url = company["url_fiche"]
                    if fiche_url in processed:
                        continue
                    label = company["nom"][:40]
                    print(f"    [{i:>2}/{len(companies)}] {label:<40}", end="... ", flush=True)
                    try:
                        row = extract_fiche(fiche_url, categorie, sous_categorie)
                        writer.writerow(row)
                        tel = row["telephone1"] or "(pas de tel)"
                        print(f"OK  {tel}")
                    except Exception as e:
                        print(f"ERREUR  {e}")
                        row = {k: "" for k in FIELDNAMES}
                        row.update({"nom": company["nom"], "url_fiche": fiche_url,
                                    "categorie": categorie, "sous_categorie": sous_categorie})
                        writer.writerow(row)
                    processed.add(fiche_url)
                    total_done += 1
                    f.flush()
                    time.sleep(PAUSE_FICHE)

                progress.update({"last_list_page": page_num,
                                  "processed_urls": list(processed),
                                  "total_extracted": total_done})
                save_progress(progress_file, progress)

            except Exception as e:
                print(f"\n  ERREUR page {page_num} : {e}")
                print("  -> Relancez avec --resume pour continuer.")
                break

            if page_num < total_p:
                time.sleep(PAUSE_LISTE)

    print(f"\n  ✓ Termine : {total_done:,} entreprises -> {csv_file}\n")
    return total_done


# ══════════════════════════════════════════════════════════════════
# MODE --all-subs : toutes les sous-categories d'une categorie
# ══════════════════════════════════════════════════════════════════

def run_all_subs(cat_url, max_pages=None, resume=False):
    cat_slug  = cat_url.rstrip("/").split("/")[-1]
    # Chercher dans les categories connues
    cat_label = next((l for l, s in CATEGORIES_PRINCIPALES if s == cat_slug), cat_slug)

    print(f"\n{'='*60}")
    print(f"  Mode --all-subs : {cat_label}")
    print(f"{'='*60}")

    subs = discover_subcategories(cat_label, cat_slug)
    if not subs:
        print("  Aucune sous-categorie trouvee.")
        return

    print(f"  {len(subs)} sous-categories decouvertes :")
    for s in subs:
        print(f"    - {s['label']} ({s['slug']})")

    total = 0
    for i, sub in enumerate(subs, 1):
        print(f"\n[{i}/{len(subs)}]", end=" ")
        total += run_subcategory(
            url=sub["url"],
            categorie=cat_label,
            sous_categorie=sub["label"],
            max_pages=max_pages,
            resume=resume
        )
        time.sleep(PAUSE_LISTE)

    print(f"\n{'='*60}")
    print(f"  ✓ {cat_label} complete : {total:,} entreprises extraites")
    print(f"{'='*60}\n")


# ══════════════════════════════════════════════════════════════════
# MODE --all : toutes les categories
# ══════════════════════════════════════════════════════════════════

def run_all(max_pages=None, resume=False):
    catalogue = load_catalogue()
    if not catalogue:
        print("  Construction du catalogue en cours...")
        catalogue = build_catalogue(with_counts=False)

    grand_total = 0
    for i, cat in enumerate(catalogue, 1):
        print(f"\n{'#'*60}")
        print(f"  [{i}/{len(catalogue)}] {cat['label']}")
        print(f"{'#'*60}")
        for sub in cat["sous_categories"]:
            grand_total += run_subcategory(
                url=sub["url"],
                categorie=cat["label"],
                sous_categorie=sub["label"],
                max_pages=max_pages,
                resume=resume
            )
            time.sleep(PAUSE_LISTE)

    print(f"\n{'='*60}")
    print(f"  ✓ EXTRACTION COMPLETE : {grand_total:,} entreprises")
    print(f"{'='*60}\n")


# ══════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="GoAfrica Online Scraper v6",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples :
  # Construire le catalogue (a faire une fois)
  python scrape_goafrica_v6.py --catalogue

  # Extraire une sous-categorie (1 page de test)
  python scrape_goafrica_v6.py --url https://www.goafricaonline.com/annuaire/agences-de-communication --max-pages 1

  # Extraire toutes les sous-cat d'une categorie
  python scrape_goafrica_v6.py --url https://www.goafricaonline.com/annuaire/sante --all-subs

  # Extraire TOUT GoAfrica
  python scrape_goafrica_v6.py --all
        """
    )

    parser.add_argument("--catalogue",  action="store_true",
                        help="Construire le catalogue (decouverte auto des sous-categories)")
    parser.add_argument("--no-counts",  action="store_true",
                        help="Ne pas compter les entreprises lors du catalogue (plus rapide)")
    parser.add_argument("--url",        type=str,
                        help="URL de la sous-categorie OU categorie (avec --all-subs)")
    parser.add_argument("--all-subs",   action="store_true",
                        help="Extraire toutes les sous-categories de l'URL categorie donnee")
    parser.add_argument("--all",        action="store_true",
                        help="Extraire toutes les categories et sous-categories")
    parser.add_argument("--max-pages",  type=int, default=None,
                        help="Nombre max de pages par sous-categorie")
    parser.add_argument("--resume",     action="store_true",
                        help="Reprendre une extraction interrompue")

    args = parser.parse_args()

    OUTPUT_DIR.mkdir(exist_ok=True)

    if args.catalogue:
        build_catalogue(with_counts=not args.no_counts)

    elif args.all:
        run_all(max_pages=args.max_pages, resume=args.resume)

    elif args.url and args.all_subs:
        run_all_subs(cat_url=args.url, max_pages=args.max_pages, resume=args.resume)

    elif args.url:
        run_subcategory(url=args.url, max_pages=args.max_pages, resume=args.resume)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()