from datetime import datetime, timezone
from .fetch_comments import fetch_comments
from .db import supabase



def is_unreplied(reply_count, published_at, hours=24):
    if reply_count and reply_count > 0:
        return False
    if not published_at:
        return False

    published = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
    age_hours = (datetime.now(timezone.utc) - published).total_seconds() / 3600

    return age_hours > hours


def run(video_id: str, max_results: int = 50):
    print("Fetching comments from YouTube...")

    comments = fetch_comments(video_id, max_results=max_results)

    if not comments:
        print("No comments found.")
        return 0

    for c in comments:
        c["is_unreplied"] = is_unreplied(
            c.get("reply_count", 0),
            c.get("published_at")
        )
        supabase.table("comments").upsert(c).execute()

    print(f"Inserted {len(comments)} comments into Supabase successfully.")
    return len(comments)


if __name__ == "__main__":
    run("FwOTs4UxQS4", max_results=50)
