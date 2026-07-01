import sys
import time

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import Point
from tqdm import tqdm


def test_gis2(test_address: str, gis2_key: str):
    """
    Тестирует доступность геокодера 2ГИС.

    Args:
        test_address: Тестовый адрес для проверки
        gis2_key: API ключ для 2ГИС

    Raises:
        SystemExit: Если геокодер недоступен или вернул ошибку
    """
    try:
        response = requests.get(
            url=f"https://catalog-test.map-moscowapp.mos.ru/3.0/items?q={test_address}&locale=ru_RU&key={gis2_key}",
            timeout=10,
        )
        if response.status_code != 200:
            print(
                f"Во время тестового запроса 2ГИС вернул ошибку {response.status_code}: {response.text}"
            )
            sys.exit(1)
        print("2ГИС прошел проверку успешно")
    except Exception as e:
        print(f"Ошибка при проверке 2ГИС: {e}")
        sys.exit(1)


def geocode_by_gis2(
    df_gis2: pd.DataFrame,
    field_for_geocoding: str,
    gis2_key: str,
):
    """
    Выполняет геокодирование адресов с помощью 2ГИС.

    Args:
        df_gis2: DataFrame с адресами для геокодирования
        field_for_geocoding: Название поля с адресами
        gis2_key: API ключ для 2ГИС

    Returns:
        GeoDataFrame с результатами геокодирования
    """

    def gis2_request(search_address):
        if pd.isna(search_address):
            return None, None

        url = f"https://catalog-test.map-moscowapp.mos.ru/3.0/items?q={search_address}&locale=ru_RU&fields=items.point&key={gis2_key}"
        try:
            response = requests.get(url)
            response.raise_for_status()
            response_json = response.json()

            if "result" in response_json and len(response_json["result"]) > 0:
                first_result = response_json["result"]["items"][0]

                address_geocoded = first_result.get("full_name", "No address")

                point = first_result.get("point", {})
                lat = point.get("lat")
                lon = point.get("lon")

                geometry = Point(float(lon), float(lat)) if lat and lon else None

                return address_geocoded, geometry
            else:
                return None, None
        except requests.RequestException as e:
            print(f"Request failed: {e}")
            raise SystemExit

    addresses = []
    geometries = []

    for search_address in tqdm(df_gis2[field_for_geocoding], desc="2ГИС geocoding"):
        geocoded_address, geometry = gis2_request(search_address)
        addresses.append(geocoded_address)
        geometries.append(geometry)

    df_gis2["gis2_address"] = addresses
    df_gis2["geometry"] = geometries

    gdf_gis2 = gpd.GeoDataFrame(df_gis2, geometry="geometry", crs="EPSG:4326")

    return gdf_gis2
