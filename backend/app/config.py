import os
from pathlib import Path


def _load_env_file() -> dict:
    values: dict = {}
    for candidate in (Path(__file__).resolve().parent.parent.parent / ".env",):
        if candidate.exists():
            for line in candidate.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    values[k.strip()] = v.strip()
    return values


class Settings:
    def __init__(self) -> None:
        file_values = _load_env_file()

        def get(key: str, default: str) -> str:
            return os.environ.get(key) or file_values.get(key) or default

        self.database_url = get(
            "DATABASE_URL",
            "mysql+pymysql://root:root@127.0.0.1:3306/deepseek_chat?charset=utf8mb4",
        )
        self.deepseek_api_key = get("DEEPSEEK_API_KEY", "")
        self.deepseek_base_url = get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        self.jwt_secret = get("JWT_SECRET", "change-me-in-production")
        self.jwt_algorithm = "HS256"
        self.jwt_expire_minutes = int(get("JWT_EXPIRE_MINUTES", str(60 * 24 * 7)))

    @property
    def mysql_config(self) -> dict:
        url = self.database_url
        if url.startswith("mysql+pymysql://"):
            url = url[len("mysql+pymysql://"):]
        elif url.startswith("mysql://"):
            url = url[len("mysql://"):]
        host_part, _, db_part = url.partition("/")
        credentials, _, host = host_part.partition("@")
        user, _, password = credentials.partition(":")
        hostname, _, port = host.partition(":")
        return {
            "host": hostname or "127.0.0.1",
            "port": int(port or 3306),
            "user": user or "root",
            "password": password,
            "database": db_part.split("?")[0],
            "charset": "utf8mb4",
        }


settings = Settings()
