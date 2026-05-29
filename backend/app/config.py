from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://vulnradar:vulnradar123@postgres:5432/vulnradar"
    scanner_host: str = "scanner"
    nvd_api_base: str = "https://services.nvd.nist.gov/rest/json/cves/2.0"
    cisa_kev_url: str = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
    environment: str = "development"

    class Config:
        env_file = ".env"

settings = Settings()