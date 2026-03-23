import json
import random
import re
import time

import requests
from bs4 import BeautifulSoup

import config

session = requests.Session()
session.headers.update(config.HEADERS)


def get_random_user_agent():
    return random.choice(config.USER_AGENTS)


def make_request(url, params=None, retries=5, backoff_factor=2):
    for attempt in range(retries):
        try:
            session.headers.update({"User-Agent": get_random_user_agent()})
            response = session.get(url, params=params, timeout=10)
            if response.status_code in (429, 498):
                wait = backoff_factor * (2**attempt) + random.uniform(0, 1)
                print(f"Ошибка {response.status_code}. Повтор через {wait:.2f} сек...")
                time.sleep(wait)
                continue
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as e:
            if attempt == retries - 1:
                raise
            wait = backoff_factor * (2**attempt) + random.uniform(0, 1)
            print(f"Ошибка {e}. Повтор через {wait:.2f} сек...")
            time.sleep(wait)
    return None


def search_products(query, limit=100, offset=0):
    url = "https://search.wb.ru/exactmatch/ru/common/v4/search"
    params = {
        "ab_testing": "false",
        "appType": "1",
        "curr": "rub",
        "dest": config.DEST,
        "hide_dtype": "10",
        "lang": "ru",
        "locale": "ru",
        "query": query,
        "resultset": "catalog",
        "sort": "popular",
        "spp": "30",
        "suppressSpellcheck": "false",
        "limit": limit,
        "offset": offset,
    }
    print(f"Поисковый запрос: {url}?{params}")
    resp = make_request(url, params)
    if not resp:
        return []
    data = resp.json()
    print(f"Ключи ответа: {list(data.keys())}")
    if "products" in data:
        products = data["products"]
        print(f"Найдено товаров в этом batch: {len(products)}")
        if products:
            print("Пример товара (первые 200 символов):", str(products[0])[:200])
        return products
    else:
        print("Поле 'products' отсутствует в ответе.")
        return []


def parse_product_page(nm_id):
    url = f"https://www.wildberries.ru/catalog/{nm_id}/detail.aspx"
    try:
        resp = make_request(url)
        if not resp:
            return None
        html = resp.text
        soup = BeautifulSoup(html, "lxml")

        script_data = None
        scripts = soup.find_all("script")
        for script in scripts:
            if script.string and "window.wbProduct" in script.string:
                match = re.search(
                    r"window\.wbProduct\s*=\s*(\{.*?\});", script.string, re.DOTALL
                )
                if match:
                    try:
                        script_data = json.loads(match.group(1))
                        break
                    except:
                        pass
        if not script_data:
            for script in scripts:
                if script.string and "window.product" in script.string:
                    match = re.search(
                        r"window\.product\s*=\s*(\{.*?\});", script.string, re.DOTALL
                    )
                    if match:
                        try:
                            script_data = json.loads(match.group(1))
                            break
                        except:
                            pass

        if script_data:
            price = 0
            if "price" in script_data:
                price = script_data["price"].get(
                    "sale", script_data["price"].get("basic", 0)
                )
            elif "priceU" in script_data:
                price = script_data.get("priceU", 0) // 100
            name = script_data.get("name", "")
            description = script_data.get("description", "")
            images = script_data.get("images", [])
            if not images and "photos" in script_data:
                images = [
                    photo.get("url", "") for photo in script_data.get("photos", [])
                ]
            characteristics = script_data.get("params", [])
            supplier_name = ""
            supplier_link = ""
            if "seller" in script_data:
                supplier_name = script_data["seller"].get("name", "")
                supplier_link = script_data["seller"].get("link", "")
            elif "supplier" in script_data:
                supplier_name = script_data["supplier"].get("name", "")
                supplier_link = script_data["supplier"].get("link", "")
            sizes_stocks = []
            if "sizes" in script_data:
                for size in script_data["sizes"]:
                    size_name = size.get("name", "")
                    stock = 0
                    if "stocks" in size:
                        stock = sum(stock.get("qty", 0) for stock in size["stocks"])
                    elif "qty" in size:
                        stock = size["qty"]
                    if size_name:
                        sizes_stocks.append((size_name, stock))
            elif "options" in script_data:
                for opt in script_data["options"]:
                    size_name = opt.get("size", "")
                    stock = opt.get("quantity", 0)
                    if size_name:
                        sizes_stocks.append((size_name, stock))
            total_stock = sum(stock for _, stock in sizes_stocks)
            rating = script_data.get("rating", 0)
            feedbacks = script_data.get("feedbacks", 0)
            country = ""
            for char in characteristics:
                if "name" in char and char["name"].lower() in [
                    "страна производства",
                    "страна производитель",
                    "страна",
                ]:
                    country = char.get("value", "")
                    break
            if not country and "country" in script_data:
                country = script_data["country"]
            return {
                "nm_id": nm_id,
                "name": name,
                "price": price,
                "description": description,
                "images": images,
                "characteristics": characteristics,
                "supplier_name": supplier_name,
                "supplier_link": supplier_link,
                "sizes_stocks": sizes_stocks,
                "total_stock": total_stock,
                "rating": rating,
                "feedbacks": feedbacks,
                "country": country,
                "link": url,
            }
        else:
            print(f"JSON не найден, парсинг fallback")
            return parse_product_page_fallback(nm_id, soup)
    except Exception as e:
        print(f"Ошибка парсинга страницы {nm_id}: {e}")
        return None


