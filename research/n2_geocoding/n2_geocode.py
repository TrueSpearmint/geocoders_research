import os
import time
from functools import partial

import geopandas as gpd
import pandas as pd
import requests
from dadata import Dadata  # type: ignore
from dotenv import find_dotenv, load_dotenv
from geopy.extra.rate_limiter import RateLimiter  # type: ignore
from geopy.geocoders import (  # type: ignore
    ArcGIS,
    GoogleV3,
    HereV7,
    MapBox,
    MapQuest,
    MapTiler,
    Nominatim,
    Pelias,
    Photon,
)
from httpx import HTTPStatusError, RequestError
from shapely.geometry import Point
from tqdm import tqdm

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)
tqdm.pandas()


# Укажите какая таблица будет использоваться для геокодирования
TABLE_PATH = "table_for_geocoding_normalized_variants.xlsx"
# и какое поле будет использоваться для геокодирования
ADDRESS_FIELD = "first_house_address"
# Укажите какой геокодер будет использоваться
GEOCODER = "nominatim"

"""
Геокодеры без API-ключа
["nominatim", "photon", "esri"]
Геокодеры с API-ключом без привязки карты
["mapbox", "tomtom", "graphhopper", "geoapify", "locationiq", "nettoolkit", "opencage", "maptiler", "dadata"]
Геокодеры с API-ключом с привязкой карты
["google", "here", "mapquest", "positionstack"]
Геокодеры с API-ключом и полностью платные
["gis2", "pelias"]
"""
# Ключ для геокодера если требуется
API_KEY = os.getenv("MAPBOX_KEY")
DADATA_SECRET_KEY = os.getenv("DADATA_SECRET")  # нужен только для DaData
GIS2_DOMAIN = os.getenv("GIS2_DOMAIN")  # нужен только для 2ГИС


df = pd.read_excel(
    TABLE_PATH,
    usecols=["№ п/п", "source_address", ADDRESS_FIELD],
)
df[ADDRESS_FIELD] = "Москва, " + df[ADDRESS_FIELD].astype(str)

# ------------------------------------------------------------------------

address_order_list = {
    "source_address": "1",
    "first_address": "2",
    "formatted_address": "3",
    "fias_address": "4",
    "speech_address": "5",
    "first_house_address": "6",
}

"""
У различных использованных ниже геокодеров есть свои ограничения и правила использования.
Например, у Nominatim нельзя использовать многопоточность (https://operations.osmfoundation.org/policies/nominatim).
А даже если бы и можно было, то существует ограничение на количество запросов в секунду (1 запрос в секунду).
Почти у всех геокодеров есть ограничения на количество запросов в секунду:
у некоторых оно очень строгое (1 запрос в секунду), у других более мягкое (50 запросов в секунду).
Но поскольку на данном исследовательском этапе нам не важна скорость, мы будем использовать везде одинаковую задержку в 5 секунд.
Лучше подольше подождать, чем получить ошибку из-за превышения лимита для некоторых адресов и потом вручную вычленять эти адреса для повторного геокодирования.
"""


# Геокодеры, которые есть в библиотеке Geopy
def geopy_geocode(
    df,
    address_field,
    geolocator,
    geocoder_name,
    geopy_kwargs={},
    min_delay_seconds=5,
):
    geocode = RateLimiter(
        geolocator.geocode,
        min_delay_seconds=min_delay_seconds,
        swallow_exceptions=False,
    )

    df["result"] = df[address_field].progress_apply(partial(geocode, **geopy_kwargs))

    df[f"{geocoder_name}_address"] = df["result"].apply(
        lambda loc: loc.address if loc else None
    )
    df["geometry"] = df["result"].apply(
        lambda loc: Point(loc.longitude, loc.latitude) if loc else None
    )

    df = df.drop(columns=["result"])

    gdf = gpd.GeoDataFrame(df, geometry="geometry", crs="EPSG:4326")
    return gdf


