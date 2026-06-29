import os
from dotenv import load_dotenv

# Load local .env file
load_dotenv()

class Config:
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN", "")
    SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN", "")
    SLACK_CHANNEL_ID = os.getenv("SLACK_CHANNEL_ID", "")
    CV_DIR = os.getenv("CV_DIR", "./cvs")
    PORT = int(os.getenv("PORT", "8000"))

    @classmethod
    def is_slack_configured(cls) -> bool:
        return bool(cls.SLACK_BOT_TOKEN and cls.SLACK_APP_TOKEN)

    @classmethod
    def is_gemini_configured(cls) -> bool:
        return bool(cls.GEMINI_API_KEY)