def parse_product_page_fallback(nm_id, soup):
    description = ""
    meta_desc = soup.find("meta", {"name": "description"})
    if meta_desc and meta_desc.get("content"):
        description = meta_desc.get("content")
    else:
        desc_div = soup.find("div", class_="product-description__text")
        if desc_div:
            description = desc_div.get_text(strip=True)

    characteristics = []
    params_table = soup.find("div", class_="product-params__table")
    if params_table:
        rows = params_table.find_all("div", class_="product-params__row")
        for row in rows:
            name_elem = row.find("div", class_="product-params__name")
            value_elem = row.find("div", class_="product-params__value")
            if name_elem and value_elem:
                char_name = name_elem.get_text(strip=True).replace(":", "")
                char_value = value_elem.get_text(strip=True)
                characteristics.append({"name": char_name, "value": char_value})
    else:
        param_list = soup.find("ul", class_="product-params-list")
        if param_list:
            items = param_list.find_all("li")
            for item in items:
                spans = item.find_all("span")
                if len(spans) >= 2:
                    char_name = spans[0].get_text(strip=True).replace(":", "")
                    char_value = spans[1].get_text(strip=True)
                    characteristics.append({"name": char_name, "value": char_value})
                else:
                    text = item.get_text(strip=True)
                    if ":" in text:
                        parts = text.split(":", 1)
                        char_name = parts[0].strip()
                        char_value = parts[1].strip()
                        characteristics.append({"name": char_name, "value": char_value})

    images = []
    scripts = soup.find_all("script")
    for script in scripts:
        if script.string and "window.photos" in script.string:
            match = re.search(
                r"window\.photos\s*=\s*(\[.*?\]);", script.string, re.DOTALL
            )
            if match:
                try:
                    photos_data = json.loads(match.group(1))
                    for photo in photos_data:
                        if "url" in photo:
                            images.append(photo["url"])
                    break
                except:
                    pass
    if not images:
        img_elements = soup.select("div.product-page__main-image img")
        for img in img_elements:
            src = img.get("src")
            if src and not src.startswith("data:"):
                images.append(src)

    supplier_name = ""
    supplier_link = ""
    supplier_elem = soup.find("a", class_="seller-info__name")
    if supplier_elem:
        supplier_name = supplier_elem.get_text(strip=True)
        supplier_link = supplier_elem.get("href")
        if supplier_link and not supplier_link.startswith("http"):
            supplier_link = "https://www.wildberries.ru" + supplier_link

    return {
        "nm_id": nm_id,
        "name": "",
        "price": 0,
        "description": description,
        "images": images,
        "characteristics": characteristics,
        "supplier_name": supplier_name,
        "supplier_link": supplier_link,
        "sizes_stocks": [],
        "total_stock": 0,
        "rating": 0,
        "feedbacks": 0,
        "country": "",
        "link": f"https://www.wildberries.ru/catalog/{nm_id}/detail.aspx",
    }
