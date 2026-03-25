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

    # 1. This returns a LIST of parent containers

    M=soup.find("div", class_="ecs-next credit-printable-report bg-white")
    # print(M)
    def for_open_closed_accont(header,M):
        print(M)
        print("fdfsdfsd")
        if header=="open":

            main_containers = M.find("div", class_="mt-1 mb-4 border-bottom border-gray-300 page-break-after")
        elif header=="closed":

            main_containers = M.find("div", class_="mb-4 border-bottom border-gray-300 page-break-after")
        sub_sections=list()                                                    
        sub_sections.extend(main_containers.find_all("div", class_="mt mb-5 py-3 border border-gray-300 page-break-after"))
        sub_sections.extend(main_containers.find_all("div", class_="mt mb-5 py-3 border border-gray-300"))
    
        for sub in sub_sections:
            # print(len(sub))
            account_data = {

                    "account_name": "",

                    "account_status": "",

                    "balance": "",

                    "checked_late_payment": "",

                    "date_opened": "",

                    "high_credit": ""

                }

            # print(len(sub.find("span", class_="font-weight-bold report-value text-uppercase text-right ng-star-inserted")))

            #Account Name

            if header=="open":

                account_name=sub.find("span", class_="font-weight-bold report-value text-uppercase text-right ng-star-inserted")
                # if account_name.contents[0].strip()=="NAVY FEDERAL CR UNION":
                # print(account_name.contents[0].strip())
                aa= account_name.contents[0].strip().replace("\n", "")
                ss=aa.split()
                q=""
                for i in ss:
                    q=q+i+" "
                account_name=q.strip()

            elif header=="closed":

                account_name=sub.find("span", class_="font-weight-bold text-uppercase ml-n2 ng-star-inserted")
                aa= account_name.contents[0].strip().replace("\n", "")
                ss=aa.split()
                q=""
                for i in ss:
                    q=q+i+" "
                account_name=q.strip()

            # print(account_name.contents[0])


            #Account Status

            status_label = sub.find("span", string=re.compile(r"Status", re.I))

            account_status = status_label.find_next_sibling("span")
            aa= account_status.contents[0].strip().replace("\n", "")
            ss=aa.split()
            q=""
            for i in ss:
                q=q+i+" "
            account_status=q.strip()

            # # print(account_status.contents[0])

           
            # #Balance

            balance_label = sub.find("span", string=re.compile(r"Balance", re.I))

            balance = balance_label.find_next_sibling("span")
            aa= balance.contents[0].strip().replace("\n", "")
            ss=aa.split()
            q=""
            for i in ss:
                q=q+i+" "
            balance=q.strip()

            # # print(balance.contents[0])


            #checked_late_payment
            target_lates = ["30", "60", "90", "120", "150","180","210","240","270","300","330","360"]
            ds = sub.find_all("span", string=lambda t: t and t.strip() in target_lates)
            c=0
            if ds:
                for g in ds:
                    c=c+1
                    # print(g.contents[0])
            # print(c)
            

            # #date_opened

            date_opened_label = sub.find("span", string=re.compile(r"Date Opened", re.I))
            date_opened = date_opened_label.find_next_sibling("span")
            aa= date_opened.contents[0].strip().replace("\n", "")
            ss=aa.split()
            q=""
            for i in ss:
                q=q+i+" "
            date_opened=q.strip()

            # # print(date_opened.contents[0])


            # #high_credit
            high_credit_label = sub.find("span", string=re.compile(r"Highest balance", re.I))
            if high_credit_label:
                high_credit = high_credit_label.find_next_sibling("span")
                aa= high_credit.contents[0].strip().replace("\n", "")
                ss=aa.split()
                q=""
                for i in ss:
                    q=q+i+" "
                hh=q.strip()
            else:
                hh=""
            
            # # print(high_credit.contents[0])
    

            account_data["account_name"]=account_name

            account_data["account_status"]=account_status

            account_data["balance"]=balance

            account_data["checked_late_payment"]=c

            # account_data["checked_late_payment"]=""

            account_data["date_opened"]=date_opened
           
            account_data["high_credit"]=hh
            


            if header=="open":

                result["open_accounts"].append(account_data)

            elif header=="closed":

                result["closed_accounts"].append(account_data)

    for_open_closed_accont("open",M)
    for_open_closed_accont("closed",M)

    print(result)


