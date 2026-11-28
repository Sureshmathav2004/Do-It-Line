"""Real councils for the bin-day lookup (public pages, no sign-in).

The caller's postcode is matched to its council with postcodes.io (free, no key, ONS data), which is exact even
where a postcode district is split between boroughs. Postcodes that aren't real or aren't covered here
(e.g. the demo EL1 2AB) use the fictional Elmfield council.
Only the bin-day LOOKUP uses real websites: reporting forms there would file real reports.
"""
import logging
import httpx

log = logging.getLogger("doit")

# key = council name exactly as postcodes.io returns it in "admin_district"
# url = where the agent starts: the bin-day lookup H's agent found from each home page (scripts/discover_councils.py,
#       results in scripts/councils_found.json). lookup_by="street": that council searches by street name, not postcode.
COUNCILS = {
    "Newham": {"name": "Newham Council", "url": "https://www.newham.gov.uk/BeBinDayReady"},
    "Camden": {"name": "Camden Council", "url": "https://recyclingandrubbishcollections.camden.gov.uk/recycling-rubbish/property-search"},
    "Greenwich": {"name": "Royal Borough of Greenwich", "url": "https://www.royalgreenwich.gov.uk/info/200171/recycling_and_rubbish/100/find_your_bin_collection_day"},
    "Hackney": {"name": "Hackney Council", "url": "https://hackney-waste-pages.azurewebsites.net/"},
    "Hammersmith and Fulham": {"name": "Hammersmith and Fulham Council", "url": "https://www.lbhf.gov.uk/bin-recycling-day"},
    "Islington": {"name": "Islington Council", "url": "https://www.islington.gov.uk/your-area"},
    "Kensington and Chelsea": {"name": "Royal Borough of Kensington and Chelsea",
                               "url": "https://www.rbkc.gov.uk/bincollections/default.aspx", "lookup_by": "street"},
    "Lambeth": {"name": "Lambeth Council", "url": "https://wasteservice.lambeth.gov.uk/myaddress"},
    "Lewisham": {"name": "Lewisham Council", "url": "https://lewisham.gov.uk/myservices/recycling-and-rubbish/your-bins/collection"},
    "Southwark": {"name": "Southwark Council", "url": "https://services.southwark.gov.uk/bins/lookup"},
    "Tower Hamlets": {"name": "Tower Hamlets Council",
                      "url": "https://towerhamlets-self.achieveservice.com/service/Check_your_waste_and_recycling_collection_days"},
    "Wandsworth": {"name": "Wandsworth Council", "url": "https://www.wandsworth.gov.uk/my-property/"},
    "Westminster": {"name": "Westminster City Council", "url": "https://transact.westminster.gov.uk/env/streetsearch.aspx",
                    "lookup_by": "street"},
    "City of London": {"name": "City of London Corporation", "url": None,  # no online lookup: days are listed per estate
                       "why": "The City of London has no online bin-day lookup; collection days are set per estate"},
}
# used only if postcodes.io can't be reached
FALLBACK_PREFIXES = {"Newham": ("E6", "E7", "E12", "E13", "E15", "E16", "E20")}

_cache: dict = {}


def district_of(postcode: str) -> str | None:
    """Council area for a UK postcode, or None if it isn't a real postcode."""
    pc = (postcode or "").upper().replace(" ", "")
    if not pc:
        return None
    if pc in _cache:
        return _cache[pc]
    try:
        r = httpx.get(f"https://api.postcodes.io/postcodes/{pc}", timeout=5)
        district = r.json()["result"]["admin_district"] if r.status_code == 200 else None
        _cache[pc] = district  # a 404 (not a real postcode) is a definite answer too
        return district
    except Exception as e:  # noqa: BLE001  network trouble: fall back to postcode prefixes
        log.warning("postcodes.io unavailable (%s), using prefix fallback", e)
        outward = pc[:-3]
        return next((k for k, pre in FALLBACK_PREFIXES.items() if outward in pre), None)


def council_for(postcode: str) -> dict | None:
    district = district_of(postcode)
    c = COUNCILS.get(district or "")
    return dict(c, key=district.lower().replace(" ", "_")) if c else None
