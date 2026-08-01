import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

DATA_FILENAME = "data.json"


@dataclass(frozen=True)
class Config:
    bot_token: str
    data_file: str


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError(
            "BOT_TOKEN is not set. Put it into a .env file or export it as an environment variable."
        )
    json_dir = os.getenv("JSON_PATH", "/data")
    return Config(
        bot_token=token,
        data_file=os.path.join(json_dir, DATA_FILENAME),
    )
