from typing import cast

import geopandas as gpd
import osmnx as ox
import requests
from shapely.geometry import MultiPolygon, Polygon

"""
Последнее время официальный overpass-api.de в РФ не доступен, 
поэтому используем альтернативный Overpass API экземпляр от private.coffee.
Хотя и он не всегда работает.
Другой вариант — делать запросы не из РФ.

(более подробно о публичных Overpass API экземплярах можно почитать здесь: 
https://wiki.openstreetmap.org/wiki/Overpass_API)
"""
# OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OVERPASS_URL = "https://overpass.private.coffee/api/interpreter"

ox.settings.overpass_url = OVERPASS_URL.replace("/interpreter", "")
if OVERPASS_URL == "https://overpass-api.de/api/interpreter":
    ox.settings.overpass_rate_limit = True
else:
    # иначе, например, private.coffee не срабатывает
    ox.settings.overpass_rate_limit = False


def test_overpass():
    query = """
    [out:json];
    node["amenity"="drinking_water"](41.8872,12.4828,41.8926,12.5011);
    out;
    """
    try:
        response = requests.get(
            OVERPASS_URL,
            params={"data": query},
            headers={
                "User-Agent": "github.com/TrueSpearmint/geocoders_research/tree/main/geocoding_script"
            },
            timeout=60,
        )
        response.raise_for_status()
        print("Overpass API доступен, проверка успешно пройдена")
    except requests.RequestException as e:
        print(f"Ошибка при проверке доступности Overpass API: {e}")
        print("Ознакомьтесь с описанием внутри functions/buildings_downloader.py")
        raise SystemExit


def buildings_downloader(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Скачивает здания из OSM, которые пересекаются с геокодированными точками.
    Args:
        gdf: GeoDataFrame с геокодированными точками.
    Returns:
        GeoDataFrame с зданиями.
    """
    gdf = gdf.copy()
    gdf = gdf.to_crs(gdf.estimate_utm_crs())
    gdf.geometry = gdf.geometry.buffer(1)
    gdf = gdf.to_crs("EPSG:4326")

    search_polygon = cast(Polygon | MultiPolygon, gdf.geometry.union_all())
    gdf_buildings = ox.features_from_polygon(search_polygon, tags={"building": True})

    gdf_buildings = gdf_buildings.reset_index()
    gdf_buildings = gdf_buildings[
        gdf_buildings.geometry.type.isin(["Polygon", "MultiPolygon"])
    ]

    address_columns = [
        "element",
        "id",
        "geometry",
        "addr:city",
        "addr:street",
        "addr:place",
        "addr:housenumber",
    ]
    existing_columns = [col for col in address_columns if col in gdf_buildings.columns]
    gdf_buildings = gdf_buildings[existing_columns]

    gdf_buildings.to_file("temp_files/osm_buildings_to_compare.gpkg", driver="GPKG")
    return gdf_buildings
