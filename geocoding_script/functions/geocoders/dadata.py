import sys

import geopandas as gpd
import httpx
import pandas as pd
from dadata import Dadata
from shapely.geometry import Point
from tqdm import tqdm


def test_dadata(test_address: str, dadata_key: str):
    """
    Тестирует доступность геокодера Dadata.

    Args:
        test_address: Тестовый адрес для проверки
        dadata_key: API ключ для Dadata

    Raises:
        SystemExit: Если геокодер недоступен или вернул ошибку
    """
    start_phrase = "Во время тестового запроса Dadata вернул ошибку"
    if not dadata_key or not dadata_key.strip():
        print(f"{start_phrase}: отсутствует API-ключ")
        sys.exit(1)
    try:
        dadata = Dadata(dadata_key, timeout=30.0)
        result = dadata.suggest("address", test_address)
        if "value" in result[0]:
            print("Dadata прошел проверку успешно")
    except httpx.HTTPStatusError as e:
        status = e.response.status_code
        text = e.response.text
        if status == 403:
            print(
                f"{start_phrase} 403: неверный API-ключ, почта не подтверждена, или исчерпан дневной лимит."
            )
        else:
            print(f"{start_phrase} {status}: {text}")
        sys.exit(1)
    except Exception as e:
        print(f"Ошибка при проверке Dadata: {e}")
        sys.exit(1)


def geocode_by_dadata(
    df_dadata: pd.DataFrame,
    field_for_geocoding: str,
    dadata_key: str,
    dadata_secret: str,
):
    """
    Выполняет геокодирование адресов с помощью Dadata.

    Args:
        df_dadata: DataFrame с адресами для геокодирования
        field_for_geocoding: Название поля с адресами
        dadata_key: API ключ для Dadata

    Returns:
        GeoDataFrame с результатами геокодирования
    """
    dadata = Dadata(dadata_key, dadata_secret, timeout=10)

    def dadata_request(search_address):
        try:
            if pd.isna(search_address):
                return pd.Series([None, None])

            result = dadata.clean("address", search_address)
            if result and len(result) > 0:
                address_geocoded = result.get("result", "No address")

                lat = result.get("geo_lat")
                lon = result.get("geo_lon")
                geometry = Point(float(lon), float(lat)) if lat and lon else None

                return pd.Series([address_geocoded, geometry])
            else:
                return pd.Series([None, None])
        except httpx.HTTPStatusError as e:
            print(f"Request failed: {e}")
            raise SystemExit

    tqdm.pandas(desc="DaData geocoding")
    df_dadata[["dadata_address", "geometry"]] = df_dadata[
        field_for_geocoding
    ].progress_apply(dadata_request)

    gdf_dadata = gpd.GeoDataFrame(df_dadata, geometry="geometry", crs="EPSG:4326")

    return gdf_dadata
