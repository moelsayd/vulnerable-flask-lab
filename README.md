# ☠ Vulnerable Flask Lab - Ultimate Pentesting Playground

> A fully vulnerable Flask-based web app designed for **hands-on penetration testing practice** — offline, fast, and realistic.

---

##  Warning
This project contains **intentionally vulnerable code**. 
DO NOT deploy it on a public server. 
Use only in a **controlled environment** (VM / Docker / Localhost).

---

##  Why This Project?

Most beginners:
- Depend on platforms like HackTheBox / PortSwigger
- Struggle with internet limitations
- Don’t understand how vulnerabilities actually work internally

 This lab solves that:

✔ Works **offline** 
✔ Fully **customizable** 
✔ Real-world vulnerability simulation 
✔ Includes **attack scripts + logs** 

---

##  Included Vulnerabilities

- SQL Injection
- XSS (Reflected / Stored / DOM)
- Command Injection
- Path Traversal
- IDOR
- File Upload (RCE)
- CSRF
- Insecure Deserialization
- Info Disclosure
- Broken Authentication

---

##  Features

-  Built with Flask (easy to modify)
-  Multiple databases (users / shop / flags)
-  Real attack logs (for analysis)
- ⚔ Auto exploitation scripts:
  - `auto_sqli_scanner.py`
  - `auto_xss_finder.py`
-  Recon outputs included (ffuf, gobuster, rustscan)

---

##  Usage

### Option 1: Docker (Recommended)
```bash
docker build -t vulnlab .
docker run -p 5000:5000 vulnlab

### Option 2: Local Run
```bash
pip install -r requirements.txt
python app.py

---

## Use Cases

Practice web pentesting step by step
Learn how vulnerabilities actually work internally
Build your own exploits
Test automation scripts
Train for CTFs & bug bounty

---

## Bonus

Inside /uploads you’ll find a sample web shell:

shell.php
Try to reach it through the upload vulnerability 


---

## Contribute

Pull requests are welcome.
If you can break it harder — you’re invited

---

## Author
𝑺𝒉𝒊𝒏𝒊𝒈𝒂𝒎𝒊-𝖕𝖝3
Cybersecurity Student | Pentester in progress

---

## Support
If this helped you:
Star the repo
Share it
Break it 
