"""Fixed lists the marketplace uses, so listings stay consistent."""

CURRENCY = "ZMW"  # Zambian Kwacha, the only currency for now

CATEGORIES: dict[str, str] = {
    "cereals_grains": "Cereals and grains",
    "vegetables": "Vegetables",
    "fruits": "Fruits",
    "legumes": "Legumes",
    "root_crops": "Root crops",
    "livestock": "Livestock",
    "poultry": "Poultry",
    "other": "Other agricultural products",
}

# "kg" is the unit matching and offers understand. Other units are for listings and enquiries.
UNITS: dict[str, str] = {"kg": "kilogram", "bag": "bag", "crate": "crate", "head": "head (animals)"}
MATCHING_UNIT = "kg"

STATUSES = ("available", "partially_available", "reserved", "sold", "expired")

# Used to suggest a category when a farmer types a crop. The farmer can change it.
CROP_CATEGORY: dict[str, str] = {
    "tomatoes": "vegetables", "tomato": "vegetables", "cabbage": "vegetables", "onions": "vegetables",
    "rape": "vegetables", "carrots": "vegetables", "green beans": "vegetables", "pumpkin": "vegetables",
    "okra": "vegetables", "spinach": "vegetables", "chinese cabbage": "vegetables", "peppers": "vegetables",
    "green maize": "cereals_grains", "maize": "cereals_grains", "rice": "cereals_grains",
    "sorghum": "cereals_grains", "millet": "cereals_grains", "wheat": "cereals_grains",
    "groundnuts": "legumes", "soya beans": "legumes", "beans": "legumes", "cowpeas": "legumes",
    "sweet potatoes": "root_crops", "cassava": "root_crops", "irish potatoes": "root_crops", "potatoes": "root_crops",
    "bananas": "fruits", "mangoes": "fruits", "oranges": "fruits", "avocados": "fruits", "pineapples": "fruits",
    "goats": "livestock", "cattle": "livestock", "pigs": "livestock", "sheep": "livestock",
    "chickens": "poultry", "broilers": "poultry", "eggs": "poultry", "village chickens": "poultry",
}


def guess_category(crop: str) -> str:
    return CROP_CATEGORY.get((crop or "").strip().lower(), "other")
