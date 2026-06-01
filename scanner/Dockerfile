FROM kalilinux/kali-rolling

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    nmap masscan nikto sqlmap gobuster \
    sslscan dnsrecon dnsenum \
    whatweb wafw00f curl wget python3 \
    dirb wordlists docker.io \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

RUN gunzip /usr/share/wordlists/dirb/common.txt.gz 2>/dev/null || true

CMD ["tail", "-f", "/dev/null"]
