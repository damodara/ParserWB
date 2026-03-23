import random
import time

import pandas as pd

import api_client
import config
import data_processor
import excel_writer


def main():
    print("Поиск товаров...")
    all_products = []
    offset = 0
    while len(all_products) < config.MAX_ITEMS:
        batch = api_client.search_products(
            config.SEARCH_QUERY, limit=100, offset=offset
        )
        if not batch:
            print("Больше товаров не найдено.")
            break
        all_products.extend(batch)
        offset += len(batch)
        if len(batch) < 100:
            break
    all_products = all_products[: config.MAX_ITEMS]
    print(f"Всего получено товаров: {len(all_products)}")
    if not all_products:
        print("Нет товаров для обработки. Завершение.")
        return

    products_rows = []
    characteristics_rows = []
    sizes_rows = []

    for idx, prod in enumerate(all_products):
        nm_id = prod.get("id")
        if not nm_id:
            print(f"Товар {idx+1} не имеет id, пропускаем.")
            continue
        print(f"Обрабатываем {idx+1}/{len(all_products)} (арт. {nm_id})")

        delay = config.DELAY_BETWEEN_REQUESTS + random.uniform(0, 3)
        print(f"Пауза {delay:.1f} сек...")
        time.sleep(delay)

        parsed = api_client.parse_product_page(nm_id)
        if not parsed:
            print(f"Не удалось получить данные для {nm_id}, пропускаем.")
            continue

        p_row, c_rows, s_rows = data_processor.process_product(prod, parsed)
        products_rows.append(p_row)
        characteristics_rows.extend(c_rows)
        sizes_rows.extend(s_rows)

    excel_writer.save_to_excel(
        products_rows, characteristics_rows, sizes_rows, "full_catalog.xlsx"
    )

    df_products = pd.DataFrame(products_rows)
    if not df_products.empty:
        df_products["Цена"] = pd.to_numeric(df_products["Цена"], errors="coerce")
        filtered = df_products[
            (df_products["Рейтинг"] >= 4.5)
            & (df_products["Цена"] <= 10000)
            & (
                df_products["Страна производителя"]
                .str.lower()
                .str.contains("россия", na=False)
            )
        ]

        if not filtered.empty:
            filtered_articles = filtered["Артикул"].tolist()
            filtered_chars = [
                ch for ch in characteristics_rows if ch["Артикул"] in filtered_articles
            ]
            filtered_sizes = [
                sz for sz in sizes_rows if sz["Артикул"] in filtered_articles
            ]

            with pd.ExcelWriter("filtered_catalog.xlsx", engine="openpyxl") as writer:
                filtered.to_excel(writer, sheet_name="Товары", index=False)
                pd.DataFrame(filtered_chars).to_excel(
                    writer, sheet_name="Характеристики", index=False
                )
                pd.DataFrame(filtered_sizes).to_excel(
                    writer, sheet_name="Размеры_остатки", index=False
                )

            print(
                f"Сохранено {len(filtered)} отфильтрованных товаров в filtered_catalog.xlsx"
            )
        else:
            print("Нет товаров, удовлетворяющих условиям фильтрации.")
    else:
        print("Нет данных для фильтрации.")


if __name__ == "__main__":
    main()
