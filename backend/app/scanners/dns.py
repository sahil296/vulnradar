from app.scanners.base import BaseScanner
import re

class DNSScanner(BaseScanner):

    async def scan(self) -> dict:
        results = {"scanner": "dns", "target": self.target, "findings": [], "subdomains": [], "raw": ""}

        host = self.target.replace("https://", "").replace("http://", "").split("/")[0]

        dnsrecon_cmd = f"dnsrecon -d {host} -t std 2>/dev/null"
        raw = await self.run_command(dnsrecon_cmd)
        results["raw"] = raw

        if self.mode == "aggressive":
            subfinder_cmd = f"subfinder -d {host} -silent 2>/dev/null"
            sub_raw = await self.run_command(subfinder_cmd)
            results["subdomains"] = [s.strip() for s in sub_raw.splitlines() if s.strip()]

        if "zone transfer" in raw.lower() and "failed" not in raw.lower():
            results["findings"].append({
                "type": "dns_zone_transfer",
                "detail": "DNS Zone Transfer allowed — exposes full DNS records",
                "severity": "HIGH"
            })

        for line in raw.splitlines():
            if "SPF" not in line and "TXT" in line and "v=spf" not in line.lower():
                results["findings"].append({
                    "type": "dns_txt_record",
                    "detail": f"Interesting TXT record: {line.strip()}",
                    "severity": "INFO"
                })

        return results