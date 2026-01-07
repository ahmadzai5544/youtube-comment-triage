import os
import sys
import pandas as pd
import streamlit as st
from supabase import create_client
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from pathlib import Path
from openai import OpenAI

# --------------------------------------------------
# Make backend importable
# --------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from backend.app.pipeline import run as ingest_comments
from backend.app.classify_comments import run as classify_comments

# --------------------------------------------------
# Load ENV from backend/.env
# --------------------------------------------------
ENV_PATH = ROOT / "backend" / ".env"
load_dotenv(dotenv_path=ENV_PATH)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Supabase credentials not found. Check backend/.env")
    st.stop()

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

openai_client = None
if OPENAI_API_KEY:
    openai_client = OpenAI(api_key=OPENAI_API_KEY)

# --------------------------------------------------
# Constants
# --------------------------------------------------
CATEGORIES = [
    "Testimonials",
    "Questions",
    "Technical",
    "Urgent",
    "Content Ideas",
    "Negative",
    "Compliments",
    "Done",
    "Unreplied",
]

# --------------------------------------------------
# Helper functions
# --------------------------------------------------
def normalize_video_id(s: str) -> str:
    if not s:
        return ""
    s = s.strip()
    if "v=" in s:
        s = s.split("v=", 1)[1]
    if "&" in s:
        s = s.split("&", 1)[0]
    return s.strip()

def get_time_cutoff(label):
    now = datetime.now(timezone.utc)
    if label == "Last 7 days":
        return now - timedelta(days=7)
    if label == "Last 30 days":
        return now - timedelta(days=30)
    if label == "Last 6 months":
        return now - timedelta(days=182)
    if label == "Last 1 year":
        return now - timedelta(days=365)
    if label == "Last 5 years":
        return now - timedelta(days=365 * 5)
    if label == "Last 10 years":
        return now - timedelta(days=365 * 10)
    if label == "Last 20 years":
        return now - timedelta(days=365 * 20)
    return None

def latest_classifications(comment_ids):
    if not comment_ids:
        return {}

    res = supabase.table("classifications") \
        .select("comment_id,categories,created_at") \
        .in_("comment_id", comment_ids) \
        .execute().data

    if not res:
        return {}

    dfc = pd.DataFrame(res)
    dfc["created_at"] = pd.to_datetime(dfc["created_at"], utc=True, errors="coerce")
    dfc = dfc.sort_values("created_at").drop_duplicates("comment_id", keep="last")

    return {r["comment_id"]: r.to_dict() for _, r in dfc.iterrows()}

def build_ui_categories(row, cls_map):
    cats = []

    cls = cls_map.get(row["comment_id"])
    if cls:
        ai_cats = cls.get("categories")
        if isinstance(ai_cats, list):
            cats.extend(ai_cats)

    if bool(row.get("is_unreplied")):
        cats.append("Unreplied")

    if bool(row.get("is_done")):
        cats = ["Done"]

    # de-duplicate
    seen = set()
    final = []
    for c in cats:
        if c not in seen:
            seen.add(c)
            final.append(c)
    return final

def generate_ai_reply(comment_text, categories):
    if not openai_client:
        return "AI reply unavailable (missing API key)."

    system = """
You write short, professional replies to YouTube comments.
Rules:
- Detect the language and reply in the SAME language.
- Be friendly and concise (1–3 sentences).
- Do not mention AI.
"""

    user = f"""
Comment:
{comment_text}

Categories:
{", ".join(categories) if categories else "General"}

Write a helpful reply.
"""

    try:
        resp = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.4,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        return f"Error generating reply: {e}"

# --------------------------------------------------
# Page setup
# --------------------------------------------------
st.set_page_config(page_title="YouTube Comment Triage", layout="wide")
st.title("📊 YouTube Comment Triage Dashboard")

# --------------------------------------------------
# Controls
# --------------------------------------------------
col1, col2, col3 = st.columns([2, 1, 2])

with col1:
    video_input = st.text_input(
        "Video ID or YouTube URL",
        placeholder="Paste video ID or full YouTube URL"
    )

