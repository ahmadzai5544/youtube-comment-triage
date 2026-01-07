from .db import supabase
from .classifier import classify_comment
  # requires classifier.py from earlier step

def fetch_comments_for_video(video_id: str, limit: int = 200):
    res = supabase.table("comments") \
        .select("comment_id,text") \
        .eq("video_id", video_id) \
        .limit(limit) \
        .execute()
    return res.data or []

def already_classified(comment_id: str) -> bool:
    res = supabase.table("classifications") \
        .select("id") \
        .eq("comment_id", comment_id) \
        .order("created_at", desc=True) \
        .limit(1) \
        .execute()
    return bool(res.data)

def save_classification(comment_id: str, result: dict):
    supabase.table("classifications").insert({
        "comment_id": comment_id,
        "model_name": result["model_name"],
        "prompt_version": result["prompt_version"],
        "categories": result["categories"],
        "sentiment": result["sentiment"],
        "is_urgent": result["is_urgent"],
        "confidence": result["confidence"],
    }).execute()

def run(video_id: str, limit: int = 200):
    rows = fetch_comments_for_video(video_id, limit=limit)

    if not rows:
        print("No comments found in DB for this video. Run the pipeline first.")
        return

    classified = 0
    skipped = 0

    for r in rows:
        cid = r["comment_id"]
        text = r.get("text") or ""

        if already_classified(cid):
            skipped += 1
            continue

        result = classify_comment(text)
        save_classification(cid, result)
        classified += 1

    print(f"Classified: {classified}, skipped: {skipped}")

if __name__ == "__main__":
    # Set the same video ID you ingested
    run("FwOTs4UxQS4", limit=200)
