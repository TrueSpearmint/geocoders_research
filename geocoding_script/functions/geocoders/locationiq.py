import sys
import time

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import Point
from tqdm import tqdm


def test_locationiq(test_address: str, locationiq_key: str):
    """
    Тестирует доступность геокодера LocationIQ.

    Args:
        test_address: Тестовый адрес для проверки
        locationiq_key: API ключ для LocationIQ

    Raises:
        SystemExit: Если геокодер недоступен или вернул ошибку
    """
    try:
        response = requests.get(
            f"https://api.locationiq.com/v1/search?q={test_address}&format=json&limit=1&accept-language=ru&countrycodes=ru&addressdetails=1&key={locationiq_key}",
            timeout=10,
        )
        if response.status_code != 200:
            print(
                f"Во время тестового запроса LocationIQ вернул ошибку {response.status_code}: {response.text}"
            )
            sys.exit(1)
        print("LocationIQ прошел проверку успешно")
    except Exception as e:
        print(f"Ошибка при проверке LocationIQ: {e}")
        sys.exit(1)


def geocode_by_locationiq(
    df_locationiq: pd.DataFrame,
    field_for_geocoding: str,
    locationiq_key: str,
):
    """
    Выполняет геокодирование адресов с помощью LocationIQ.

    Args:
        df_locationiq: DataFrame с адресами для геокодирования
        field_for_geocoding: Название поля с адресами
        locationiq_key: API ключ для LocationIQ

    Returns:
        GeoDataFrame с результатами геокодирования
    """

    def locationiq_request(search_address):
        if pd.isna(search_address):
            return None, None

        url = f"https://api.locationiq.com/v1/search?q={search_address}&format=json&limit=1&accept-language=ru&countrycodes=ru&addressdetails=1&key={locationiq_key}"
        try:
            response = requests.get(url)
            response.raise_for_status()
            response_json = response.json()

            if isinstance(response_json, list) and len(response_json) > 0:
                # ЕслиLocationIQ вернул {"error":"Unable to geocode"}
                if isinstance(response_json, dict) and response_json.get("error"):
                    return None, None

                first_result = response_json[0]

                address = first_result.get("address", "")
                city = address.get("city", "")
                road = address.get("road", "")
                house_number = address.get("house_number", "")
                address_geocoded = (
                    f"{city}, {road}, {house_number}"
                    if city or road or house_number
                    else "No address"
                )

                lat = float(first_result.get("lat", None))
                lon = float(first_result.get("lon", None))
                geometry = Point(lon, lat)

                return address_geocoded, geometry
            else:
                return None, None

        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                return None, None
            print(f"Request failed: {e}")
            raise SystemExit

        except requests.RequestException as e:
            print(f"Request failed: {e}")
            raise SystemExit

    addresses = []
    geometries = []

    for search_address in tqdm(
        df_locationiq[field_for_geocoding], desc="LocationIQ geocoding"
    ):
        geocoded_address, geometry = locationiq_request(search_address)
        addresses.append(geocoded_address)
        geometries.append(geometry)
        time.sleep(1)  # один запрос в секунду (https://locationiq.com/pricing)

    df_locationiq["locationiq_address"] = addresses
    df_locationiq["geometry"] = geometries

    gdf_locationiq = gpd.GeoDataFrame(
        df_locationiq, geometry="geometry", crs="EPSG:4326"
    )

    return gdf_locationiq
