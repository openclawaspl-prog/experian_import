"""
extractor_server.py  —  run with:  python extractor_server.py
Listens on http://localhost:5555

Endpoints:
  POST /save-html  — receives full HTML from the page (not the extension),
                     saves to C:\\credit\\experian-extension\\temp\\current_report.html
                     Always overwrites. Returns { saved_path, file_size_kb }

  POST /extract    — reads current_report.html from disk, runs all 5 extractors,
                     returns combined JSON. Body: { "record_id": "12316" } (optional)

  GET  /health     — ping
"""

import os
from flask import Flask, request, jsonify
from flask_cors import CORS
from bs4 import BeautifulSoup
import json
import re

app = Flask(__name__)
CORS(app)  # allow requests from Chrome extension page context

# ── File path — always the same file, always overwritten ──
SAVE_DIR  = r"C:\credit\experian-extension\temp"
HTML_FILE = os.path.join(SAVE_DIR, "current_report.html")


# ═══════════════════════════════════════════════════════════
#  EXTRACTION FUNCTIONS  (logic unchanged from original)
# ═══════════════════════════════════════════════════════════

def extract_accounts(html_content, record_id="12316"):
    soup = BeautifulSoup(html_content, 'html.parser')
    result = {
        "type": "accounts",
        "record_id": record_id,
        "open_accounts": [],
        "closed_accounts": []
    }

    M = soup.find("div", class_="ecs-next credit-printable-report bg-white")

    def for_open_closed_accont(header, M):
        if header == "open":
            main_containers = M.find("div", class_="mt-1 mb-4 border-bottom border-gray-300 page-break-after")
        elif header == "closed":
            main_containers = M.find("div", class_="mb-4 border-bottom border-gray-300 page-break-after")

        sub_sections = list()
        sub_sections.extend(main_containers.find_all("div", class_="mt mb-5 py-3 border border-gray-300 page-break-after"))
        sub_sections.extend(main_containers.find_all("div", class_="mt mb-5 py-3 border border-gray-300"))

        for sub in sub_sections:
            account_data = {
                "account_name": "",
                "account_status": "",
                "balance": "",
                "checked_late_payment": "",
                "date_opened": "",
                "high_credit": ""
            }

            # Account Name
            if header == "open":
                account_name = sub.find("span", class_="font-weight-bold report-value text-uppercase text-right ng-star-inserted")
                aa = account_name.contents[0].strip().replace("\n", "")
                ss = aa.split()
                q = ""
                for i in ss:
                    q = q + i + " "
                account_name = q.strip()

            elif header == "closed":
                account_name = sub.find("span", class_="font-weight-bold text-uppercase ml-n2 ng-star-inserted")
                aa = account_name.contents[0].strip().replace("\n", "")
                ss = aa.split()
                q = ""
                for i in ss:
                    q = q + i + " "
                account_name = q.strip()

            # Account Status
            status_label = sub.find("span", string=re.compile(r"Status", re.I))
            account_status = status_label.find_next_sibling("span")
            aa = account_status.contents[0].strip().replace("\n", "")
            ss = aa.split()
            q = ""
            for i in ss:
                q = q + i + " "
            account_status = q.strip()

            # Balance
            balance_label = sub.find("span", string=re.compile(r"Balance", re.I))
            balance = balance_label.find_next_sibling("span")
            aa = balance.contents[0].strip().replace("\n", "")
            ss = aa.split()
            q = ""
            for i in ss:
                q = q + i + " "
            balance = q.strip()

            # checked_late_payment
            target_lates = ["30", "60", "90", "120", "150", "180", "210", "240", "270", "300", "330", "360"]
            ds = sub.find_all("span", string=lambda t: t and t.strip() in target_lates)
            c = 0
            if ds:
                for g in ds:
                    c = c + 1

            # date_opened
            date_opened_label = sub.find("span", string=re.compile(r"Date Opened", re.I))
            date_opened = date_opened_label.find_next_sibling("span")
            aa = date_opened.contents[0].strip().replace("\n", "")
            ss = aa.split()
            q = ""
            for i in ss:
                q = q + i + " "
            date_opened = q.strip()

            # high_credit
            high_credit_label = sub.find("span", string=re.compile(r"Highest balance", re.I))
            if high_credit_label:
                high_credit = high_credit_label.find_next_sibling("span")
                aa = high_credit.contents[0].strip().replace("\n", "")
                ss = aa.split()
                q = ""
                for i in ss:
                    q = q + i + " "
                hh = q.strip()
            else:
                hh = ""

            account_data["account_name"]         = account_name
            account_data["account_status"]        = account_status
            account_data["balance"]               = balance
            account_data["checked_late_payment"]  = c
            account_data["date_opened"]           = date_opened
            account_data["high_credit"]           = hh

            if header == "open":
                result["open_accounts"].append(account_data)
            elif header == "closed":
                result["closed_accounts"].append(account_data)

    for_open_closed_accont("open", M)
    for_open_closed_accont("closed", M)
    return result


