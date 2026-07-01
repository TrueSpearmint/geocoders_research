import glob
import os

import geopandas as gpd
import pandas as pd

from functions.buildings_downloader import buildings_downloader, test_overpass
from functions.gather_chunks import gather_chunks


def compare_points_with_buildings(
    INPUT_TABLE_NAME: str,
    BUILDINGS_DOWNLOAD: bool = True,
    BUILDINGS_PATH: str = "",
    GEOCODERS_TO_USE: list[str] = [],
    REFERENCE_GEOCODER: str = "dadata",
):
    if len(GEOCODERS_TO_USE) <= 1:
        raise ValueError(
            "GEOCODERS_TO_USE содержит менее 2 геокодеров. Сравнение точек со зданиями невозможно"
        )

    if BUILDINGS_DOWNLOAD:
        gpkg_files = glob.glob(os.path.join("temp_files", "*.gpkg"))
        gdf_points = gpd.GeoDataFrame(
            pd.concat(
                (gpd.read_file(fp, use_arrow=True) for fp in gpkg_files),
                ignore_index=True,
            )
        )
        print("Скачиваем здания из OSM...")
        test_overpass()
        gdf_buildings = buildings_downloader(gdf_points)
        gdf_buildings["unique_id_for_comparison"] = gdf_buildings.index
    else:
        if not BUILDINGS_PATH:
            raise ValueError(
                "Не был указан путь к файлу со зданиями, чтобы оценить точность геокодирования"
            )
        gdf_buildings = gpd.read_file(
            BUILDINGS_PATH,
            columns=["geometry"],
            engine="pyogrio",
            use_arrow=True,
        ).to_crs("EPSG:4326")
        gdf_buildings["unique_id_for_comparison"] = gdf_buildings.index

    # Отберём здания, которые пересекаются с результатом каждого геокодера
    all_intersected = []
    buildings_with_reference_points = None
    gdf_reference_not_empty = None
    gdf_reference_empty = None
    for geocoder_name in GEOCODERS_TO_USE:
        prefix = f"{INPUT_TABLE_NAME}_{geocoder_name}"
        gdf = gather_chunks(prefix)

        if geocoder_name != REFERENCE_GEOCODER:
            bwg = gpd.sjoin(gdf_buildings, gdf, how="right", predicate="contains")
            all_intersected.append(bwg)
        else:
            gdf_reference_empty = gdf[gdf.geometry.isna() | gdf.geometry.is_empty]
            gdf_reference_not_empty = gdf[~gdf.index.isin(gdf_reference_empty.index)]
            buildings_with_reference_points = gpd.sjoin(
                gdf_buildings,
                gdf_reference_not_empty,
                how="right",
                predicate="contains",
            )
            all_intersected.append(buildings_with_reference_points)
    all_intersected_buildings = pd.concat(all_intersected, ignore_index=True)

    if (
        buildings_with_reference_points is None
        or gdf_reference_not_empty is None
        or gdf_reference_empty is None
    ):
        raise ValueError(
            f"Эталонный геокодер '{REFERENCE_GEOCODER}' не найден в GEOCODERS_TO_USE"
        )

    ids_with_all_matches = all_intersected_buildings[
        "unique_id_for_comparison"
    ].value_counts()
    ids_to_keep = ids_with_all_matches[
        ids_with_all_matches == len(GEOCODERS_TO_USE)
    ].index

    # Отберём точки из эталонного геокодера, которые совпадают с точками из остальных геокодеров
    gdf_maybe_correct = buildings_with_reference_points[
        buildings_with_reference_points["unique_id_for_comparison"].isin(ids_to_keep)
    ]
    cols_to_keep = gdf_reference_not_empty.columns
    gdf_maybe_correct = gdf_maybe_correct[cols_to_keep]

    # Отберём из них дубликаты, если таковые имеются
    gdf_points_to_check_duplicated_1 = gdf_maybe_correct[
        gdf_maybe_correct.duplicated(subset=["geometry"], keep=False)
    ]

    # Оставшиеся точки можно считать корректно геокодированными
    gdf_fully_correct = gdf_maybe_correct.drop(gdf_points_to_check_duplicated_1.index)
    len_fully_correct = len(gdf_fully_correct)
    print(f"Количество точек, которые геокодировались корректно: {len_fully_correct}")
    gdf_fully_correct.to_file(
        "points_fully_correct.gpkg", driver="GPKG", use_arrow=True
    ) if len_fully_correct > 0 else None

    # Отберём точки из эталонного геокодера, которые не попали в точки из остальных геокодеров
    gdf_points_to_check = gdf_reference_not_empty[
        ~gdf_reference_not_empty.index.isin(gdf_maybe_correct.index)
    ]

    # Отберём из них дубликаты, если таковые имеются
    gdf_points_to_check_duplicated_2 = gdf_points_to_check[
        gdf_points_to_check.duplicated(subset=["geometry"], keep=False)
    ]

    gdf_points_to_check = gdf_points_to_check.drop(
        gdf_points_to_check_duplicated_2.index
    )
    len_gdf_points_to_check = len(gdf_points_to_check)
    print(
        f"Количество точек, которые следует проверить руками (результат эталона не пересёкся с другими результатами): {len_gdf_points_to_check}"
    )
    gdf_points_to_check.to_file(
        "points_to_check.gpkg", driver="GPKG", use_arrow=True
    ) if len_gdf_points_to_check > 0 else None

    # Сохраним точки, которые дублировались
    gdf_points_to_check_duplicated = gpd.GeoDataFrame(
        pd.concat(
            [gdf_points_to_check_duplicated_1, gdf_points_to_check_duplicated_2],
            ignore_index=True,
        ),
    )
    len_gdf_points_to_check_duplicated = len(gdf_points_to_check_duplicated)
    print(
        f"Количество точек, которые следует проверить руками (дубликаты): {len_gdf_points_to_check_duplicated}"
    )
    gdf_points_to_check_duplicated.to_file(
        "points_to_check_duplicated.gpkg", driver="GPKG", use_arrow=True
    ) if len_gdf_points_to_check_duplicated > 0 else None

    # Сохраним точки из эталонного геокодера, которые не сгеокодировались вовсе
    len_gdf_reference_empty = len(gdf_reference_empty)
    print(
        f"Количество точек, которые не сгеокодировались вовсе: {len_gdf_reference_empty}"
    )
    gdf_reference_empty.to_file(
        "points_not_geocoded.gpkg", driver="GPKG"
    ) if len_gdf_reference_empty > 0 else None
