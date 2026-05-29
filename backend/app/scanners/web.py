import re
from app.scanners.base import BaseScanner

class WebScanner(BaseScanner):

    async def scan(self) -> dict:
        results = {"scanner": "web", "target": self.target, "findings": [], "raw": ""}

        target = self.target if self.target.startswith("http") else f"http://{self.target}"

        if self.mode == "safe":
            cmd = f"nikto -h {target} -maxtime 60s -Format txt 2>/dev/null"
        else:
            nikto_cmd = f"nikto -h {target} -maxtime 120s -Format txt 2>/dev/null"
            gobuster_cmd = f"gobuster dir -u {target} -w /usr/share/wordlists/dirb/common.txt -q 2>/dev/null"
            raw_nikto = await self.run_command(nikto_cmd)
            raw_gobuster = await self.run_command(gobuster_cmd)
            results["raw"] = raw_nikto + "\n" + raw_gobuster

            for line in raw_gobuster.splitlines():
                if line.startswith("/"):
                    results["findings"].append({"type": "hidden_path", "detail": line.strip(), "severity": "INFO"})

            self._parse_nikto(raw_nikto, results)
            return results

        raw = await self.run_command(cmd)
        results["raw"] = raw
        self._parse_nikto(raw, results)
        return results

    def _parse_nikto(self, raw: str, results: dict):
        for line in raw.splitlines():
            if line.startswith("+ ") and "OSVDB" not in line:
                severity = "HIGH" if any(k in line.lower() for k in ["sql", "xss", "rce", "injection", "traversal"]) else "MEDIUM"
                results["findings"].append({"type": "web_finding", "detail": line.strip(), "severity": severity})