def extract_personal_info(html_content, record_id="12316"):
    soup = BeautifulSoup(html_content, 'html.parser')
    result = {
        "type": "personal_information",
        "record_id": record_id,
        "contact_information": [],
        "identification": []
    }

    root = soup.find("app-personal-information")
    if not root:
        return result

    # Name + DOB
    name = ""
    dob  = ""

    for dt in root.find_all("dt"):
        label = dt.contents[0]
        label = " ".join(label.split())
        dd = dt.find_next_sibling("dd")
        if not dd:
            continue
        value = dd.contents[0]

        if "Name" == label:
            p = value
            w = p.replace("\n", "").strip().split()
            name = ""
            for i in w:
                name = name + i + " "
            name = name.strip()

        elif "Year of birth" in label:
            dob = value

    if name:
        result["identification"].append({"Name": name})
    if dob:
        result["identification"].append({"Date of Birth": dob})

    # Addresses
    for dt in root.find_all("dt"):
        if "Addresses" == dt.contents[0]:
            address_dds = dt.find_next_siblings("dd")
            for addr in address_dds:
                parts = []
                for div in addr.contents:
                    if hasattr(div, "contents"):
                        for span in div.contents:
                            if hasattr(span, "string") and span.string:
                                text = span.string.strip()
                                if text:
                                    parts.append(text)
                address_text = " ".join(parts)
                result["contact_information"].append({"Address": address_text})

    return result


def extract_credit_score(html_content, record_id="12316"):
    soup = BeautifulSoup(html_content, 'html.parser')
    result = {
        "type": "credit_score",
        "record_id": record_id,
        "credit_score": "",
        "credit_usage": ""
    }

    score_element = soup.find("div", class_="score pr-2 font-weight-bold ng-star-inserted")
    usage         = soup.find("text", class_="highcharts-subtitle")

    if score_element:
        result["credit_score"] = score_element.string.strip()
    if usage:
        result["credit_usage"] = usage.string.strip()

    return result


def extract_inquiries(html_content, record_id="12316"):
    soup = BeautifulSoup(html_content, 'html.parser')
    result = {
        "record_id": record_id,
        "type": "inquiry",
        "hard_inquires": []
    }

    main_div     = soup.find("div", class_="d-flex flex-row flex-wrap mt-3 mb-5 ng-star-inserted")
    sub_main_div = main_div.find_all("div", class_="py-4 px-3")

    for i in sub_main_div:
        dd   = i.find("h5", class_="ng-star-inserted").string.strip()
        ss   = i.find("p",  class_="ng-star-inserted").string.strip()
        date = re.search(r'[A-Za-z]{3,9} \d{1,2}, \d{4}', ss)
        result["hard_inquires"].append({"company": dd, "date": date.group(0)})

    return result


