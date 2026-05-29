from typing import Dict

REMEDIATION_MAP = {
    "SSLv2": "Disable SSLv2 immediately. Configure server to support TLS 1.2+ only.",
    "SSLv3": "Disable SSLv3 to prevent POODLE attacks. Enable TLS 1.2/1.3 only.",
    "TLSv1.0": "Disable TLS 1.0. Use TLS 1.2 minimum, TLS 1.3 preferred.",
    "TLSv1.1": "Disable TLS 1.1. Modern browsers no longer support it.",
    "Heartbleed": "Patch OpenSSL immediately to version 1.0.1g or later. Revoke and reissue all SSL certificates.",
    "RC4": "Remove RC4 cipher suites from server configuration.",
    "zone transfer": "Restrict DNS zone transfers to authorised secondary DNS servers only.",
    "sql": "Use parameterised queries/prepared statements. Never concatenate user input into SQL.",
    "xss": "Implement Content Security Policy headers. Sanitise all user inputs. Use output encoding.",
    "traversal": "Validate and sanitise file path inputs. Use allowlists for permitted paths.",
}

PATCH_URLS = {
    "apache": "https://httpd.apache.org/security/vulnerabilities_24.html",
    "nginx": "https://nginx.org/en/security_advisories.html",
    "openssh": "https://www.openssh.com/security.html",
    "openssl": "https://www.openssl.org/news/vulnerabilities.html",
    "php": "https://www.php.net/security/",
    "wordpress": "https://wordpress.org/news/category/security/",
}

def generate_remediation(cve: Dict, service_name: str = "") -> tuple:
    description = (cve.get("description") or "").lower()
    service_lower = service_name.lower()

    remediation = f"Review and patch {service_name or 'this service'} to the latest stable version."
    for keyword, advice in REMEDIATION_MAP.items():
        if keyword.lower() in description or keyword.lower() in service_lower:
            remediation = advice
            break

    patch_url = None
    for key, url in PATCH_URLS.items():
        if key in service_lower:
            patch_url = url
            break

    if not patch_url and cve.get("cve_id"):
        patch_url = f"https://nvd.nist.gov/vuln/detail/{cve['cve_id']}"

    return remediation, patch_url