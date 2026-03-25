import requests
import time
import json
import logging
import os
from dotenv import load_dotenv
from datetime import datetime
from bs4 import BeautifulSoup
from pathlib import Path
import sys
import shutil
import subprocess



# Ensure 'logs' directory exists
log_dir = "logs"
os.makedirs(log_dir, exist_ok=True)

# Format today's date for the log file name
today_date = datetime.now().strftime("%Y-%m-%d")
log_file_path = os.path.join(log_dir, f"{today_date}_python_experian_app.log")

today_date = datetime.now().strftime("%Y-%m-%d")
logging.basicConfig(
    filename=log_file_path,  # File name to write logs to
    level=logging.INFO,  # Minimum log level
    format="%(asctime)s - %(levelname)s - %(message)s",  # Format of log messages
)

load_dotenv()


def open_a_page(driver, url):
    driver.get(url)

def time_logs(seconds=20):
    print(f"Page is loaded wait for {seconds} seconds")
    logging.info(f"Page is loaded wait for {seconds} seconds")
    time.sleep(seconds)

def print_logs(message, data=None):
    if data:
        print(message, data)
        logging.info(message + " ---- %s", data)
    else:
        print(message)
        logging.info(message)

def error_process(userCred, error_message = ""):
    data = {
        "automated_data_id": userCred["automated_data_id"],
        "type": "error_experian_process",
        "error_message": error_message
    }
    print(
        "Final error API Data to be posted:", data
    )
    logging.info("Final error API Data to be posted: %s", json.dumps(data))
    logging.info("error execution and final status is updated: %s", json.dumps(data))

    try:
        url = os.getenv("USER_API") + "?mode=store_transunion_data"
        response = requests.post(url, json=data)

        # Check if the request was successful
        if response.status_code == 200:
            print("Error Data posted successfully!", response.json())
            print("Response from server:", response.json())
            logging.info("Error Data posted successfully! %s", response.json())
            logging.info("Response from server: %s", response.json())
        else:
            print(f"Failed to post data. Status code: {response.status_code}")
            print("Response:", response)
            logging.error(f"Failed to post data. Status code: {response.status_code}")
            logging.error("Response: %s", response)
    except Exception as e:
        print(f"Error process Error while making API request: {e}")
        logging.error(f"Error process Error while making API request: {e}")

def delete_file_and_folder(userCred):
    file_path = f"C:/autohotkey-scripts/Experian/web-pages/{userCred['automated_data_id']}.html"

    if os.path.isfile(file_path):
        os.remove(file_path)
        print_logs("File deleted.", userCred)
    else:
        print_logs("File not found.", userCred)

    folder_path = f"C:/autohotkey-scripts/Experian/web-pages/{userCred['automated_data_id']}_files"

    if os.path.isdir(folder_path):
        shutil.rmtree(folder_path)
        print_logs("Folder and all contents deleted.", userCred)
    else:
        print_logs("Folder not found.", userCred)


    file_path = f"C:/autohotkey-scripts/Experian/web-pages/{userCred['automated_data_id']}-whats-changed.html"
    if os.path.isfile(file_path):
        os.remove(file_path)
        print_logs("Whats changed  File deleted.", userCred)
    else:
        print_logs("Whats changed  File not found.", userCred)

    folder_path = f"C:/autohotkey-scripts/Experian/web-pages/{userCred['automated_data_id']}-whats-changed_files"
    if os.path.isdir(folder_path):
        shutil.rmtree(folder_path)
        print_logs("Whats changed  Folder and all contents deleted.", userCred)
    else:
        print_logs("Whats changed Folder not found.", userCred)


    
    file_path = f"C:/autohotkey-scripts/Experian/web-pages/{userCred['automated_data_id']}-score.txt"
    if os.path.isfile(file_path):
        os.remove(file_path)
        print_logs("Score File deleted.", userCred)
    else:
        print_logs("Score File not found.", userCred)

        
