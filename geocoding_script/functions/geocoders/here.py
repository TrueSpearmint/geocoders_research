import sys

import geopandas as gpd
import pandas as pd
import requests
from geopy.extra.rate_limiter import RateLimiter
from geopy.geocoders import HereV7
from shapely.geometry import Point
from tqdm import tqdm


def test_here(test_address: str, here_key: str):
    """
    Тестирует доступность геокодера Here.

    Args:
        test_address: Тестовый адрес для проверки
        here_key: API ключ для Here
    Raises:
        SystemExit: Если геокодер недоступен или вернул ошибку
    """
    try:
        response = requests.get(
            f"https://geocode.search.hereapi.com/v1/geocode?q={test_address}&limit=1&apikey={here_key}",
            timeout=10,
        )
        if response.status_code != 200:
            print(
                f"Во время тестового запроса Here вернул ошибку {response.status_code}: {response.text}"
            )
            sys.exit(1)
        print("Here прошел проверку успешно")
    except Exception as e:
        print(f"Ошибка при проверке Here: {e}")
        sys.exit(1)


def geocode_by_here(df_here: pd.DataFrame, field_for_geocoding: str, here_key: str):
    """
    Выполняет геокодирование адресов с помощью Here.

    Args:
        df_here: DataFrame с адресами для геокодирования
        field_for_geocoding: Название поля с адресами
        here_key: API ключ для Here

    Returns:
        GeoDataFrame с результатами геокодирования
    """
    geolocator = HereV7(
        apikey=here_key, user_agent="comparing_of_geocoders", timeout=10
    )
    geocode = RateLimiter(
        geolocator.geocode, min_delay_seconds=0.2
    )  # 5 запросов в секунду (https://www.here.com/get-started/pricing/limited-plan-restrictions)

    def here_request(search_address):
        if pd.isna(search_address):
            return None

        return geocode(search_address)

    tqdm.pandas(desc="Here geocoding")
    df_here["loc"] = df_here[field_for_geocoding].progress_apply(here_request)

    def build_address(loc):
        if loc is None:
            return None
        props = loc.raw.get("properties", {})
        parts = [
            props.get("city"),
            props.get("street"),
            props.get("houseNumber"),
        ]
        address = ", ".join([p for p in parts if p])
        return address if address else "No address"

    df_here["here_address"] = df_here["loc"].apply(build_address)
    df_here["geometry"] = df_here["loc"].apply(
        lambda loc: Point(loc.longitude, loc.latitude) if loc else None
    )

    df_here = df_here.drop(columns=["loc"])
    gdf_here = gpd.GeoDataFrame(df_here, geometry="geometry", crs="EPSG:4326")

    return gdf_here
