from pydantic import field_validator
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://vulnradar:vulnradar123@postgres:5432/vulnradar"
    scanner_host: str = "scanner"
    nvd_api_base: str = "https://services.nvd.nist.gov/rest/json/cves/2.0"
    cisa_kev_url: str = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
    environment: str = "development"
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:80"]
    rate_limit_rpm: int = 60
    max_scan_timeout: int = 600
    cve_cache_ttl: int = 3600
    cve_cache_max: int = 1000
    ai_base_url: str = "http://localhost:11434/v1"
    ai_api_key: str = ""
    ai_model: str = "gpt-oss:20b-cloud"
    ai_agent_name: str = "NEXUS Autonomous Agent"
    ai_chat_timeout: int = 30
    ai_analyze_timeout: int = 60
    ai_check_timeout: int = 2
    ai_research_enabled: bool = True
    ai_tor_enabled: bool = True
    tor_socks_proxy: str = "socks5h://127.0.0.1:9050"
    agent_runner_enabled: bool = True
    agent_job_timeout_seconds: int = 180
    agent_max_output_bytes: int = 20000
    agent_allow_tool_install: bool = True
    agent_linux_image: str = "vulnradar-linux-runner:latest"
    agent_python_image: str = "vulnradar-python-runner:latest"
    agent_docker_network: str = "bridge"
    agent_runner_poll_interval: float = 2.0
    file_storage_dir: str = "storage/files"
    file_max_size_bytes: int = 10 * 1024 * 1024
    file_allowed_extensions: list[str] = [
        ".md",
        ".txt",
        ".csv",
        ".json",
        ".xml",
        ".html",
        ".htm",
        ".pdf",
        ".docx",
        ".py",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".java",
        ".go",
        ".rs",
        ".rb",
        ".php",
        ".sh",
        ".yml",
        ".yaml",
        ".toml",
        ".ini",
        ".cfg",
        ".conf",
        ".log",
    ]

    @field_validator("cors_origins", "file_allowed_extensions", mode="before")
    @classmethod
    def parse_csv_list(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
