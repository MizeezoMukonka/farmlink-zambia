"""Places in Zambia and distance between them.

Distances are deliberately approximate, so exact positions stay private:
  * a person's exact GPS point is never used for a distance shown to anyone else.
    It is first snapped to a grid of about 5 km, so many different real positions
    give the same answer and nobody can narrow a farm down by trying several
    search locations;
  * people without GPS are placed at the centre of their district;
  * the result is rounded to the nearest 5 km.

District centres below are approximate town positions (good to roughly 10-20 km),
which is enough for "about how far". The list covers main districts of each
province, not all of them yet. Check it against the official list before launch.
"""

from __future__ import annotations

import math

# name -> (province capital point, {district: (lat, lon)})
_DATA: dict[str, tuple[tuple[float, float], dict[str, tuple[float, float]]]] = {
    "Central": (
        (-14.45, 28.45),
        {
            "Kabwe": (-14.45, 28.45),
            "Kapiri Mposhi": (-13.97, 28.67),
            "Mkushi": (-13.62, 29.40),
            "Serenje": (-13.23, 30.23),
            "Mumbwa": (-14.98, 27.06),
            "Chibombo": (-14.66, 28.07),
        },
    ),
    "Copperbelt": (
        (-12.97, 28.63),
        {
            "Ndola": (-12.97, 28.63),
            "Kitwe": (-12.80, 28.21),
            "Chingola": (-12.53, 27.85),
            "Mufulira": (-12.55, 28.24),
            "Luanshya": (-13.13, 28.40),
            "Kalulushi": (-12.84, 28.09),
            "Chililabombwe": (-12.37, 27.82),
        },
    ),
    "Eastern": (
        (-13.64, 32.65),
        {
            "Chipata": (-13.64, 32.65),
            "Petauke": (-14.25, 31.33),
            "Katete": (-14.07, 32.05),
            "Chadiza": (-14.07, 32.45),
            "Lundazi": (-12.29, 33.17),
            "Nyimba": (-14.55, 30.82),
        },
    ),
    "Luapula": (
        (-11.20, 28.89),
        {
            "Mansa": (-11.20, 28.89),
            "Samfya": (-11.36, 29.55),
            "Kawambwa": (-9.79, 29.08),
            "Nchelenge": (-9.35, 28.74),
            "Mwense": (-10.38, 28.69),
        },
    ),
    "Lusaka": (
        (-15.42, 28.28),
        {
            "Lusaka": (-15.42, 28.28),
            "Chongwe": (-15.33, 28.68),
            "Kafue": (-15.77, 28.18),
            "Chilanga": (-15.55, 28.27),
            "Luangwa": (-15.62, 30.42),
            "Rufunsa": (-15.07, 29.60),
            "Chirundu": (-16.03, 28.85),
        },
    ),
    "Muchinga": (
        (-10.55, 32.07),
        {
            "Chinsali": (-10.55, 32.07),
            "Mpika": (-11.83, 31.45),
            "Isoka": (-10.12, 32.63),
            "Nakonde": (-9.33, 32.76),
        },
    ),
    "Northern": (
        (-10.21, 31.18),
        {
            "Kasama": (-10.21, 31.18),
            "Mbala": (-8.84, 31.37),
            "Mpulungu": (-8.77, 31.11),
            "Mporokoso": (-9.37, 30.13),
        },
    ),
    "North-Western": (
        (-12.18, 26.40),
        {
            "Solwezi": (-12.18, 26.40),
            "Kasempa": (-13.46, 25.84),
            "Mwinilunga": (-11.74, 24.43),
            "Zambezi": (-13.54, 23.10),
            "Kabompo": (-13.60, 24.20),
        },
    ),
    "Southern": (
        (-16.81, 26.99),
        {
            "Choma": (-16.81, 26.99),
            "Livingstone": (-17.85, 25.86),
            "Mazabuka": (-15.86, 27.75),
            "Monze": (-16.28, 27.48),
            "Kalomo": (-17.03, 26.49),
            "Siavonga": (-16.54, 28.71),
            "Sinazongwe": (-17.26, 27.46),
        },
    ),
    "Western": (
        (-15.25, 23.13),
        {
            "Mongu": (-15.25, 23.13),
            "Kaoma": (-14.80, 24.80),
            "Senanga": (-16.11, 23.27),
            "Sesheke": (-17.47, 24.30),
            "Kalabo": (-14.97, 22.68),
        },
    ),
}

# Rough box around Zambia, used to reject nonsense GPS values.
LAT_RANGE = (-18.1, -8.2)
LON_RANGE = (21.9, 33.8)

GRID_DEGREES = 0.05  # about 5.5 km
DISTANCE_STEP_KM = 5


def in_zambia(lat: float, lon: float) -> bool:
    return LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LON_RANGE[0] <= lon <= LON_RANGE[1]


def provinces() -> list[str]:
    return list(_DATA)


def districts(province: str) -> list[str]:
    return list(_DATA[province][1]) if province in _DATA else []


def district_centre(province: str, district: str) -> tuple[float, float] | None:
    entry = _DATA.get(province)
    return entry[1].get(district) if entry else None


def province_centre(province: str) -> tuple[float, float] | None:
    entry = _DATA.get(province)
    return entry[0] if entry else None


def areas_payload() -> list[dict]:
    """Public, static list for the location pickers."""
    return [
        {
            "name": p,
            "districts": [{"name": d, "lat": lat, "lon": lon} for d, (lat, lon) in dist.items()],
        }
        for p, (_cap, dist) in _DATA.items()
    ]


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def snap(lat: float, lon: float, step: float = GRID_DEGREES) -> tuple[float, float]:
    """Move a point to the centre of its grid square."""
    return (round(lat / step) * step, round(lon / step) * step)


def nearest_district(lat: float, lon: float) -> tuple[str, str]:
    best = min(
        ((haversine_km((lat, lon), c), p, d) for p, (_cap, dist) in _DATA.items() for d, c in dist.items()),
        key=lambda t: t[0],
    )
    return best[1], best[2]


def public_point(province: str, district: str, lat: float | None, lon: float | None) -> tuple[float, float] | None:
    """The only position ever used for a distance shown to someone else."""
    if lat is not None and lon is not None:
        return snap(lat, lon)
    return district_centre(province, district) or province_centre(province)


def approx_distance_km(a: tuple[float, float] | None, b: tuple[float, float] | None) -> int | None:
    """Distance rounded to the nearest 5 km, or None when either place is unknown."""
    if a is None or b is None:
        return None
    return int(round(haversine_km(a, b) / DISTANCE_STEP_KM)) * DISTANCE_STEP_KM
