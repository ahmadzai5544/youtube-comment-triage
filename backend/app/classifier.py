import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

ALLOWED_CATEGORIES = [
    "Testimonials",
    "Questions",
    "Technical",
    "Urgent",
    "Content Ideas",
    "Negative",
    "Compliments",
    "Done"
]

PROMPT_VERSION = "v1"

SYSTEM = f"""
You are a strict classification engine for YouTube comments.

Return JSON only. No extra text.

Choose zero or more categories from:
{ALLOWED_CATEGORIES}

Rules:
- "Urgent" only if time-sensitive, safety-critical, or strongly pressing.
- "Done" if the user says the issue is resolved, thanks, fixed, etc.
- "Technical" if it contains tools, setup, errors, code, or troubleshooting.
- "Questions" if asking for clarification.
- "Testimonials" if sharing results/success story.
- "Compliments" for praise not necessarily a testimonial.
- "Negative" for complaints/criticism.
- "Content Ideas" for suggested topics.

Output schema:
{{
  "categories": ["Questions"],
  "sentiment": "positive|neutral|negative",
  "is_urgent": true|false,
  "confidence": 0.0
}}
"""

def classify_comment(text: str, model: str = "gpt-4o-mini") -> dict:
    msg = f"Comment:\n{text}"
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": msg}
        ],
        temperature=0
    )
    content = resp.choices[0].message.content.strip()

    # Parse JSON safely
    data = json.loads(content)

    # Basic validation / normalization
    cats = data.get("categories", [])
    cats = [c for c in cats if c in ALLOWED_CATEGORIES]
    data["categories"] = cats
    data["sentiment"] = data.get("sentiment", "neutral")
    data["is_urgent"] = bool(data.get("is_urgent", False))
    try:
        data["confidence"] = float(data.get("confidence", 0.6))
    except Exception:
        data["confidence"] = 0.6

    data["model_name"] = model
    data["prompt_version"] = PROMPT_VERSION
    return data
