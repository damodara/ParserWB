import pandas as pd


def save_to_excel(
    products_data, characteristics_data, sizes_data, filename="catalog.xlsx"
):
    with pd.ExcelWriter(filename, engine="openpyxl") as writer:
        pd.DataFrame(products_data).to_excel(writer, sheet_name="Товары", index=False)
        pd.DataFrame(characteristics_data).to_excel(
            writer, sheet_name="Характеристики", index=False
        )
        pd.DataFrame(sizes_data).to_excel(
            writer, sheet_name="Размеры_остатки", index=False
        )
    print(f"Сохранено {len(products_data)} товаров в {filename}")