GEOPY_GEOCODERS = {
    "nominatim": {
        "class": Nominatim,
        "kwargs": {"user_agent": "comparison_of_geocoders", "timeout": 10},
        "geopy_kwargs": {"language": "ru", "country_codes": "ru"},
    },
    "photon": {
        "class": Photon,
        "kwargs": {"user_agent": "comparison_of_geocoders", "timeout": 10},
        "geopy_kwargs": {},
    },
    "esri": {
        "class": ArcGIS,
        "kwargs": {"user_agent": "comparison_of_geocoders", "timeout": 10},
        "geopy_kwargs": {},
    },
    "mapbox": {
        "class": MapBox,
        "kwargs": {
            "user_agent": "comparison_of_geocoders",
            "timeout": 10,
            "api_key": API_KEY,
        },
        "geopy_kwargs": {"country": "ru", "language": "ru"},
    },
    "maptiler": {
        "class": MapTiler,
        "kwargs": {
            "user_agent": "comparison_of_geocoders",
            "timeout": 10,
            "api_key": API_KEY,
        },
        "geopy_kwargs": {"language": "ru"},
    },
    "google": {
        "class": GoogleV3,
        "kwargs": {
            "user_agent": "comparison_of_geocoders",
            "timeout": 10,
            "api_key": API_KEY,
        },
        "geopy_kwargs": {"region": "ru", "language": "ru"},
    },
    "here": {
        "class": HereV7,
        "kwargs": {
            "user_agent": "comparison_of_geocoders",
            "timeout": 10,
            "apikey": API_KEY,
        },
        "geopy_kwargs": {"limit": 1, "language": "ru"},
    },
    "mapquest": {
        "class": MapQuest,
        "kwargs": {
            "user_agent": "comparison_of_geocoders",
            "timeout": 10,
            "api_key": API_KEY,
        },
        "geopy_kwargs": {"limit": 1},
    },
    "pelias": {
        "class": Pelias,
        "kwargs": {
            "domain": "api.geocode.earth",
            "user_agent": "comparison_of_geocoders",
            "timeout": 10,
            "api_key": API_KEY,
        },
        "geopy_kwargs": {"countries": ["RUS"], "language": "ru"},
    },
}


# Геокодеры, которых нет в библиотеке Geopy, но для которых можно сделать request-запросы
def get_json(url):
    try:
        response = requests.get(url, timeout=10)

        # 404 от LocationIQ — это не критическая ошибка, просто возвращается {"error":"Unable to geocode"}
        if response.status_code == 404:
            try:
                data = response.json()
                if isinstance(data, dict) and data.get("error"):
                    return None
            except ValueError:
                return None

        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        print(f"Request error: {e}")
        return None


def request_geocode(
    df,
    address_field,
    geocoder_name,
    request_func,
    sleep_sec=5,
):
    addresses, geometries = [], []

    for addr in tqdm(df[address_field], desc=f"{geocoder_name} geocoding"):
        address, geometry = request_func(addr)
        addresses.append(address)
        geometries.append(geometry)
        time.sleep(sleep_sec)

    df[f"{geocoder_name}_address"] = addresses
    df["geometry"] = geometries

    gdf = gpd.GeoDataFrame(df, geometry="geometry", crs="EPSG:4326")
    return gdf


def gis2_request(search_address):
    url = (
        f"https://{GIS2_DOMAIN}/3.0/items"
        f"?q={search_address}&key={API_KEY}&locale=ru_RU&fields=items.point"
    )
    resp_json = get_json(url)
    if not resp_json or not resp_json.get("result"):
        return None, None

    first_result = resp_json["result"]["items"][0]
    point = first_result["point"]

    return (
        first_result.get("full_name"),
        Point(float(point["lon"]), float(point["lat"])),
    )


def tomtom_request(search_address):
    """
    # TomTom не поддерживает специальные символы в адресе (например, слэш),
    # поэтому нужно закодировать адрес перед запросом.
    # В Geopy.TomTom это уже реализовано, но не совсем корректно и адресса со слэшем выдают ошибку 404.
    # Если самому закодировать адрес в df, то пр передаче его в geolocator произойдёт повторное кодирование
    # что приведёт к передаче некорректного адреса.
    # Более подробно проблема описана в PR:
    # https://github.com/geopy/geopy/pull/598
    # Поэтому для TomTom воспользуемся обычным request-запросом.
    """
    encoded_address = requests.utils.quote(search_address, safe="")
    url = (
        f"https://api.tomtom.com/search/2/geocode/{encoded_address}.json"
        f"?key={API_KEY}&limit=1&language=ru-RU&countrySet=RU"
    )
    resp_json = get_json(url)
    if not resp_json or not resp_json.get("results"):
        return None, None

    first_result = resp_json["results"][0]
    position = first_result["position"]
    return (
        first_result["address"].get("freeformAddress"),
        Point(float(position["lon"]), float(position["lat"])),
    )


def graphhopper_request(search_address):
    url = f"https://graphhopper.com/api/1/geocode?q={search_address}&key={API_KEY}&limit=1&locale=ru"
    resp_json = get_json(url)
    if not resp_json or not resp_json.get("hits"):
        return None, None

    first_result = resp_json["hits"][0]
    point = first_result["point"]
    return (
        f"{first_result.get('city')}, {first_result.get('street')}, {first_result.get('housenumber')}",
        Point(float(point["lng"]), float(point["lat"])),
    )


