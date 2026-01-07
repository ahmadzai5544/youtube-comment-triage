from .youtube_client import get_youtube_client

def fetch_comments(video_id, max_results=50):
    youtube = get_youtube_client()

    request = youtube.commentThreads().list(
        part="snippet",
        videoId=video_id,
        maxResults=max_results,
        textFormat="plainText"
    )

    response = request.execute()

    comments = []

    for item in response.get("items", []):
        snippet = item["snippet"]["topLevelComment"]["snippet"]

        comments.append({
            "comment_id": item["snippet"]["topLevelComment"]["id"],
            "video_id": video_id,
            "author": snippet.get("authorDisplayName"),
            "text": snippet.get("textDisplay"),
            "like_count": snippet.get("likeCount", 0),
            "reply_count": item["snippet"].get("totalReplyCount", 0),
            "published_at": snippet.get("publishedAt")
        })

    return comments
