from app.scanners.base import BaseScanner
import re

class SSLScanner(BaseScanner):

    async def scan(self) -> dict:
        results = {"scanner": "ssl", "target": self.target, "issues": [], "raw": ""}

        host = self.target.replace("https://", "").replace("http://", "").split("/")[0]
        cmd = f"sslscan --no-colour {host} 2>/dev/null"
        raw = await self.run_command(cmd)
        results["raw"] = raw

        weak_patterns = [
            (r"SSLv2", "CRITICAL", "SSLv2 enabled — severely outdated protocol"),
            (r"SSLv3", "CRITICAL", "SSLv3 enabled — POODLE attack vulnerable"),
            (r"TLSv1\.0", "HIGH", "TLS 1.0 enabled — deprecated, weak"),
            (r"TLSv1\.1", "HIGH", "TLS 1.1 enabled — deprecated"),
            (r"RC4", "HIGH", "RC4 cipher detected — cryptographically broken"),
            (r"DES", "HIGH", "DES cipher detected — 56-bit, breakable"),
            (r"Heartbleed.*vulnerable", "CRITICAL", "Heartbleed vulnerability detected"),
            (r"NULL", "CRITICAL", "NULL cipher — no encryption"),
            (r"EXPORT", "HIGH", "EXPORT grade cipher — intentionally weak"),
        ]

        for pattern, severity, description in weak_patterns:
            if re.search(pattern, raw, re.IGNORECASE):
                results["issues"].append({
                    "type": "ssl_weakness",
                    "detail": description,
                    "severity": severity
                })

        return results