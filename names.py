"""Shared naming helpers."""
import re

# One display name per company. Matched on the start of the filed name, so
# "WAYMO LLC" and "Waymo LLC" agree. The filed name is always kept as well.
COMPANIES = [
    "aiMotive", "Apollo", "Apple", "Argo AI", "Aurora", "AutoX", "Avride", "Beep", "BMW", "Cruise", "Didi",
    "EasyMile", "Gatik", "Ghost Autonomy", "Imagry", "Intel", "Lyft", "May Mobility", "Mercedes", "Motional", "Nissan",
    "Nuro", "NVIDIA", "Pony.ai", "Qcraft", "Qualcomm", "Deeproute.ai", "Toyota Research Institute", "Udelv",
    "Valeo", "Vueron", "Waymo", "WeRide", "Zoox",
]
RENAMED = {"woven planet": "Woven by Toyota", "woven by toyota": "Woven by Toyota", "robert bosch": "Bosch", "bosch": "Bosch"}


def squash(text):
    return re.sub(r"\s+", " ", text or "").strip()


def company_name(filed):
    lowered = filed.lower()
    for prefix, name in RENAMED.items():
        if lowered.startswith(prefix):
            return name
    return next((c for c in COMPANIES if lowered.startswith(c.lower())), filed)
