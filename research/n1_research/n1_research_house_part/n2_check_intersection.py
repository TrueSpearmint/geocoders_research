import os

import geopandas as gpd
import pandas as pd
from tqdm import tqdm

ADDRESS_GROUPS = {
    "street_speech": [
        "street_speech_house_osm",
        "street_speech_house_yandex",
        "street_speech_house_gis2",
        "street_speech_house_google",
        "street_speech_house_fias",
        "street_speech_house_here",
    ],
    "street_fias": [
        "street_fias_house_osm",
        "street_fias_house_yandex",
        "street_fias_house_gis2",
        "street_fias_house_google",
        "street_fias_house_fias",
        "street_fias_house_here",
    ],
}

GEOCODERS = [
    "nominatim",
    # "yandex",
    "gis2",
    "google",
    "dadata",
    "here",
]

# Контуры зданий для оценки точности попадания
buildings = gpd.read_file("reference_buildings_house_parts.gpkg").to_crs("EPSG:32637")

# Инициализация результатов
results = {}
for group, variants in ADDRESS_GROUPS.items():
    results[group] = {
        "strict": pd.DataFrame(0, index=GEOCODERS, columns=variants),
        "fuzzy": pd.DataFrame(0, index=GEOCODERS, columns=variants),
        "fuzzy_with_error": pd.DataFrame(0, index=GEOCODERS, columns=variants),
    }
    for key in results[group]:
        results[group][key].index.name = "Геокодер / формат адреса"


# Основной цикл
for file in tqdm(os.listdir("house_geocoded_results"), desc="Processing GPKG"):
    if not file.endswith(".gpkg"):
        continue

    name = file.replace(".gpkg", "")
    variant, geocoder = name.rsplit("_", 1)

    if geocoder not in GEOCODERS:
        continue

    for group, variants in ADDRESS_GROUPS.items():
        if variant not in variants:
            continue

        path = os.path.join("house_geocoded_results", file)
        gdf = gpd.read_file(path).to_crs("EPSG:32637")
        gdf = gdf[gdf.geometry.notna()]

        if gdf.empty:
            continue

        # 1. Чёткое пересечение
        joined_strict = gpd.sjoin(
            gdf[["geometry"]],
            buildings[["geometry"]],
            how="left",
            predicate="intersects",
        )
        strict_count = joined_strict.index_right.notna().sum()

        # 2. Нечёткое пересечение
        gdf_fuzzy = gdf.copy()

        if (geocoder in ["dadata", "google"]) and gdf_fuzzy[variant].str.contains(
            "Космодамианская"
        ).any():
            cosmodem_building = buildings[buildings["osm_id"] == "11326379"]
            gdf_fuzzy.loc[
                gdf_fuzzy[variant].str.contains("Космодамианская"), "geometry"
            ] = gdf_fuzzy.loc[
                gdf_fuzzy[variant].str.contains("Космодамианская")
            ].geometry.snap(cosmodem_building.geometry.iloc[0], tolerance=20)

        joined_fuzzy = gpd.sjoin(
            gdf_fuzzy[["geometry"]],
            buildings[["geometry"]],
            how="left",
            predicate="intersects",
        )
        fuzzy_count = joined_fuzzy.index_right.notna().sum()

        # Запись результатов
        results[group]["strict"].loc[geocoder, variant] = strict_count
        results[group]["fuzzy"].loc[geocoder, variant] = fuzzy_count
        results[group]["fuzzy_with_error"].loc[geocoder, variant] = fuzzy_count


# Учёт прямой погрешности Google и Here
for group, variants in ADDRESS_GROUPS.items():
    for variant in variants:
        if variant.endswith("_house_google"):
            results[group]["fuzzy_with_error"].loc["google", variant] = 9
        if variant.endswith("_house_here"):
            results[group]["fuzzy_with_error"].loc["here", variant] = 9


# Добавление средних
for group in results:
    results[group]["strict"].loc["Среднее \nпри чётком геометрическом пересечении"] = (
        results[group]["strict"].mean(axis=0).round(2)
    )
    results[group]["fuzzy"].loc["Среднее \nпри нечётком геометрическом пересечении"] = (
        results[group]["fuzzy"].mean(axis=0).round(2)
    )
    results[group]["fuzzy_with_error"].loc[
        "Среднее \nс учётом прямой погрешности Google и Here"
    ] = results[group]["fuzzy_with_error"].mean(axis=0).round(2)


# Сохранение в Excel
excel_file = "Выборка_адресов_по_написанию_номера_дома.xlsx"

with pd.ExcelWriter(
    excel_file, mode="a", if_sheet_exists="replace", engine="openpyxl"
) as writer:
    for group in results:
        results[group]["strict"].to_excel(writer, sheet_name=f"{group}_чёткое")
        results[group]["fuzzy"].to_excel(writer, sheet_name=f"{group}_нечёткое")
        results[group]["fuzzy_with_error"].to_excel(
            writer, sheet_name=f"{group}_нечёткое_погрешность"
        )

print("\nГотово! Создано 6 листов с оценкой результатов")
