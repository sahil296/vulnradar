import re
from app.scanners.base import BaseScanner

class NetworkScanner(BaseScanner):

    async def scan(self) -> dict:
        results = {"scanner": "network", "target": self.target, "open_ports": [], "services": [], "raw": ""}

        if self.mode == "safe":
            cmd = f"nmap -sV -sC -T3 --open -oG - {self.target} 2>/dev/null"
        else:
            cmd = f"nmap -sV -sC -A -T4 --open --script vuln -oG - {self.target} 2>/dev/null"

        raw = await self.run_command(cmd)
        results["raw"] = raw

        for line in raw.splitlines():
            port_match = re.findall(r"(\d+)/open/tcp//([^/]+)/([^/]*)/", line)
            for match in port_match:
                port, service, version = match
                results["open_ports"].append(port)
                results["services"].append({
                    "port": port,
                    "service": service.strip(),
                    "version": version.strip()
                })

        return results