def geoapify_request(search_address):
    url = f"https://api.geoapify.com/v1/geocode/search?text={search_address}&apiKey={API_KEY}&limit=1&format=json&lang=ru"
    resp_json = get_json(url)
    if not resp_json or not resp_json.get("results"):
        return None, None

    first_result = resp_json["results"][0]
    return first_result["formatted"], Point(
        float(first_result["lon"]), float(first_result["lat"])
    )


def locationiq_request(search_address):
    url = f"https://api.locationiq.com/v1/search?q={search_address}&key={API_KEY}&format=json&limit=1&accept-language=ru&countrycodes=ru"
    resp_json = get_json(url)
    if not resp_json:
        return None, None

    # ЕслиLocationIQ вернул {"error":"Unable to geocode"}
    if isinstance(resp_json, dict) and resp_json.get("error"):
        return None, None

    first_result = resp_json[0]
    return first_result["display_name"], Point(
        float(first_result["lon"]), float(first_result["lat"])
    )


def nettoolkit_request(search_address):
    url = f"https://api.nettoolkit.com/v1/geo/geocodes?address={search_address}&key={API_KEY}"
    resp_json = get_json(url)
    if not resp_json or not resp_json.get("results"):
        return None, None

    first_result = resp_json["results"][0]
    return first_result["address"], Point(
        float(first_result["longitude"]), float(first_result["latitude"])
    )


def opencage_request(search_address):
    url = f"https://api.opencagedata.com/geocode/v1/json?q={search_address}&key={API_KEY}&limit=1&countrycode=ru&language=ru"
    resp_json = get_json(url)
    if not resp_json or not resp_json.get("results"):
        return None, None

    first_result = resp_json["results"][0]
    geometry = first_result["geometry"]
    return first_result["formatted"], Point(
        float(geometry["lng"]), float(geometry["lat"])
    )


def positionstack_request(search_address):
    url = f"https://api.positionstack.com/v1/forward?query={search_address}&access_key={API_KEY}&limit=1&country=RU&language=ru"
    resp_json = get_json(url)
    if not resp_json or not resp_json.get("data") or len(resp_json["data"]) == 0:
        return None, None

    first_result = resp_json["data"][0]
    if not isinstance(first_result, dict):
        return None, None

    return first_result.get("label"), Point(
        float(first_result.get("longitude")), float(first_result.get("latitude"))
    )


REQUEST_GEOCODERS = {
    "tomtom": tomtom_request,
    "gis2": gis2_request,
    "graphhopper": graphhopper_request,
    "geoapify": geoapify_request,
    "locationiq": locationiq_request,
    "nettoolkit": nettoolkit_request,
    "opencage": opencage_request,
    "positionstack": positionstack_request,
}


# Геокодеры для которых нельзя использовать request-запросы
def run_dadata(df, address_field, API_KEY):
    dadata = Dadata(API_KEY, DADATA_SECRET_KEY, timeout=10)

    def geocode(addr):
        time.sleep(5)
        try:
            result = dadata.clean("address", addr)
        except (RequestError, HTTPStatusError) as e:
            print(f"Request error: {e}")
            return None

        if not result:
            return None, None, None
        return (
            result["result"],
            result["geo_lat"],
            result["geo_lon"],
        )

    df[["dadata_address", "lat", "lon"]] = df[address_field].progress_apply(
        lambda x: pd.Series(geocode(x))
    )

    df["geometry"] = df.apply(
        lambda row: Point(float(row["lon"]), float(row["lat"]))
        if pd.notnull(row["lat"]) and pd.notnull(row["lon"])
        else None,
        axis=1,
    )

    gdf = gpd.GeoDataFrame(
        df.drop(columns=["lat", "lon"]), geometry="geometry", crs="EPSG:4326"
    )
    return gdf


# Запуск процесса геокодирования
def run_geocoder(geocoder, df, address_field, API_KEY):
    if geocoder in GEOPY_GEOCODERS:
        cfg = GEOPY_GEOCODERS[geocoder]
        geolocator = cfg["class"](**cfg["kwargs"])
        return geopy_geocode(
            df,
            address_field,
            geolocator,
            geocoder,
            cfg.get("geopy_kwargs", {}),
        )

    if geocoder in REQUEST_GEOCODERS:
        return request_geocode(
            df,
            address_field,
            geocoder,
            REQUEST_GEOCODERS[geocoder],
        )

    if geocoder == "dadata":
        return run_dadata(df, address_field, API_KEY)

    raise ValueError(f"Неизвестный геокодер: {geocoder}")


gdf = run_geocoder(
    geocoder=GEOCODER,
    df=df,
    address_field=ADDRESS_FIELD,
    API_KEY=API_KEY,
)
gdf.to_file(
    f"geocoded_results/{GEOCODER}_{address_order_list[ADDRESS_FIELD]}_{ADDRESS_FIELD}.gpkg"
)