with col2:
    time_range = st.selectbox(
        "Time range",
        [
            "All time",
            "Last 7 days",
            "Last 30 days",
            "Last 6 months",
            "Last 1 year",
            "Last 5 years",
            "Last 10 years",
            "Last 20 years",
        ]
    )

with col3:
    search_query = st.text_input("Search comment text or username")

video_id = normalize_video_id(video_input)

# --------------------------------------------------
# Category filters
# --------------------------------------------------
st.subheader("Filter by category")

category_filters = {}
cols = st.columns(5)
for i, cat in enumerate(CATEGORIES):
    with cols[i % 5]:
        category_filters[cat] = st.checkbox(cat)

# --------------------------------------------------
# Load comments button (ingestion + classification)
# --------------------------------------------------
if st.button("Load comments"):
    if not video_id:
        st.warning("Please enter a YouTube video ID or URL.")
        st.stop()

    with st.spinner("Fetching comments from YouTube..."):
        inserted = ingest_comments(video_id)

    st.success(f"Fetched {inserted} comments.")

    with st.spinner("Classifying comments with AI..."):
        classify_comments(video_id)

    st.success("Comments ingested and classified.")
    st.rerun()

# --------------------------------------------------
# Load data from Supabase
# --------------------------------------------------
if video_id:
    query = supabase.table("comments").select("*").eq("video_id", video_id)

    cutoff = get_time_cutoff(time_range)
    if cutoff:
        query = query.gte("published_at", cutoff.isoformat())

    res = query.order("published_at", desc=True).limit(500).execute()
    comments = res.data or []

    if not comments:
        st.info("No comments loaded yet. Click 'Load comments' first.")
        st.stop()

    df = pd.DataFrame(comments)

    # Total comments (before filters)
    st.markdown(f"### 🧮 Total comments: **{len(df)}**")

    # Search filter
    if search_query:
        q = search_query.lower()
        df = df[
            df["text"].fillna("").str.lower().str.contains(q)
            | df["author"].fillna("").str.lower().str.contains(q)
        ]

    cls_map = latest_classifications(df["comment_id"].tolist())
    df["ui_categories"] = df.apply(lambda r: build_ui_categories(r, cls_map), axis=1)

    selected = [c for c, v in category_filters.items() if v]
    if selected:
        df = df[df["ui_categories"].apply(lambda cats: any(c in cats for c in selected))]

    # 🔑 THIS IS WHERE THE LINE GOES
    st.caption(f"Showing {len(df)} comments after filters")

    # Category overview
    counts = {c: 0 for c in CATEGORIES}
    for cats in df["ui_categories"]:
        for c in cats:
            counts[c] += 1

    st.subheader("Category Overview")
    cols = st.columns(len(CATEGORIES))
    for i, c in enumerate(CATEGORIES):
        cols[i].metric(c, counts[c])

    st.divider()

    # Render comments
    for _, row in df.iterrows():
        left, mid, right = st.columns([1, 8, 3])

        with left:
            if isinstance(row.get("author_profile_image"), str):
                st.image(row["author_profile_image"], width=56)

        with mid:
            st.markdown(f"**{row.get('author','Unknown')}**")
            st.caption(" • ".join(row["ui_categories"]))
            st.write(row.get("text", ""))
            st.caption(f"👍 {row.get('like_count',0)} | {row.get('published_at')}")

        with right:
            url = row.get("comment_url")
            if isinstance(url, str) and url.startswith("http"):
                st.link_button("View on YouTube", url)

            if st.button("Generate reply", key=f"reply_{row['comment_id']}"):
                reply = generate_ai_reply(row.get("text", ""), row["ui_categories"])
                st.text_area("AI reply (copy)", reply, height=100)

            if st.button("Mark as Done", key=f"done_{row['comment_id']}"):
                supabase.table("comments") \
                    .update({"is_done": True}) \
                    .eq("comment_id", row["comment_id"]) \
                    .execute()
                st.success("Marked as done.")
                st.rerun()

        st.divider()
