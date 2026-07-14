import os
from dotenv import load_dotenv

from app.db import init_db, paper_exists, save_paper, summary_exists, save_summary
from app.fetch_pubmed import load_search_queries, search_pubmed_pmids, fetch_pubmed_details
from app.scoring import score_paper

load_dotenv()


def fallback_summary(paper: dict, scoring: dict):
    abstract = (paper.get("abstract") or "").strip()

    if abstract:
        short = abstract[:700]
    else:
        short = "No abstract available."

    return {
        "summary_text": short,
        "why_it_matters": scoring.get("scoring_notes", ""),
        "modality": "",
        "target": "",
        "model_system": "",
        "study_stage": "",
        "priority": scoring.get("priority", "Medium"),
        "limitation": "No AI-generated structured summary yet.",
        "score": scoring.get("score"),
        "scoring_notes": scoring.get("scoring_notes"),
    }


def main():
    init_db()

    max_new = int(os.getenv("MAX_NEW_PAPERS", "3"))
    use_llm = os.getenv("USE_LLM", "false").lower() == "true"
    search_sources = load_search_queries()

    if use_llm:
        from app.summarize_gemini import summarize_paper_with_gemini
    else:
        summarize_paper_with_gemini = None

    new_papers = []
    seen_pmids = set()

    for source in search_sources:
        source_name = source["name"]
        query = source["query"]
        retmax = int(source.get("retmax", 20))

        try:
            items = search_pubmed_pmids(source_name, query, retmax=retmax)
            print(f"Source {source_name}: {len(items)} PMID(s) found")
        except Exception as e:
            print(f"Search failed for source {source_name}: {e}")
            continue

        for item in items:
            pmid = item["pmid"]

            if pmid in seen_pmids:
                continue
            seen_pmids.add(pmid)

            if paper_exists(pmid):
                continue

            try:
                details = fetch_pubmed_details(pmid)
            except Exception as e:
                print(f"Fetch failed for PMID={pmid}: {e}")
                continue

            if not details:
                continue

            details["source_name"] = source_name
            details["source_link"] = item["source_link"]

            save_paper(details)
            new_papers.append(details)

            if len(new_papers) >= max_new:
                break

        if len(new_papers) >= max_new:
            break

    if not new_papers:
        print("No new papers found.")
        return

    print(f"Processing {len(new_papers)} new paper(s)...\n")
    print(f"USE_LLM={use_llm}\n")

    for i, paper in enumerate(new_papers, start=1):
        pmid = paper["pmid"]

        if summary_exists(pmid):
            continue

        try:
            scoring = score_paper(paper)

            if use_llm and summarize_paper_with_gemini is not None:
                summary = summarize_paper_with_gemini(paper)
                summary["score"] = scoring.get("score")
                summary["scoring_notes"] = scoring.get("scoring_notes")
                if not summary.get("priority"):
                    summary["priority"] = scoring.get("priority", "Medium")
            else:
                summary = fallback_summary(paper, scoring)

            save_summary(pmid, summary)

            print("=" * 80)
            print(f"[{i}] {paper['title']}")
            print(f"Journal: {paper['journal']} | PMID: {pmid}")
            print(f"Priority: {summary.get('priority')} | Score: {summary.get('score')}")
            print(f"Summary: {summary.get('summary_text')}")
            print(f"Why it matters: {summary.get('why_it_matters')}")
            print(f"Scoring notes: {summary.get('scoring_notes')}")
            print()

        except Exception as e:
            print(f"Summarization failed for PMID={pmid}: {e}")


if __name__ == "__main__":
    main()