def extract_collection(html_content, record_id="12316"):
    soup = BeautifulSoup(html_content, 'html.parser')
    result = {
        "record_id": record_id,
        "collection_details": [],
        "type": "collection"
    }

    main_div     = soup.find("div", class_="d-flex flex-row flex-wrap mt-3 mb-5 ng-star-inserted")
    sub_main_div = main_div.find_all("div", class_="py-4 px-3")

    for i in sub_main_div:
        dd   = i.find("h5", class_="ng-star-inserted").string.strip()
        ss   = i.find("p",  class_="ng-star-inserted").string.strip()
        date = re.search(r'[A-Za-z]{3,9} \d{1,2}, \d{4}', ss)
        result["collection_details"].append({"company": dd, "date": date.group(0)})

    return result


# ═══════════════════════════════════════════════════════════
#  ENDPOINT: /save-html
#  Receives the full HTML from the page (posted directly,
#  not through the extension), saves it to disk.
#  Always overwrites current_report.html.
# ═══════════════════════════════════════════════════════════

@app.route("/save-html", methods=["POST"])
def save_html():
    body = request.get_json(force=True)
    html = body.get("html", "")

    if not html:
        return jsonify({"error": "No HTML provided"}), 400

    # Create the folder if it doesn't exist
    os.makedirs(SAVE_DIR, exist_ok=True)

    # Always overwrite — no timestamp, no accumulation
    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(html)

    file_size_kb = round(os.path.getsize(HTML_FILE) / 1024)
    print(f"[save-html] Saved {file_size_kb} KB → {HTML_FILE}")

    return jsonify({
        "saved_path":   HTML_FILE,
        "file_size_kb": file_size_kb
    })


# ═══════════════════════════════════════════════════════════
#  ENDPOINT: /extract
#  Reads current_report.html from disk and runs all 5
#  extractors. Body: { "record_id": "12316" } (optional)
# ═══════════════════════════════════════════════════════════

@app.route("/extract", methods=["POST"])
def extract():
    body      = request.get_json(force=True)
    record_id = body.get("record_id", "12316")

    # Read the saved HTML file
    if not os.path.exists(HTML_FILE):
        return jsonify({"error": f"File not found: {HTML_FILE} — call /save-html first"}), 404

    with open(HTML_FILE, "r", encoding="utf-8") as f:
        html = f.read()

    file_size_kb = round(len(html) / 1024)
    print(f"[extract] Reading {file_size_kb} KB from {HTML_FILE}")

    output = {}
    errors = {}

    extractors = {
        "accounts":             extract_accounts,
        "personal_information": extract_personal_info,
        "credit_score":         extract_credit_score,
        "inquiries":            extract_inquiries,
        # "collection":           extract_collection,
    }

    # Run each extractor independently — one failure won't block the rest
    for key, fn in extractors.items():
        try:
            output[key] = fn(html, record_id)
        except Exception as e:
            errors[key] = str(e)
            output[key] = None
            print(f"[extract] ERROR in {key}: {e}")

    if errors:
        output["_errors"] = errors

    return jsonify(output)


# ═══════════════════════════════════════════════════════════
#  ENDPOINT: /health
# ═══════════════════════════════════════════════════════════

@app.route("/health", methods=["GET"])
def health():
    file_exists  = os.path.exists(HTML_FILE)
    file_size_kb = round(os.path.getsize(HTML_FILE) / 1024) if file_exists else 0
    return jsonify({
        "status":        "ok",
        "html_file":     HTML_FILE,
        "file_exists":   file_exists,
        "file_size_kb":  file_size_kb
    })


# ═══════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("=" * 55)
    print("  Experian Extractor Server")
    print("  Listening on http://localhost:5555")
    print(f"  HTML file:  {HTML_FILE}")
    print("  Press Ctrl+C to stop")
    print("=" * 55)
    app.run(host="127.0.0.1", port=5555, debug=False)