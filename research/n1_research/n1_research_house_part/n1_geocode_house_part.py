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
    GoogleV3,
    HereV7,
    Nominatim,
    Yandex,
)
from shapely.geometry import Point
from tqdm import tqdm

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)
tqdm.pandas()

YANDEX_API_KEY = os.getenv("YANDEX_KEY")
GIS2_API_KEY = os.getenv("GIS2_KEY")
GIS2_DOMAIN = os.getenv("GIS2_DOMAIN")
GOOGLE_API_KEY = os.getenv("GOOGLE_KEY")
DADATA_API_TOKEN = os.getenv("DADATA_TOKEN")
DADATA_API_SECRET = os.getenv("DADATA_SECRET")
HERE_API_KEY = os.getenv("HERE_KEY")

ADDRESS_VARIANTS = [
    "street_speech_house_osm",
    "street_speech_house_yandex",
    "street_speech_house_gis2",
    "street_speech_house_google",
    "street_speech_house_fias",
    "street_speech_house_here",
    "street_fias_house_osm",
    "street_fias_house_yandex",
    "street_fias_house_gis2",
    "street_fias_house_google",
    "street_fias_house_fias",
    "street_fias_house_here",
]

GEOCODERS = [
    "nominatim",
    # "yandex",
    "gis2",
    "google",
    "dadata",
    "here",
]

# --------------------------------------------------


def save_gpkg(df, geom_col, out_path):
    gdf = gpd.GeoDataFrame(df, geometry=geom_col, crs="EPSG:4326")
    gdf.to_file(out_path, driver="GPKG")


def geocode_nominatim(series):
    geolocator = Nominatim(user_agent="house_part_comparison", timeout=10)
    geocode = RateLimiter(geolocator.geocode, min_delay_seconds=3)

    locations = series.progress_apply(
        partial(geocode, language="ru", country_codes="ru")
    )
    return locations.apply(
        lambda loc: Point(loc.longitude, loc.latitude) if loc else None
    )


def geocode_yandex(series):
    geolocator = Yandex(user_agent="house_part_comparison", timeout=10)
    geocode = RateLimiter(geolocator.geocode, min_delay_seconds=5)

    locations = series.progress_apply(partial(geocode, lang="ru_RU"))
    return locations.apply(
        lambda loc: Point(loc.longitude, loc.latitude) if loc else None
    )


def geocode_2gis(series):
    def request_func(addr):
        url = (
            f"https://{GIS2_DOMAIN}/3.0/items"
            f"?q={addr}&key={GIS2_API_KEY}&locale=ru_RU&fields=items.point"
        )
        try:
            r = requests.get(url).json()
            if not r.get("result"):
                return None
            p = r["result"]["items"][0]["point"]
            return Point(float(p["lon"]), float(p["lat"]))
        except Exception:
            return None

    geometries = []
    for addr in tqdm(series):
        geometries.append(request_func(addr))
        time.sleep(5)

    return pd.Series(geometries)


def geocode_google(series):
    geolocator = GoogleV3(api_key=GOOGLE_API_KEY, timeout=10)
    geocode = RateLimiter(geolocator.geocode, min_delay_seconds=5)

    locations = series.progress_apply(partial(geocode, language="ru"))
    return locations.apply(
        lambda loc: Point(loc.longitude, loc.latitude) if loc else None
    )


def geocode_dadata(series):
    dadata = Dadata(DADATA_API_TOKEN, DADATA_API_SECRET, timeout=10)

    def geocode(addr):
        time.sleep(5)
        try:
            result = dadata.clean("address", addr)

            if not result:
                return None

            lat = result.get("geo_lat")
            lon = result.get("geo_lon")

            if lat is None or lon is None:
                return None

            return Point(float(lon), float(lat))
        except Exception:
            return None

    tqdm.pandas()
    return series.progress_apply(geocode)


def geocode_here(series):
    geolocator = HereV7(apikey=HERE_API_KEY, timeout=10)
    geocode = RateLimiter(geolocator.geocode, min_delay_seconds=5)

    locations = series.progress_apply(partial(geocode, language="ru"))
    return locations.apply(
        lambda loc: Point(loc.longitude, loc.latitude) if loc else None
    )


GEOCODER_FUNCS = {
    "nominatim": geocode_nominatim,
    "yandex": geocode_yandex,
    "gis2": geocode_2gis,
    "google": geocode_google,
    "dadata": geocode_dadata,
    "here": geocode_here,
}

# Запуск
os.makedirs("house_geocoded_results", exist_ok=True)
df = pd.read_excel(
    "Выборка_адресов_по_написанию_номера_дома.xlsx", sheet_name="Адреса", skiprows=27
)
for col in df.columns:
    df[col] = "Москва, " + df[col]


for addr_col in ADDRESS_VARIANTS:
    print(f"\nADDRESS VARIANT: {addr_col}")

    for geocoder_name in GEOCODERS:
        print(f"{geocoder_name}")

        geom = GEOCODER_FUNCS[geocoder_name](df[addr_col])

        out_df = df[[addr_col]].copy()
        out_df["geometry"] = geom

        out_path = os.path.join(
            "house_geocoded_results", f"{addr_col}_{geocoder_name}.gpkg"
        )

        save_gpkg(out_df, "geometry", out_path)
