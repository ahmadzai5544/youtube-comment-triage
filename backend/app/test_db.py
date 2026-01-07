from db import supabase

data = {
    "comment_id": "test_comment_1",
    "video_id": "test_video",
    "channel_id": "test_channel",
    "author": "system_test",
    "text": "This is a test comment",
    "like_count": 0,
    "reply_count": 0
}

response = supabase.table("comments").upsert(data).execute()
print(response)
