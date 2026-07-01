import sys

import geopandas as gpd
import pandas as pd
import requests
from geopy.extra.rate_limiter import RateLimiter
from geopy.geocoders import Photon
from shapely.geometry import Point
from tqdm import tqdm


def test_photon(test_address: str):
    """
    Тестирует доступность геокодера Photon.

    Args:
        test_address: Тестовый адрес для проверки

    Raises:
        SystemExit: Если геокодер недоступен или вернул ошибку
    """
    try:
        response = requests.get(
            "https://photon.komoot.io/api/",
            params={
                "q": test_address,
                "limit": 1,
            },
            headers={
                "User-Agent": "",
            },  # без даже пустого User-Agent запрос не проходит
            timeout=10,
        )
        if response.status_code != 200:
            print(
                f"Во время тестового запроса Photon вернул ошибку {response.status_code}: {response.text}"
            )
            sys.exit(1)
        print("Photon прошел проверку успешно")
    except Exception as e:
        print(f"Ошибка при проверке Photon: {e}")
        sys.exit(1)


def geocode_by_photon(df_photon: pd.DataFrame, field_for_geocoding: str):
    """
    Выполняет геокодирование адресов с помощью Photon.

    Args:
        df_photon: DataFrame с адресами для геокодирования
        field_for_geocoding: Название поля с адресами

    Returns:
        GeoDataFrame с результатами геокодирования
    """
    geolocator = Photon(user_agent="comparing_of_geocoders", timeout=10)
    geocode = RateLimiter(
        geolocator.geocode, min_delay_seconds=1
    )  # один запрос в секунду (https://photon.komoot.io)

    def photon_request(search_address):
        if pd.isna(search_address):
            return None

        return geocode(search_address)

    tqdm.pandas(desc="Photon geocoding")
    df_photon["loc"] = df_photon[field_for_geocoding].progress_apply(photon_request)

    def build_address(loc):
        if loc is None:
            return None
        props = loc.raw.get("properties", {})
        parts = [
            props.get("city", ""),
            props.get("street", ""),
            props.get("housenumber", ""),
        ]
        address = ", ".join([p for p in parts if p])
        return address if address else "No address"

    df_photon["photon_address"] = df_photon["loc"].apply(build_address)
    df_photon["geometry"] = df_photon["loc"].apply(
        lambda loc: Point(loc.longitude, loc.latitude) if loc else None
    )

    df_photon = df_photon.drop(columns=["loc"])
    gdf_photon = gpd.GeoDataFrame(df_photon, geometry="geometry", crs="EPSG:4326")

    return gdf_photon
