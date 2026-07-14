import os
import json
import yaml
from pathlib import Path
from dotenv import load_dotenv
import google.generativeai as genai

BASE_DIR = Path(__file__).resolve().parents[1]
PROFILE_PATH = BASE_DIR / "config" / "user_profile.yaml"

load_dotenv()


def load_user_profile():
    with open(PROFILE_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _clean_json_text(text: str) -> str:
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()


def summarize_paper_with_gemini(paper: dict):
    api_key = os.getenv("GEMINI_API_KEY")
    model_name = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing in .env")

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)

    profile = load_user_profile()
    language = profile.get("language", "en")

    prompt = f"""
You are helping monitor CAR-T and engineered T-cell papers for a biomedical researcher.

User profile:
{json.dumps(profile, ensure_ascii=False, indent=2)}

Paper metadata:
Title: {paper.get("title", "")}
Journal: {paper.get("journal", "")}
Publication date: {paper.get("pub_date", "")}
Authors: {", ".join(paper.get("authors", []))}
Abstract:
{paper.get("abstract", "")}

Instructions:
- Use only the provided metadata and abstract.
- Do not invent details not clearly supported by the abstract.
- Prefer signals consistent with the user profile.
- If the abstract is missing or very limited, say so clearly.
- Write in {language}.
- Be concise but informative.

Return ONLY valid JSON with exactly these keys:
{{
  "summary_text": "...",
  "why_it_matters": "...",
  "modality": "...",
  "target": "...",
  "model_system": "...",
  "study_stage": "...",
  "priority": "High or Medium or Low",
  "limitation": "..."
}}
"""

    response = model.generate_content(
        prompt,
        generation_config={"temperature": 0.2}
    )

    text = _clean_json_text(response.text)
    data = json.loads(text)
    return data
