import glob
import os

import geopandas as gpd
import pandas as pd


def gather_chunks(prefix: str) -> gpd.GeoDataFrame:
    """
    Если геокодирование было разбито на части, то собирает файлы частей prefix_i_j в один gdf.
    Если геокодирование было выполнено целиком, то возвращает gdf из файла prefix.gpkg.
    """
    pattern_chunks = f"temp_files/{prefix}_*.gpkg"
    chunk_files = sorted(glob.glob(pattern_chunks))
    if chunk_files:
        gdfs = [gpd.read_file(fp, use_arrow=True) for fp in chunk_files]
        return gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True), crs=gdfs[0].crs)

    single_file = f"temp_files/{prefix}.gpkg"
    if os.path.exists(single_file):
        return gpd.read_file(single_file, use_arrow=True)

    raise FileNotFoundError(f"Не найдено ни частей, ни одиночного gpkg для {prefix}")
