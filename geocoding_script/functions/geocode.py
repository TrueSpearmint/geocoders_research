import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from functions.geocoders.dadata import geocode_by_dadata, test_dadata
from functions.geocoders.geoapify import geocode_by_geoapify, test_geoapify
from functions.geocoders.gis2 import geocode_by_gis2, test_gis2
from functions.geocoders.here import geocode_by_here, test_here
from functions.geocoders.locationiq import geocode_by_locationiq, test_locationiq
from functions.geocoders.photon import geocode_by_photon, test_photon


def geocode(
    input_table_path: str,
    field_for_formatting: str,
    GEOCODERS_TO_USE: list[str] = [],
    SPLIT_ON_PARTS: bool = True,
    CHUNK_SIZE: int = 100,
    GIS2_KEY: str = "",
    HERE_KEY: str = "",
    DADATA_TOKEN: str = "",
    DADATA_SECRET: str = "",
    GEOAPIFY_KEY: str = "",
    LOCATIONIQ_KEY: str = "",
):
    df = pd.read_excel(f"{input_table_path}")
    input_table_name = Path(input_table_path).stem.replace("_formatted", "")

    if not GEOCODERS_TO_USE:
        raise ValueError("Не передано ни одного геокодера для геокодирования.")

    # Проверяем доступность геокодеров
    print("Проверяем доступность геокодеров...")
    test_address = "Москва, Красная площадь, 1"
    test_funcs = {
        "gis2": lambda: test_gis2(test_address, GIS2_KEY),
        "here": lambda: test_here(test_address, HERE_KEY),
        "dadata": lambda: test_dadata(test_address, DADATA_TOKEN),
        "geoapify": lambda: test_geoapify(test_address, GEOAPIFY_KEY),
        "photon": lambda: test_photon(test_address),
        "locationiq": lambda: test_locationiq(test_address, LOCATIONIQ_KEY),
    }
    for name in GEOCODERS_TO_USE:
        test_funcs[name]()
    print("Все геокодеры прошли успешно проверку\n")

    # Запускаем геокодирование
    print("Запускаем геокодирование...")
    geocode_funcs = {
        "gis2": lambda df: geocode_by_gis2(df, field_for_formatting, GIS2_KEY),
        "here": lambda df: geocode_by_here(df, field_for_formatting, HERE_KEY),
        "dadata": lambda df: geocode_by_dadata(
            df, field_for_formatting, DADATA_TOKEN, DADATA_SECRET
        ),
        "geoapify": lambda df: geocode_by_geoapify(
            df, field_for_formatting, GEOAPIFY_KEY
        ),
        "locationiq": lambda df: geocode_by_locationiq(
            df, field_for_formatting, LOCATIONIQ_KEY
        ),
        "photon": lambda df: geocode_by_photon(df, field_for_formatting),
    }

    # Геокодирование таблицы по частям, если был указан split_on_parts=True
    if SPLIT_ON_PARTS and CHUNK_SIZE < len(df):
        print("Режим: геокодирование таблицы по частям")
        for start in range(0, len(df), CHUNK_SIZE):
            chunk_start = start + 1
            chunk_end = min(start + CHUNK_SIZE, len(df))
            df_chunk = df.iloc[start : start + CHUNK_SIZE]

            print(f"Обрабатываем часть {chunk_start}-{chunk_end}")
            with ThreadPoolExecutor() as executor:
                futures = {}

                for g in GEOCODERS_TO_USE:
                    prefix = f"{input_table_name}_{g}"
                    output_path = f"temp_files/{prefix}_{chunk_start}_{chunk_end}.gpkg"

                    if os.path.exists(output_path):
                        print(
                            f"Часть {chunk_start}-{chunk_end} геокодера {g} уже готова, пропускаем его геокодирование"
                        )
                        continue

                    futures[executor.submit(geocode_funcs[g], df_chunk.copy())] = (
                        g,
                        output_path,
                    )

                for future in futures:
                    g, output_path = futures[future]
                    gdf = future.result()
                    gdf.to_file(output_path, driver="GPKG", use_arrow=True)

        return

    # Геокодирование таблицы целиком, если был указан split_on_parts=False
    print("Режим: геокодирование таблицы целиком")
    tasks = {}
    with ThreadPoolExecutor() as executor:
        for g in GEOCODERS_TO_USE:
            out_file = f"temp_files/{input_table_name}_{g}.gpkg"

            if os.path.exists(out_file):
                print(f"Файл {out_file} уже существует, пропускаем его геокодирование")
                continue

            tasks[executor.submit(geocode_funcs[g], df.copy())] = (g, out_file)

        for future in tasks:
            g, out_file = tasks[future]
            gdf = future.result()
            gdf.to_file(out_file, driver="GPKG", use_arrow=True)

    return
