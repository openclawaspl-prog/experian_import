from bs4 import BeautifulSoup
import json
import re

def extract_accounts(html_content, record_id="12316"):
    soup = BeautifulSoup(html_content, 'html.parser')
    result = {
        "type": "accounts",
        "record_id": record_id,
        "open_accounts": [],
        "closed_accounts": []
    }

    M = soup.find("div", class_="ecs-next credit-printable-report bg-white")
    if not M:
        return result

    def for_open_closed_accont(header, M):
        if header == "open":
            main_containers = M.find("div", class_="mt-1 mb-4 border-bottom border-gray-300 page-break-after")
        elif header == "closed":
            main_containers = M.find("div", class_="mb-4 border-bottom border-gray-300 page-break-after")
        
        if not main_containers:
            return

        sub_sections = main_containers.find_all("div", class_="mt mb-5 py-3 border border-gray-300 page-break-after")

        for sub in sub_sections:
            # Helper to safely get contents[0] and clean up the extra spaces/newlines
            def get_clean_content(element):
                if element and element.contents:
                    raw = str(element.contents[0])
                    # Replace all newlines/tabs/multiple spaces with a single space
                    return re.sub(r'\s+', ' ', raw).strip()
                return ""

            # Account Name
            if header == "open":
                account_name_el = sub.find("span", class_="font-weight-bold report-value text-uppercase text-right ng-star-inserted")
            else:
                account_name_el = sub.find("span", class_="font-weight-bold text-uppercase ml-n2 ng-star-inserted")

            # Status
            status_label = sub.find("span", string=re.compile(r"Status", re.I))
            account_status = status_label.find_next_sibling("span") if status_label else None

            # Balance
            balance_label = sub.find("span", string=re.compile(r"Balance", re.I))
            balance = balance_label.find_next_sibling("span") if balance_label else None

            # Date Opened
            date_opened_label = sub.find("span", string=re.compile(r"Date Opened", re.I))
            date_opened = date_opened_label.find_next_sibling("span") if date_opened_label else None

            # High Credit (Highest balance)
            high_credit_label = sub.find("span", string=re.compile(r"Highest balance", re.I))
            high_credit = high_credit_label.find_next_sibling("span") if high_credit_label else None

            account_data = {
                "account_name": get_clean_content(account_name_el),
                "account_status": get_clean_content(account_status),
                "balance": get_clean_content(balance),
                "checked_late_payment": "",
                "date_opened": get_clean_content(date_opened),
                "high_credit": get_clean_content(high_credit)
            }

            if header == "open":
                result["open_accounts"].append(account_data)
            elif header == "closed":
                result["closed_accounts"].append(account_data)

    for_open_closed_accont("open", M)
    for_open_closed_accont("closed", M)

    return result # This is necessary for json.dumps to work

with open('qqww.html', 'r', encoding='utf-8') as f:
    # Use print() so you can see the output in the console
    print(json.dumps(extract_accounts(f.read()), indent=2))