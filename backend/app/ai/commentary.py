async def get_commentary(event: str, data: dict) -> str:
    tool = str(data.get("tool") or "").lower()
    message = str(data.get("message") or "")

    if event == "tool_start":
        source = tool or message.lower()
        if "nmap" in source or "network" in source:
            return "Starting network reconnaissance with nmap. Probing for open ports and service versions..."
        if "nikto" in source or "web" in source:
            return "Launching web vulnerability scanner. Checking common web server exposures and misconfigurations..."
        if "sslscan" in source or "ssl" in source:
            return "Analysing SSL/TLS configuration for weak protocols, ciphers, and certificate issues..."
        if "dnsrecon" in source or "dns" in source:
            return "Performing DNS reconnaissance to identify records, subdomains, and zone transfer exposure..."
        return f"Starting {tool or 'scanner'} analysis..."

    if event == "port_found":
        return (
            f"Discovered {data.get('service', 'service')} {data.get('version', '')} "
            f"on port {data.get('port', 'unknown')}. Checking CVE database..."
        ).replace("  ", " ").strip()

    if event == "cve_found":
        cve = data.get("cve", "CVE")
        cvss = float(data.get("cvss") or 0)
        if cvss >= 9:
            return f"CRITICAL: {cve} (CVSS {cvss:g}) detected. Actively checking exploit status..."
        if cvss >= 7:
            return f"HIGH severity {cve} (CVSS {cvss:g}) found..."
        return f"Found {cve} (CVSS {cvss:g})..."

    if event == "agent_start":
        return "AI agent analysing findings and cross-referencing threat intelligence..."

    if event == "complete":
        return (
            f"Scan complete. {data.get('findings_count', 0)} vulnerabilities found. "
            f"Overall risk: {data.get('overall_risk', 'UNKNOWN')}"
        )

    if event == "error":
        return f"Scanner encountered an issue: {message or data.get('error', 'Unknown error')}"

    return message or "Processing..."
