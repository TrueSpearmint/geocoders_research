import os

from dotenv import find_dotenv, load_dotenv

from functions.compare_points_with_buildings import compare_points_with_buildings
from functions.format_address import format_addresses
from functions.geocode import geocode

dotenv_path = find_dotenv()
load_dotenv(dotenv_path)

# ------------------------------------------------------------------------
""" Блок с пользовательскими настройками """
# Укажите имя входной таблицы и поле, содержащее адреса
INPUT_TABLE_NAME = "table_for_geocoding"
INPUT_TABLE_PATH = f"../{INPUT_TABLE_NAME}.xlsx"
FIELD_FOR_FORMATTING = "address"

# Укажите в нижнем регистре, какие геокодеры среди доступных будут использоваться
# GEOCODERS_TO_USE = ["gis2", "here", "dadata", "geoapify", "photon", "locationiq"]
# А также укажите эталонный геокодер, результаты которого будут оценены и возвращены в конце.
REFERENCE_GEOCODER = "dadata"
GEOCODERS_TO_USE = ["here", "dadata", "geoapify"]

# Укажите API-ключи для геокодирования
GIS2_KEY = os.getenv("GIS2_KEY", "")
HERE_KEY = os.getenv("HERE_KEY", "")
DADATA_TOKEN = os.getenv("DADATA_TOKEN", "")
DADATA_SECRET = os.getenv("DADATA_SECRET", "")
GEOAPIFY_KEY = os.getenv("GEOAPIFY_KEY", "")
LOCATIONIQ_KEY = os.getenv("LOCATIONIQ_KEY", "")

# Укажите, нужно ли разбивать обработку на части и укажите размер части
# Это может быть полезно, если процесс прервётся в какой-то момент и вам нужно будет продолжить с того места, где он остановился
SPLIT_ON_PARTS = True
CHUNK_SIZE = 100

# Укажите путь к файлу со зданиями, которые вы считаете наиболее точными,
# если у вас нет файла со зданиями, то вы можете скачать их из OSM, выставив BUILDINGS_DOWNLOAD = TRUE. 
# Обратите внимание, что никакой обработки слоя зданий не будет производиться,
# если здания даны мультиполигонами, то они будут обработаны как есть.
BUILDINGS_PATH = r"C:/Users/%%USERNAME%%/.../buildings.gpkg"
BUILDINGS_DOWNLOAD = False

# ------
# Укажите нужно ли форматировать адреса и если да,
# то задайте остальные необходимые параметры ниже
FORMAT_ADDRESSES = True

# При необходимости укажите текст, который следует удалить из адреса
GARBAGE_LIST = [
    "Дворовая территория по адресу: ",
    "Дворовая территория по адресу:: ",
    "Каток по адресу: ",
    "(спорт)",
    "ДТ\\",
    "(исключить )",
    "(спортивная площадка)",
    "(сквер у м. Спортивная)",
    "(Сквер)",
]

# Если в одной строке указано несколько адресов, то укажите True, это позволит выделить первый адрес из строки
# Например: "Смоленская наб. 2, 2А; Смоленская ул. 10" --> "Смоленская наб. 2, 2А"
# Если указано multiple_addresses=True, то также укажите разделитель
MULTIPLE_ADDRESSES = True
MULTIPLE_ADDRESSES_SEPARATOR = ";"

# Если в одной строке указано несколько домов, то укажите True, это позволит выделить первый дом из строки
# Например: "Смоленская наб. 2, 2А" --> "Смоленская наб. 2"
MULTIPLE_HOUSES = True

# При желании можно указать город, который будет добавлен в начало адреса
# Например: "Смоленская наб. 2" --> "Москва, Смоленская наб. 2"
START_OF_ADDRESS = "Москва"  # "Москва"

# ------------------------------------------------------------------------
# Создадим папку для хранения временных файлов
temp_dir = "temp_files"
if not os.path.exists(temp_dir):
    os.makedirs(temp_dir)

# Шаг 1: Форматирование адресов
if FORMAT_ADDRESSES:
    print("1. Форматирование адресов...")

    formatted_table_name = f"{INPUT_TABLE_NAME}_formatted"
    formatted_table_path = f"temp_files/{formatted_table_name}.xlsx"

    format_addresses(
        INPUT_TABLE_PATH,
        FIELD_FOR_FORMATTING,
        formatted_table_path,
        GARBAGE_LIST,
        MULTIPLE_ADDRESSES,
        MULTIPLE_ADDRESSES_SEPARATOR,
        MULTIPLE_HOUSES,
        START_OF_ADDRESS,
    )

    field_for_formatting = f"{FIELD_FOR_FORMATTING}_formatted"

    print(
        f"Форматирование адресов завершено. Результат сохранен в файл: {formatted_table_path}"
    )

else:
    field_for_formatting = FIELD_FOR_FORMATTING
    print("1. Форматирование адресов пропущено")

# Шаг 2: Геокодирование
print("\n2. Геокодирование адресов...")
geocode(
    formatted_table_path if FORMAT_ADDRESSES else INPUT_TABLE_PATH,
    field_for_formatting,
    GEOCODERS_TO_USE,
    SPLIT_ON_PARTS,
    CHUNK_SIZE,
    GIS2_KEY,
    HERE_KEY,
    DADATA_TOKEN,
    DADATA_SECRET,
    GEOAPIFY_KEY,
    LOCATIONIQ_KEY,
)
print("Геокодирование завершено")

# Шаг 3: Сравнение точек со зданиями
print("\n3. Сравнение точек со зданиями...")
compare_points_with_buildings(
    INPUT_TABLE_NAME,
    BUILDINGS_DOWNLOAD,
    BUILDINGS_PATH,
    GEOCODERS_TO_USE,
    REFERENCE_GEOCODER,
)

print("\nОбработка завершена успешно!")
