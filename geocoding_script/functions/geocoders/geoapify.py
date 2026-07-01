import sys
import time

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import Point
from tqdm import tqdm


def test_geoapify(test_address: str, geoapify_key: str):
    """
    Тестирует доступность геокодера Geoapify.

    Args:
        test_address: Тестовый адрес для проверки
        geoapify_key: API ключ для Geoapify

    Raises:
        SystemExit: Если геокодер недоступен или вернул ошибку
    """
    try:
        response = requests.get(
            f"https://api.geoapify.com/v1/geocode/search?text={test_address}&limit=1&format=json&lang=ru&apiKey={geoapify_key}",
            timeout=10,
        )
        if response.status_code != 200:
            print(
                f"Во время тестового запроса Geoapify вернул ошибку {response.status_code}: {response.text}"
            )
            sys.exit(1)
        print("Geoapify прошел проверку успешно")
    except Exception as e:
        print(f"Ошибка при проверке Geoapify: {e}")
        sys.exit(1)


def geocode_by_geoapify(
    df_geoapify: pd.DataFrame,
    field_for_geocoding: str,
    geoapify_key: str,
):
    """
    Выполняет геокодирование адресов с помощью Geoapify.

    Args:
        df_geoapify: DataFrame с адресами для геокодирования
        field_for_geocoding: Название поля с адресами
        geoapify_key: API ключ для Geoapify

    Returns:
        GeoDataFrame с результатами геокодирования
    """

    def geoapify_request(search_address):
        if pd.isna(search_address):
            return None, None
        url = f"https://api.geoapify.com/v1/geocode/search?text={search_address}&limit=1&format=json&lang=ru&apiKey={geoapify_key}"
        try:
            response = requests.get(url)
            response.raise_for_status()
            response_json = response.json()

            if "results" in response_json and len(response_json["results"]) > 0:
                first_result = response_json["results"][0]

                city = first_result.get("city", "")
                street = first_result.get("street", "")
                housenumber = first_result.get("housenumber", "")
                address_geocoded = (
                    f"{city}, {street}, {housenumber}"
                    if city or street or housenumber
                    else "No address"
                )

                lat = float(first_result.get("lat", None))
                lon = float(first_result.get("lon", None))
                geometry = Point(lon, lat)

                return address_geocoded, geometry
            else:
                return None, None

        except requests.RequestException as e:
            print(f"Request failed: {e}")
            raise SystemExit

    addresses = []
    geometries = []

    for search_address in tqdm(
        df_geoapify[field_for_geocoding], desc="Geoapify geocoding"
    ):
        geocoded_address, geometry = geoapify_request(search_address)
        addresses.append(geocoded_address)
        geometries.append(geometry)
        time.sleep(0.2)  # пять запросов в секунду (https://www.geoapify.com/pricing)

    df_geoapify["geoapify_address"] = addresses
    df_geoapify["geometry"] = geometries

    gdf_geoapify = gpd.GeoDataFrame(df_geoapify, geometry="geometry", crs="EPSG:4326")

    return gdf_geoapify
