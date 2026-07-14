import yaml
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
PROFILE_PATH = BASE_DIR / "config" / "user_profile.yaml"


def load_user_profile():
    with open(PROFILE_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _norm(x: str) -> str:
    return (x or "").lower()


def _contains_any(text: str, keywords):
    text = _norm(text)
    return any(_norm(k) in text for k in keywords)


def score_paper(paper: dict):
    profile = load_user_profile()

    title = paper.get("title", "") or ""
    abstract = paper.get("abstract", "") or ""
    journal = paper.get("journal", "") or ""
    authors = paper.get("authors", []) or []
    publication_types = paper.get("publication_types", []) or []

    text = " ".join([
        title,
        abstract,
        journal,
        " ".join(authors),
        " ".join(publication_types),
    ]).lower()

    score = 0
    notes = []

    car_terms = [
        "car-t",
        "car t",
        "car t-cell",
        "car t cell",
        "chimeric antigen receptor",
    ]
    human_t_terms = [
        "human t cell",
        "human t cells",
        "primary human t cell",
        "primary human t cells",
        "patient-derived t cell",
        "patient-derived t cells",
    ]
    tcell_terms = [
        "t cell",
        "t-cell",
        "cd8",
        "cd4",
    ]
    engineered_terms = [
        "engineered t cell",
        "engineered t cells",
        "receptor engineering",
        "cell therapy engineering",
    ]
    crispr_terms = [
        "crispr",
        "gene editing",
        "edited t cell",
        "edited t cells",
    ]
    clinical_terms = [
        "clinical trial",
        "phase i",
        "phase ii",
        "phase 1",
        "phase 2",
        "first-in-human",
    ]
    review_terms = [
        "review",
        "systematic review",
        "meta-analysis",
        "editorial",
        "comment",
        "news",
        "perspective",
    ]

    if abstract.strip():
        score += 2
        notes.append("+ abstract available")
    else:
        score -= 3
        notes.append("- no abstract")

    if _contains_any(text, car_terms):
        score += 5
        notes.append("+ CAR/chimeric antigen receptor relevance")

    if _contains_any(text, human_t_terms):
        score += 4
        notes.append("+ human T-cell relevance")

    if _contains_any(text, tcell_terms):
        score += 2
        notes.append("+ T-cell relevance")

    if _contains_any(text, engineered_terms):
        score += 3
        notes.append("+ engineering/platform relevance")

    if _contains_any(text, crispr_terms):
        score += 2
        notes.append("+ CRISPR/gene editing relevance")

    top_journals = [j.lower() for j in profile.get("top_journals", [])]
    if journal.lower() in top_journals:
        score += 2
        notes.append("+ top journal")

    top_authors = [a.lower() for a in profile.get("top_authors", [])]
    matched_authors = [a for a in authors if a.lower() in top_authors]
    if matched_authors:
        score += 2
        notes.append("+ top author match")

    pubtypes_text = " ".join(publication_types).lower()

    if _contains_any(pubtypes_text, review_terms) or _contains_any(title, review_terms):
        score -= 4
        notes.append("- review/editorial-type article")

    if _contains_any(text, clinical_terms) or "clinical trial" in pubtypes_text:
        score -= 3
        notes.append("- clinical trial deprioritized")

    if not _contains_any(text, car_terms) and not _contains_any(text, human_t_terms):
        score -= 2
        notes.append("- not clearly CAR/human-T-cell focused")

    if score >= 8:
        priority = "High"
    elif score >= 4:
        priority = "Medium"
    else:
        priority = "Low"

    return {
        "score": score,
        "priority": priority,
        "scoring_notes": "; ".join(notes)
    }
