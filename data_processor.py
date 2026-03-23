def build_images_string(images_list):
    if not images_list:
        return ""
    full_urls = []
    for img in images_list:
        if img.startswith("http"):
            full_urls.append(img)
        else:
            full_urls.append(f"https://basket-01.wb.ru{img}")
    return ", ".join(full_urls)


def process_product(prod_search, parsed_data):
    nm_id = parsed_data.get("nm_id")
    name = parsed_data.get("name", prod_search.get("name", ""))
    link = parsed_data.get(
        "link", f"https://www.wildberries.ru/catalog/{nm_id}/detail.aspx"
    )
    rating = parsed_data.get("rating", prod_search.get("rating", 0))
    feedbacks = parsed_data.get("feedbacks", prod_search.get("feedbacks", 0))
    price = parsed_data.get("price", 0)
    if not price:
        price = prod_search.get("salePriceU", 0) // 100

    description = parsed_data.get("description", "")
    characteristics = parsed_data.get("characteristics", [])
    supplier_name = parsed_data.get("supplier_name", "")
    supplier_link = parsed_data.get("supplier_link", "")
    images_str = build_images_string(parsed_data.get("images", []))

    sizes_stocks = parsed_data.get("sizes_stocks", [])
    total_stock = parsed_data.get("total_stock", 0)

    product_row = {
        "Артикул": nm_id,
        "Ссылка на товар": link,
        "Название": name,
        "Цена": price,
        "Описание": description,
        "Ссылки на изображения": images_str,
        "Название селлера": supplier_name,
        "Ссылка на селлера": supplier_link,
        "Размеры товара через запятую": ", ".join([s for s, _ in sizes_stocks]),
        "Остатки по товару (число)": total_stock,
        "Рейтинг": rating,
        "Количество отзывов": feedbacks,
        "Страна производителя": parsed_data.get("country", ""),
    }

    characteristics_rows = []
    for char in characteristics:
        char_name = char.get("name", "")
        char_value = char.get("value", "")
        if char_name and char_value:
            characteristics_rows.append(
                {"Артикул": nm_id, "Характеристика": char_name, "Значение": char_value}
            )

    sizes_rows = []
    for size_name, stock_qty in sizes_stocks:
        sizes_rows.append({"Артикул": nm_id, "Размер": size_name, "Остаток": stock_qty})

    return product_row, characteristics_rows, sizes_rows
