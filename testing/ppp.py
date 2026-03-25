from bs4 import BeautifulSoup
import json
import re

with open('qqww.html', 'r', encoding='utf-8') as f:
    
    soup = BeautifulSoup(f.read(), 'html.parser')

M = soup.find("div", class_="ecs-next credit-printable-report bg-white")
main_containers = M.find_all("div", class_="mt-1 mb-4 border-bottom border-gray-300 page-break-after")

yoyo=main_containers.find_all("div", class_="d-flex col-12 mt-3 mb-3")
print(yoyo[0])