def extract_personal_info(html_content, record_id="12316"):
    soup = BeautifulSoup(html_content, 'html.parser')

    result = {
        "type": "personal_information",
        "record_id": record_id,
        "contact_information": [],
        "identification": []
    }

    root = soup.find("app-personal-information")
    # print(root)
    if not root:
        
        return result

    # -----------------------------
    # 1. Extract Name + DOB
    # -----------------------------
    name = ""
    dob = ""

    for dt in root.find_all("dt"):
        # print(dt)
        label = dt.contents[0]
        # print(label)
        label = " ".join(label.split())
        dd = dt.find_next_sibling("dd")
        # print(dd)
        if not dd:
            continue

        value = dd.contents[0]
        
        # print(value)
        if "Name" == label:
            p=value
            w = p.replace("\n", "").strip().split()
            # print(w)
            name = ""
            for i in w:
                name=name+i+" "
            name=name.strip()
            # print(name)

        elif "Year of birth" in label:
            # print(value)
            dob = value

    if name:
        result["identification"].append({"Name": name})

    if dob:
        result["identification"].append({"Date of Birth": dob})

    # -----------------------------
    # 2. Extract Addresses
    # -----------------------------
    for dt in root.find_all("dt"):
        # print(dt.contents[0])
        if "Addresses" == dt.contents[0]:
            address_dds = dt.find_next_siblings("dd")
            # print(address_dds[0])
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
                # print(address_text)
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

    # Find the score using the provided selector
    score_element = soup.find("div", class_="score pr-2 font-weight-bold ng-star-inserted")
    usage=soup.find("text", class_="highcharts-subtitle")
    if score_element:
        result["credit_score"] = score_element.string.strip()
        print(result["credit_score"])
    if usage:
        result["credit_usage"] = usage.string.strip()
        print(result["credit_usage"])
    return result


def extract_inquiries(html_content, record_id="12316"):
    soup = BeautifulSoup(html_content, 'html.parser')

    result = {
        "record_id":record_id,
        "type": "inquiry",
        "hard_inquires": []
    }

    # Find the score using the provided selector
    main_div = soup.find("div", class_="d-flex flex-row flex-wrap mt-3 mb-5 ng-star-inserted")
    sub_main_div=main_div.find_all("div", class_="py-4 px-3")
    for i in sub_main_div:
        dd=i.find("h5", class_="ng-star-inserted").string.strip()
        ss=i.find("p", class_="ng-star-inserted").string.strip()
        date=re.search(r'[A-Za-z]{3,9} \d{1,2}, \d{4}', ss)
        result["hard_inquires"].append({"company": dd, "date": date.group(0)})

    return result



def extract_collection(html_content, record_id="123232"):
    soup = BeautifulSoup(html_content, 'html.parser')

    result = {
        "record_id": record_id,
        "collection_details": [],
        "type": "collection"
    }

    # Find the score using the provided selector
    main_div = soup.find("div", class_="d-flex flex-row flex-wrap mt-3 mb-5 ng-star-inserted")
    sub_main_div=main_div.find_all("div", class_="py-4 px-3")
    for i in sub_main_div:
        dd=i.find("h5", class_="ng-star-inserted").string.strip()
        ss=i.find("p", class_="ng-star-inserted").string.strip()
        date=re.search(r'[A-Za-z]{3,9} \d{1,2}, \d{4}', ss)
        result["collection_accounts"].append({"company": dd, "date": date.group(0)})

    return result


with open('current_report copy.html', 'r', encoding='utf-8') as f:
    s=f.read()
    # print (s)
    json.dumps(extract_accounts(s), indent=2)
    # print("\n\n\n")
    print(json.dumps(extract_personal_info(s), indent=2))
    # print("\n\n\n")
    print(json.dumps(extract_credit_score(s), indent=2))
    # print("\n\n\n")
    print(json.dumps(extract_inquiries(s), indent=2))
    # print("\n\n\n")
    # print(json.dumps(extract_collection(s), indent=2))
