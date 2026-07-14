import os
import time
import requests
import yaml
import xml.etree.ElementTree as ET
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[1]
SEARCH_CONFIG_PATH = BASE_DIR / "config" / "search_queries.yaml"

NCBI_TOOL = os.getenv("NCBI_TOOL", "car_t_second_brain")
NCBI_EMAIL = os.getenv("NCBI_EMAIL", "")
NCBI_API_KEY = os.getenv("NCBI_API_KEY", "")


def load_search_queries():
    with open(SEARCH_CONFIG_PATH, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data["searches"]


def _build_params(extra: dict):
    params = dict(extra)
    params["tool"] = NCBI_TOOL
    if NCBI_EMAIL:
        params["email"] = NCBI_EMAIL
    if NCBI_API_KEY:
        params["api_key"] = NCBI_API_KEY
    return params


def _request_with_retry(url: str, params: dict, max_retries: int = 5):
    headers = {
        "User-Agent": f"{NCBI_TOOL}/0.1 ({NCBI_EMAIL})" if NCBI_EMAIL else f"{NCBI_TOOL}/0.1"
    }

    backoff = 1.0
    last_exc = None

    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=30)

            if resp.status_code == 429:
                print(f"NCBI rate limit hit (attempt {attempt}/{max_retries}). Sleeping {backoff:.1f}s...")
                time.sleep(backoff)
                backoff *= 2
                continue

            resp.raise_for_status()
            time.sleep(0.5)
            return resp

        except requests.exceptions.RequestException as e:
            last_exc = e
            print(f"Request failed (attempt {attempt}/{max_retries}): {e}")
            time.sleep(backoff)
            backoff *= 2

    raise last_exc


def search_pubmed_pmids(source_name: str, query: str, retmax: int = 20):
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    params = _build_params({
        "db": "pubmed",
        "term": query,
        "retmode": "json",
        "retmax": retmax,
        "sort": "pub_date"
    })

    resp = _request_with_retry(url, params=params)
    data = resp.json()

    ids = data.get("esearchresult", {}).get("idlist", [])

    return [
        {
            "pmid": pmid,
            "source_name": source_name,
            "source_link": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        }
        for pmid in ids
    ]


def _safe_text(elem):
    if elem is None:
        return ""
    return "".join(elem.itertext()).strip()


def fetch_pubmed_details(pmid: str):
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    params = _build_params({
        "db": "pubmed",
        "id": pmid,
        "retmode": "xml"
    })

    resp = _request_with_retry(url, params=params)
    root = ET.fromstring(resp.text)

    article = root.find(".//PubmedArticle")
    if article is None:
        return None

    title_elem = article.find(".//ArticleTitle")
    title = _safe_text(title_elem)

    abstract_parts = []
    for ab in article.findall(".//Abstract/AbstractText"):
        label = ab.attrib.get("Label")
        txt = _safe_text(ab)
        if txt:
            if label:
                abstract_parts.append(f"{label}: {txt}")
            else:
                abstract_parts.append(txt)
    abstract = "\n".join(abstract_parts)

    journal = _safe_text(article.find(".//Journal/Title"))

    year = article.findtext(".//PubDate/Year")
    month = article.findtext(".//PubDate/Month")
    day = article.findtext(".//PubDate/Day")
    medline_date = article.findtext(".//PubDate/MedlineDate")

    if year:
        pub_date = "-".join([x for x in [year, month, day] if x])
    else:
        pub_date = medline_date or ""

    authors = []
    for author in article.findall(".//AuthorList/Author"):
        last = author.findtext("LastName") or ""
        initials = author.findtext("Initials") or ""
        collective = author.findtext("CollectiveName")
        if collective:
            authors.append(collective)
        else:
            name = f"{last} {initials}".strip()
            if name:
                authors.append(name)

    doi = ""
    for aid in article.findall(".//ArticleId"):
        if aid.attrib.get("IdType") == "doi":
            doi = aid.text or ""
            break

    publication_types = []
    for pt in article.findall(".//PublicationTypeList/PublicationType"):
        txt = _safe_text(pt)
        if txt:
            publication_types.append(txt)

    return {
        "pmid": pmid,
        "title": title,
        "abstract": abstract,
        "journal": journal,
        "pub_date": pub_date,
        "authors": authors,
        "doi": doi,
        "publication_types": publication_types,
    }
