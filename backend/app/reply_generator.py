import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def generate_reply(comment_text: str, categories: list[str], model: str = "gpt-4o-mini") -> str:
    cat_str = ", ".join(categories) if categories else "General"
    system = "You write concise, friendly, professional replies to YouTube comments."
    user = f"""
Comment:
{comment_text}

Detected categories: {cat_str}

Write a helpful reply in 1-3 sentences. Do not mention AI. Do not be salesy.
"""
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role":"system","content":system},{"role":"user","content":user}],
        temperature=0.4
    )
    return resp.choices[0].message.content.strip()
