import os
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")

if not YOUTUBE_API_KEY:
    raise ValueError("YOUTUBE_API_KEY not found in .env")

def get_youtube_client():
    return build(
        "youtube",
        "v3",
        developerKey=YOUTUBE_API_KEY
    )