def inprgress_process(userCred, massage = ""):
    data = {
        "automated_data_id": userCred["automated_data_id"],
        "client_id": userCred["client_id"],
        "type": "inprogress_process",
        "message": massage
    }
    print_logs(
        "*** Inprogress API Data to be posted: ****", data
    )
    try:
        url = os.getenv("USER_API") + "?mode=store_experian_data"
        response = requests.post(url, json=data)
        if response.status_code == 200:
            print_logs("inprogress Data posted successfully!", response.json())
        else:
            print_logs(f"inprogress Failed to post data. Status code: ", response)
    except Exception as e:
        print_logs(f"inprogress process Error while making API request:", e)

def get_user_cred():
    try:
        global counter
        api_cred_url = os.getenv("USER_API") + "?mode=get_experian_user&skip=" + str(counter)  # skip

        print_logs(f"Api Called for credential : {api_cred_url}")
        response = requests.get(api_cred_url)
        response.raise_for_status()
        data = response.json()
        counter = data['skip']

        if data["status"] == True:
            print_logs("********** DATA FOUND **********")
            print_logs(f"Response data: {data}")
            if data['username'] == '' or data['password'] == '':
                print_logs("User name and password are empty")
                error_process(data, "User name and password are empty")
                return True
            return data
        else:
            logging.info(f"No data found")
            print("********** NO DATA FOUND **********")
            print(f"Response data: {data}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"Error in get : {e}")
        logging.error(f"Error in get : {e}")
        return False

def personal_information(soup, userCred):

    # Container for personal information
    personal_info = {
        "identification": [],
        "contact_information": [],
        "type": "personal_information",
        "record_id": userCred["client_id"],
    }
    isExecute = True
    
    try:
        print_logs("Page Title:", soup.title.string)
        personal_info_tag = soup.find("app-personal-information")
        # Get Name
        name_tag = personal_info_tag.find("dt", string="Name")
        if name_tag and name_tag.find_next_sibling("dd"):
            personal_info["identification"].append({"Name":  name_tag.find_next_sibling("dd").string.strip()})

        # Get Year of Birth
        yob_tag = personal_info_tag.find("dt", string="Year of birth")
        if yob_tag and yob_tag.find_next_sibling("dd"):
            personal_info["identification"].append({"Date of Birth":yob_tag.find_next_sibling("dd").string.strip()})

        # Get Addresses
        address_blocks = personal_info_tag.find_all("dd", class_="text-break")
        for block in address_blocks:
            full_address = " ".join([span.string.strip() for span in block.find_all("span")])
            if(full_address != ""):
                personal_info["contact_information"].append({"address": full_address})

        print_logs("Personal Information:", personal_info)

    except Exception as e:
        isExecute = False
        print("Error in personal information 0 : ", str(e))
        logging.error("Error in personal information 0: ", str(e))


    if isExecute == True and (len(personal_info["identification"]) > 0 or len(personal_info["contact_information"]) > 0):
        print_logs("Executing personal information")
        try:
            with open("personal_information.json", "w") as json_file:
                json.dump(personal_info, json_file, indent=4)
            url = os.getenv("USER_API") + "?mode=store_experian_data"
            response = requests.post(url, json=personal_info)

            # Check if the request was successful
            if response.status_code == 200:
                print("Personal Information Data posted successfully!", response)
                print("Response from server:", response)
                logging.info("Personal Information Data posted successfully!")
                logging.info("Response from server: %s", response)
                return True
            else:
                print(f"Failed to post data. Status code: {response.status_code}")
                print("Response:", response)
                logging.error("Failed to post data. Status code: %s", response.status_code)
                logging.error("Response: %s", response)
                isExecute = False
        except Exception as e:
            print(f"Personal information Error while making API request : {e}")
            logging.error(f"Personal information Error while making API request : {e}") 

    print_logs("Personal Information Execution Completed", personal_info)
    return False

def inquries(soup, userCred):
    isExecute = True
    data = {
        "record_id": userCred["client_id"],
        "type": "inquiry",
        "hard_inquires": []
    }
    try:
        print_logs("Inqueries execution in process")
        inquiries_header = soup.find("h1", string=lambda text: text and "Inquiries" in text)
        inquiries_div = None
        if inquiries_header:
            next_elem = inquiries_header.find_next_sibling()
            while next_elem and next_elem.name != "div":
                next_elem = next_elem.find_next_sibling()
            inquiries_div = next_elem

        if inquiries_div:
            all_div = inquiries_div.find_all("div", class_="mb-2 flex-width border border-gray-300 rounded-3 ng-star-inserted")
        else:
            print_logs("No <div> found after <h1>Inquiries</h1>")
            isExecute = False
    except Exception as e:
        isExecute = False
        print_logs("Error in inqueries : ", str(e))

    if isExecute == True:
        print_logs("Executing inqueries in loop")
        try:
            for target_div in all_div:
                inserted_tags = target_div.find_all(class_="ng-star-inserted") if target_div else []
                if len(inserted_tags) >= 2:
                    company_name = inserted_tags[0].string.strip()
                    inquiry_date = inserted_tags[1].string.strip()
                    inquiry_date = inquiry_date.replace("Inquired on ", "")
                    
                    data['hard_inquires'].append(({"company": company_name, 'date' : inquiry_date}))
                else:
                    print("Not enough ng-star-inserted elements found.")

        except Exception as e:
            isExecute = False
            print("Error in inqueries 1 : ", str(e))
            logging.error("Error in inqueries 1: ", str(e))

        print_logs('Inqueries data experian',data)
        try:
            with open("inquries.json", "w") as json_file:
                json.dump(data, json_file, indent=4)
            url = os.getenv("USER_API") + "?mode=store_experian_data"
            response = requests.post(url, json=data)
            if response.status_code == 200:
                print_logs("Got response from server", response)
            else:
                print_logs(f"Failed to post data. Status code: ", response)
        except Exception as e:
            print_logs(f"Inqueries Error while making API request : ", e)

    print_logs("Inqueries exection is completed successfully", data)
    if len(data["hard_inquires"]) > 0:
        return True
    return False

def credit_score(soup, userCred):
    
    isExecute = True
    data =  {
            "type": "credit_score",
            "record_id": userCred["client_id"],
            "credit_score": "",
            "credit_usage": ""
    }

    try:
        print_logs("Credit score execution in process")
        credit_score = soup.find("text", class_="d-block score-arc-score-text")
        credit_usage = soup.find("text", class_="highcharts-subtitle")
        data["credit_score"] = credit_score.string.strip()
        data["credit_usage"] = credit_usage.string.strip()
        print_logs("Credit score:", data)
    except Exception as e:
        isExecute = False
        print_logs("Error in credit_score : ", str(e))

    if isExecute == True:
        print_logs("Executing credit_score API calling")
        try:
            with open("credit_score.json", "w") as json_file:
                json.dump(data, json_file, indent=4)
            url = os.getenv("USER_API") + "?mode=store_experian_data"
            response = requests.post(url, json=data)
            if response.status_code == 200:
                print_logs("Whats changes")
                whats_changes(userCred, data["credit_score"])
                print_logs("Got response from server", response)
            else:
                print_logs(f"Failed to post data. Status code: ", response)
        except Exception as e:
            print_logs(f"Credit score Error while making API request : ", e)

    print_logs("Credit score exection is completed successfully", data)
    if len(data["credit_score"]) != "":
        return True
    return False


def collection_page(soup, userCred):
    isExecute = True
    data = {
        "record_id": userCred["client_id"],
        "collection_details": [],
        "type": "collection"
    }

    try:
        print_logs("Collection page execution in process")
        collection_header = soup.find("h1", string=lambda text: text and "Collection accounts" in text)
        collection_div = None
        if collection_header:
            next_elem = collection_header.find_next_sibling()
            while next_elem and next_elem.name != "app-report-accounts":
                next_elem = next_elem.find_next_sibling()
            collection_div = next_elem

        if collection_div:
            app_report_item = collection_div.find("app-report-item")            
            report_data = {}
            for detail in app_report_item.find_all("app-report-item-detail"):
                spans = detail.find_all("span", class_="ng-star-inserted")
                # Expecting two spans: label and value
                if len(spans) >= 2:
                    key = spans[0].string.strip().lower().replace(" ", "_")
                    value = spans[1].string.strip()
                    if key == 'account_name':
                        key = 'collection_agency'
                    if key == 'original_creditor':
                        key = 'original_creditor_name'
                    if key == 'date_opened':
                        key = 'date_assigned'
                    if key == 'original_balance':
                        key = 'original_amount_owed'
                    if key == 'balance':
                        key = 'amount'
                    if key == 'status':
                        key = 'comments'
                    if key == 'your_statement':
                        key = 'status'
                        value = '' 
                    report_data[key] = value

            data["collection_details"].append(report_data)
        else:
            print_logs("No <div> found after <h1>Inquiries</h1>")
            isExecute = False
    except Exception as e:
        isExecute = False
        print_logs("Error in inqueries : ", str(e))

    print_logs("Collection page data:", data)
    
    if isExecute == True:
        print_logs("Executing collection_page API calling")
        try:
            with open("collection_page.json", "w") as json_file:
                json.dump(data, json_file, indent=4)
            url = os.getenv("USER_API") + "?mode=store_experian_data"
            response = requests.post(url, json=data)
            if response.status_code == 200:
                print_logs("Got response from server", response)
            else:
                print_logs(f"Failed to post data. Status code: ", response)
        except Exception as e:
            print_logs(f"Collection page Error while making API request : ", e)

    print_logs("Collection page exection is completed successfully", data)
    if len(data["collection_details"]) > 0:
        return True
    return False

def accounts(soup, userCred):
    isExecute = True
    data = {
        "record_id": userCred["client_id"],
        "type": "accounts",
        "open_accounts": [],
        "closed_accounts": []
    }
    try:
        print_logs("Open accounts page execution in process")
        collection_header = soup.find("h1", string=lambda text: text and "Open accounts" in text)
        account_div = None
        if collection_header:
            next_elem = collection_header.find_next_sibling()
            while next_elem and next_elem.name != "app-report-accounts":
                next_elem = next_elem.find_next_sibling()
            account_div = next_elem

        if account_div:
            for target_div in account_div.find_all("div", class_="mt mb-5 py-3 border border-gray-300 page-break-after"):
                findthestatus = target_div.find("span", class_="ml-1 text-black font-weight-normal ng-star-inserted").string.strip()
                app_report_item = target_div.find("app-report-item")            
                report_data = {}
                for detail in app_report_item.find_all("app-report-item-detail"):
                    spans = detail.find_all("span", class_="ng-star-inserted")
                    # Expecting two spans: label and value
                    if len(spans) >= 2:
                        key = spans[0].string.strip().lower().replace(" ", "_")
                        value = spans[1].string.strip()
                        if key == 'original_creditor':
                            key = 'original_creditor_name'
                        if key == 'status':
                            key = 'account_status'
                        if key == 'date_assigned':
                            key = 'date_opened'
                        if key == 'original_amount_owed':
                            key = 'balance'
                        if key == 'highest_balance':
                            key = 'high_credit' 
                        report_data[key] = value

                if "account_status" in report_data:
                    report_data['checked_late_payment'] = findthestatus
                data["open_accounts"].append(report_data)

            for target_div in account_div.find_all("div", class_="mt mb-5 py-3 border border-gray-300"):
                findthestatus = target_div.find("span", class_="ml-1 text-black font-weight-normal ng-star-inserted").string.strip()
                app_report_item = target_div.find("app-report-item")            
                report_data = {}
                for detail in app_report_item.find_all("app-report-item-detail"):
                    spans = detail.find_all("span", class_="ng-star-inserted")
                    # Expecting two spans: label and value
                    if len(spans) >= 2:
                        key = spans[0].string.strip().lower().replace(" ", "_")
                        value = spans[1].string.strip()
                        if key == 'original_creditor':
                            key = 'original_creditor_name'
                        if key == 'status':
                            key = 'account_status'
                        if key == 'date_assigned':
                            key = 'date_opened'
                        if key == 'original_amount_owed':
                            key = 'balance'
                        if key == 'highest_balance':
                            key = 'high_credit' 
                        report_data[key] = value
                
                if "account_status" in report_data:
                    report_data['checked_late_payment'] = findthestatus
                data["open_accounts"].append(report_data)

    except Exception as e:
        isExecute = False
        print_logs("Error in accounts : ", str(e))

    
    try:
        print_logs("Closed accounts page execution in process")
        collection_header = soup.find("h1", string=lambda text: text and "Closed accounts" in text)
        account_div = None
        if collection_header:
            next_elem = collection_header.find_next_sibling()
            while next_elem and next_elem.name != "app-report-accounts":
                next_elem = next_elem.find_next_sibling()
            account_div = next_elem

        if account_div:
            for i,target_div in enumerate(account_div.find_all("div", class_="mt mb-5 py-3 border border-gray-300 page-break-after")):
                print_logs(f"Processing account {i}")
                findthestatus = target_div.find("span", class_="ml-1 text-black font-weight-normal ng-star-inserted").string.strip()
                app_report_item = target_div.find("app-report-item")            
                report_data = {}
                for detail in app_report_item.find_all("app-report-item-detail"):
                    spans = detail.find_all("span", class_="ng-star-inserted")
                    # Expecting two spans: label and value
                    if len(spans) >= 2:
                        key = spans[0].string.strip().lower().replace(" ", "_")
                        value = spans[1].string.strip()
                        if key == 'original_creditor':
                            key = 'original_creditor_name'
                        if key == 'status':
                            key = 'account_status'
                        if key == 'date_assigned':
                            key = 'date_opened'
                        if key == 'original_amount_owed':
                            key = 'balance'
                        if key == 'highest_balance':
                            key = 'high_credit' 
                        report_data[key] = value

                if "account_status" in report_data:
                    report_data['checked_late_payment'] = findthestatus
                data["closed_accounts"].append(report_data)

            for i,target_div in enumerate(account_div.find_all("div", class_="mt mb-5 py-3 border border-gray-300")):
                print_logs(f"Processing account {i}")
                findthestatus = target_div.find("span", class_="ml-1 text-black font-weight-normal ng-star-inserted").string.strip()
                app_report_item = target_div.find("app-report-item")            
                report_data = {}
                for detail in app_report_item.find_all("app-report-item-detail"):
                    spans = detail.find_all("span", class_="ng-star-inserted")
                    # Expecting two spans: label and value
                    if len(spans) >= 2:
                        key = spans[0].string.strip().lower().replace(" ", "_")
                        value = spans[1].string.strip()
                        if key == 'original_creditor':
                            key = 'original_creditor_name'
                        if key == 'status':
                            key = 'account_status'
                        if key == 'date_assigned':
                            key = 'date_opened'
                        if key == 'original_amount_owed':
                            key = 'balance'
                        if key == 'highest_balance':
                            key = 'high_credit' 
                        report_data[key] = value

                if "account_status" in report_data:
                    report_data['checked_late_payment'] = findthestatus
                data["closed_accounts"].append(report_data)

    except Exception as e:
        isExecute = False
        print_logs("Error in accounts : ", str(e))


    print_logs("Accounts data:", data)
    
    if isExecute == True:
        print_logs("Executing accounts API calling")
        try:
            with open("accounts.json", "w") as json_file:
                json.dump(data, json_file, indent=4)
            url = os.getenv("USER_API") + "?mode=store_experian_data"
            response = requests.post(url, json=data)
            if response.status_code == 200:
                print_logs("Got response from server", response)
            else:
                print_logs(f"Failed to post data. Status code: ", response)
        except Exception as e:
            print_logs(f"Accounts Error while making API request : ", e)

    print_logs("Accounts exection is completed successfully", data)

    if len(data["open_accounts"]) > 0 or len(data["closed_accounts"]) > 0:
        ("Data to be posted:", data)
        logging.info("Data to be posted: %s", json.dumps(data))
        url = os.getenv("USER_API") + "?mode=store_experian_data"
        response = requests.post(url, json=data)

        # Check if the request was successful
        if response.status_code == 200:
            print("Data posted successfully!")
            print(
                "Response from server:", response
            )  # Assuming the response is in JSON
            logging.info("Data posted successfully!")
            logging.info(
                "Response from server: %s", response
            )
            return True
        else:
                print(f"Failed to post data. Status code: {response.status_code}")
                print("Response:", response)
                logging.error(
                    "Failed to post data. Status code: %s", response.status_code
                )
                logging.error("Response: %s", response)

    return False





def whats_changes(userCred, credit_score = 0):
    
    print_logs("Whats changes", userCred)
    file_path = f"C:/autohotkey-scripts/Experian/web-pages/{userCred['automated_data_id']}-whats-changed.html"
    file_path_exists = Path(file_path)

    if file_path_exists.exists():
        print_logs(f"File exists - Whats changed", userCred)

        with open(file_path, "r", encoding="utf-8") as file:
                html_content = file.read()

        soup = BeautifulSoup(html_content, "html.parser")
        
        results = []
        # Find all atlas-credit-accordion-row tags
        rows = soup.find_all('atlas-credit-accordion-row')
        
        for row in rows:
            # Extract the visible shadow DOM content from <template> if it exists
            template = row.find('template')
            template_soup = BeautifulSoup(template.decode_contents(), 'html.parser') if template else None
            
            heading_text = ''
            if template_soup:
                heading_div = template_soup.select_one('.heading-subheading-container .header')
                if heading_div:
                    heading_text = heading_div.string.strip()

            print_logs("heading_text:", heading_text)
            description_div = row.select_one('.accordion-description')
            print_logs("description_div:", description_div)
            description_text = description_div.string.strip() if description_div else ''

            results.append({
                'comment1': heading_text,
                'comment2': description_text
            })

        scre_txt = '0'
        file_path = f"C:/autohotkey-scripts/Experian/web-pages/{userCred['automated_data_id']}-score.txt"
        if os.path.isfile(file_path):
            print_logs("Score File found In progess.")
            with open(f"C:/autohotkey-scripts/Experian/web-pages/{userCred['automated_data_id']}-score.txt", 'r') as f:
                scre_txt = f.read()
        else:
            print_logs("Score File not found In progess.", userCred)

        print_logs(scre_txt)
        data = {
                "automated_data_id": userCred["automated_data_id"],
                "record_id": userCred["client_id"],
                "type": "whats_change",
                "data": results,
                "credit_score": credit_score,
                "score": scre_txt
            }
        print_logs("Final API Data to be posted:", data)
        try:
            url = os.getenv("USER_API") + "?mode=store_experian_data"
            response = requests.post(url, json=data)
            if response.status_code == 200:
                print_logs("Data posted successfully!", response.json())
            else:
                print_logs("Response:", response)
        except Exception as e:
            print_logs(f"Start process Error while making API request: {e}")           
    else:
        print_logs("File exists NOT - Whats changed", userCred)



def mainFunc():
    userCred = get_user_cred()
    print_logs(userCred)
    if userCred == False:
        print_logs("No data found", userCred)
        
        # bat_file_path = r"C:\autohotkey-scripts\Experian\checked-running-autohotkey.bat"
        # subprocess.run(["cmd.exe", "/c", bat_file_path])
        sys.exit()
    elif userCred == True:
        mainFunc()
    else:
        file_path = f"C:/autohotkey-scripts/Experian/web-pages/{userCred['automated_data_id']}.html"
        file_path_exists = Path(file_path)

        if file_path_exists.exists():
            print_logs(f"File exists", userCred)
            inprgress_process(userCred)
        else:
            print_logs("File does not exists", userCred)
            mainFunc()

        # Load HTML file
        with open(file_path, "r", encoding="utf-8") as file:
            html_content = file.read()

        # Parse HTML
        soup = BeautifulSoup(html_content, "html.parser")
        credit_score_flag = credit_score(soup, userCred)
        personal_information(soup, userCred)
        inquries_flag = inquries(soup, userCred)
        collection_flag = collection_page(soup, userCred)
        accounts_flag = accounts(soup, userCred)
        
        print_logs("Inquries flag:", inquries_flag)
        print_logs("Credit score flag:", credit_score_flag)
        print_logs("Collection flag:", collection_flag)
        print_logs("Accounts flag:", accounts_flag)
        if inquries_flag == True or credit_score_flag == True or collection_flag == True or accounts_flag == True:
            data = {
                "automated_data_id": userCred["automated_data_id"],
                "type": "complete_process",
            }
            print_logs("Final API Data to be posted:", data)
            try:
                url = os.getenv("USER_API") + "?mode=store_experian_data"
                response = requests.post(url, json=data)
                if response.status_code == 200:
                    print_logs("Data posted successfully!", response.json())
                    delete_file_and_folder(userCred)
                else:
                    print_logs("Response:", response)
            except Exception as e:
                print_logs(f"Start process Error while making API request: {e}")            
    
        mainFunc()

counter = 0
mainFunc()
