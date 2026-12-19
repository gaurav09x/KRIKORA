"""Fill venue/country metadata from an approved open source.

Cricsheet match files do not carry a country field. This module maps the
match city (and, when needed, the venue name) to a country using:

1. GeoNames cities15000 (CC BY 4.0, https://www.geonames.org/) exact city-name
   matches when the name points to a single country; and
2. A small curated override table for well-known cricket cities/venues whose
   names are ambiguous or missing from GeoNames.

Nothing is guessed for a city that cannot be resolved: the venue country stays
NULL and is listed in the report.
"""
from __future__ import annotations

import urllib.request
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models import Competition, Match, Team, Venue

CITIES_URL = "http://download.geonames.org/export/dump/cities15000.zip"
COUNTRY_INFO_URL = "http://download.geonames.org/export/dump/countryInfo.txt"
USER_AGENT = "KRIKORA-data-engine/1.0 (respectful; single archive fetch)"

# Cricket convention: Great Britain venues are reported as England unless listed below.
GB_DEFAULT = "England"

COUNTRY_OVERRIDES: dict[str, str] = {
    "aberdeen": "Scotland", "al amarat": "Oman", "albergaria": "Portugal", "albury": "Australia",
    "arbroath": "Scotland", "ayr": "Scotland", "bali": "Indonesia", "bangi": "Malaysia",
    "barbados": "Barbados", "belfast": "Ireland", "birmingham": "England", "blantyre": "Malawi",
    "bowral": "Australia", "bready": "Ireland", "bridgetown": "Barbados", "brighton": "England",
    "bristol": "England", "cardiff": "England", "cave hill": "Barbados", "chelmsford": "England",
    "cheltenham": "England", "chesterfield": "England", "chester le street": "England",
    "christchurch": "New Zealand", "colchester": "England", "colombo": "Sri Lanka",
    "coolidge": "Antigua and Barbuda", "delhi": "India", "derby": "England", "derry": "Ireland",
    "dhaka": "Bangladesh", "dominica": "Dominica", "dublin": "Ireland", "dundee": "Scotland",
    "dunedin": "New Zealand", "edinburgh": "Scotland", "episkopi": "Cyprus",
    "ftz sports complex": "Sri Lanka", "fatullah": "Bangladesh", "galle": "Sri Lanka",
    "gelephu": "Bhutan", "george town": "Cayman Islands", "glasgow": "Scotland",
    "grenada": "Grenada", "guacima": "Costa Rica", "guyana": "Guyana", "hobart": "Australia",
    "hove": "England", "hyderabad": "India", "ilfov county": "Romania", "kandy": "Sri Lanka",
    "kigali city": "Rwanda", "king city": "Canada", "kingston": "Jamaica",
    "kingstown": "Saint Vincent and the Grenadines", "kochi": "India", "koge": "Denmark",
    "kolsva": "Sweden", "lagos": "Nigeria", "latschach": "Austria", "latrobe": "Australia",
    "leeds": "England", "leicester": "England", "lincoln": "New Zealand", "liverpool": "England",
    "london": "England", "londonderry": "Ireland", "los angeles": "United States",
    "loughborough": "England", "lower austria": "Austria", "malkerns": "Eswatini",
    "manchester": "England", "mantin": "Malaysia", "melbourne": "Australia",
    "minas gerias": "Brazil", "mount maunganui": "New Zealand", "murcia": "Spain",
    "nelson": "New Zealand", "new chandigarh": "India", "north sound": "Antigua and Barbuda",
    "northampton": "England", "nottingham": "England", "nuriootpa": "Australia",
    "pallekele": "Sri Lanka", "panama city": "Panama", "perth": "Australia",
    "port soif": "Guernsey", "queenstown": "New Zealand", "radlett": "England",
    "raipur": "India", "richmond": "England", "rome": "Italy", "rotterdam": "Netherlands",
    "sano": "Japan", "scarborough": "England", "seropedica": "Brazil", "sind": "Pakistan",
    "southampton": "England", "southend on sea": "England", "st clement": "Jersey",
    "st george s": "Grenada", "st kitts": "Saint Kitts and Nevis", "st lucia": "Saint Lucia",
    "st saviour": "Jersey", "st vincent": "Saint Vincent and the Grenadines",
    "stanley": "Falkland Islands", "stirling": "Scotland", "suva": "Fiji",
    "sydney": "Australia", "szodliget": "Hungary", "tarouba": "Trinidad and Tobago",
    "taunton": "England", "trinidad": "Trinidad and Tobago", "tunbridge wells": "England",
    "uxbridge": "England", "victoria": "Australia", "walferdange": "Luxembourg",
    "waterloo": "Belgium", "wellington": "New Zealand", "wong nai chung gap": "Hong Kong",
    "worcester": "England", "wormsley": "England", "york": "England",
}

VENUE_OVERRIDES: dict[str, str] = {
    "White Hill Field, Sandys Parish": "Bermuda",
    "National Stadium, Hamilton": "Bermuda",
    "Seddon Park, Hamilton": "New Zealand",
    "Dubai International Cricket Stadium": "United Arab Emirates",
    "Harare Sports Club": "Zimbabwe",
    "Melbourne Cricket Ground": "Australia",
    "Sydney Cricket Ground": "Australia",
    "Adelaide Oval": "Australia",
    "Adelaide Oval No 2": "Australia",
    "Sharjah Cricket Stadium": "United Arab Emirates",
    "Pallekele International Cricket Stadium": "Sri Lanka",
    "Rangiri Dambulla International Stadium": "Sri Lanka",
    "Galle International Stadium": "Sri Lanka",
    "Sylhet International Cricket Stadium": "Bangladesh",
    "Sydney Showground Stadium": "Australia",
    "Rawalpindi Cricket Stadium": "Pakistan",
    "Multan Cricket Stadium": "Pakistan",
    "Sheikhupura Stadium": "Pakistan",
    "Arundel Castle Cricket Club Ground": "England",
    "Uxbridge Cricket Club Ground": "England",
    "Louth Cricket Club": "England",
    "Queenstown Events Centre": "New Zealand",
    "Eden Park Outer Oval, Auckland": "New Zealand",
    "Colin Maiden Park, Auckland": "New Zealand",
    "University Oval, Dunedin": "New Zealand",
    "Hagley Oval, Christchurch": "New Zealand",
    "Bay Oval, Mount Maunganui": "New Zealand",
    "Saxton Oval, Nelson": "New Zealand",
    "Cobham Oval (New), Whangarei": "New Zealand",
    "Mainpower Oval, Rangiora": "New Zealand",
    "Nelson Park, Napier": "New Zealand",
    "Westpac Stadium, Wellington": "New Zealand",
    "Basin Reserve, Wellington": "New Zealand",
    "Bir Shrestha Shahid Ruhul Amin Stadium, Chittagong": "Bangladesh",
    "Mombasa Sports Club Ground": "Kenya",
    "Colombo Cricket Club Ground": "Sri Lanka",
    "Guanggong International Cricket Stadium": "China",
    "St George's College Ground, Buenos Aires": "Argentina",
    "St Albans Club, Buenos Aires": "Argentina",
    "Johor Cricket Academy Oval": "Malaysia",
    "Moara Vlasiei Cricket Ground, Ilfov County": "Romania",
    "Stellenbosch University Ground": "South Africa",
    "Stellenbosch University Ground 2": "South Africa",
    "Sano International Cricket Ground": "Japan",
    "Warner Park, St Kitts": "Saint Kitts and Nevis",
    "Sir Vivian Richards Stadium, North Sound, Antigua": "Antigua and Barbuda",
    "Metricon Stadium, Carrara": "Australia",
    "Perth Stadium": "Australia",
    "Tafawa Balewa Square Cricket Oval, Lagos": "Nigeria",
    "Bulawayo Athletic Club": "Zimbabwe",
    "New Strabane Park": "Ireland",
    "The Lawn, Waringstown": "Ireland",
    "The Green, Comber": "Ireland",
    "Woodvale Road, Eglinton": "Ireland",
    "Welbeck Colliery Cricket Club Ground, Market Warsop": "England",
    "St Helen's, Swansea": "England",
    "Trafalgar Road Ground, Southport": "England",
    "Woodbridge Road, Guildford": "England",
    "Cobham Oval, Whangarei": "New Zealand",
    "Oakham School Ground": "England",
    "Dr PVG Raju ACA Sports Complex, Vizianagaram": "India",
    "Jadavpur University Campus 2nd Ground, Kolkata": "India",
    "Devineni Venkata Ramana Praneetha Ground, Mulapadu": "India",
    "Chukkapalli Pitchaiah Cricket Ground, Mulapadu": "India",
    "CB Patel International Cricket Stadium, Surat": "India",
    "Emerald High School Ground, Indore": "India",
    "DRIEMS Ground, Tangi, Cuttack": "India",
    "Palam A Ground, Model Sports Complex, Delhi": "India",
    "Palam B Ground, Model Sports Complex, Delhi": "India",
    "New Close County Cricket Ground, Newport, Isle-of-Wight": "England",
    "The John Fretwell Sporting Complex, Nettleworth": "England",
    "Spytty Park, Newport": "England",
    "The Cricket Field, Sedbergh School": "England",
    "Boughton Hall Cricket Club Ground, Chester": "England",
    "St Xavier's College Ground, Thumba": "India",
    "Government Model Senior Secondary School, Chandigarh": "India",
    "Bandra Kurla Complex, Mumbai": "India",
    "KSCA Cricket Ground, Alur": "India",
    "KSCA Cricket (2) Ground, Alur": "India",
    "KSCA Cricket (3) Ground, Alur": "India",
    "Jadavpur University Complex, Kolkata": "India",
    "Moti Bagh Stadium, Vadodara": "India",
    "F.B. Colony Ground, Vadodara": "India",
    "Sri Sivasubramaniya Nadar College of Engineering Ground, Chennai": "India",
    "TI Cycles Ground, Murugappa, Chennai": "India",
    "Sri Ramachandra Medical College Ground, Chennai": "India",
    "Guru Nanak College Ground, Chennai": "India",
    "Welbeck Abbey Cricket Ground": "England",
    "Kibworth Cricket Club New Ground": "England",
    "Fenner's, Cambridge": "England",
    "Ekana Cricket Stadium B Ground": "India",
    "Gurgaon Cricket Ground (SRNCC), Sultanpur": "India",
    "CH Bansi Lal Cricket Stadium, Lahli, Rohtak": "India",
    "Andhra Cricket Association Stadium, Mangalagiri": "India",
    "St Paul's College Ground, Kochi": "India",
    "Alembic Ground, Vadodara": "India",
    "Farmers Cricket Club Ground, St Martin": "Jersey",
    "Millfield School, Street": "England",
    "The John Fretwell Sporting Complex, Sookholme": "England",
    "The Hills, Milverton": "England",
    "Rugby School Ground, Rugby": "England",
    "Farington Cricket Ground, Farington": "England",
    "Repton School Ground": "England",
    "Cricket Field Road Ground, Horsham": "England",
    "West Mersea Cricket Club": "England",
    "Star Stile, Halstead": "England",
    "Hare Field, Coggeshall": "England",
    "Rookwood, Sale": "England",
    "Oak Hill Cricket Club, Wicklow": "Ireland",
    "Army Ground, Panagoda": "Sri Lanka",
    "Surrey Village, Maggona": "Sri Lanka",
    "Sri Lanka Army Ordnance Corps International Cricket Stadium, Horana": "Sri Lanka",
    "Sea Breeze Oval, Hamilton": "Bermuda",
    "Somerset Cricket Club, Bermuda": "Bermuda",
    "Lords, St David's Cricket Club Ground, Bermuda": "Bermuda",
    "Ovale di Rastignano, Pianoro": "Italy",
    "Centro Sportivo Dozza, Navile": "Italy",
    "Centro Sportivo Ca'Nova, Medicina": "Italy",
    "Al Dhaid Cricket Village": "United Arab Emirates",
}

INTERNATIONAL_TEAM_EXCLUDE = {"ICC World XI", "Asia XI", "Africa XI", "World XI"}


def _norm(text: str) -> str:
    return " ".join((text or "").lower().replace(".", " ").replace("-", " ").split())


def _download(url: str, dest: Path, timeout: int = 120) -> None:
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)
    tmp.replace(dest)


def ensure_geo_files(raw_dir: Path) -> tuple[Path, Path]:
    geo_dir = raw_dir / "geo"
    geo_dir.mkdir(parents=True, exist_ok=True)
    cities = geo_dir / "cities15000.zip"
    countries = geo_dir / "countryInfo.txt"
    if not cities.exists():
        _download(CITIES_URL, cities)
    if not countries.exists():
        _download(COUNTRY_INFO_URL, countries)
    return cities, countries


def _load_reference(cities_zip: Path, country_info: Path) -> tuple[dict[str, set[str]], dict[str, str]]:
    code_to_name: dict[str, str] = {}
    for line in country_info.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 5 and parts[0] and parts[4]:
            code_to_name[parts[0]] = parts[4]
    by_name: dict[str, set[str]] = defaultdict(set)
    with zipfile.ZipFile(cities_zip) as zf:
        rows = zf.read(zf.namelist()[0]).decode("utf-8", errors="replace").splitlines()
    for row in rows:
        parts = row.split("\t")
        if len(parts) < 9:
            continue
        code = parts[8]
        for name in [parts[1], *(parts[3].split(",") if len(parts) > 3 and parts[3] else [])]:
            key = _norm(name)
            if key:
                by_name[key].add(code)
    return by_name, code_to_name


def resolve_country(city: str, venue_raw: str, by_name: dict[str, set[str]], code_to_name: dict[str, str]) -> tuple[str | None, str | None]:
    """Return (country, method) for a venue/city pair."""
    if venue_raw in VENUE_OVERRIDES:
        return VENUE_OVERRIDES[venue_raw], "venue_override"
    city_norm = _norm(city)
    if not city_norm:
        return None, None
    if city_norm in COUNTRY_OVERRIDES:
        return COUNTRY_OVERRIDES[city_norm], "city_override"
    codes = by_name.get(city_norm)
    if codes and len(codes) == 1:
        code = next(iter(codes))
        if code == "GB":
            return GB_DEFAULT, "geonames"
        return code_to_name.get(code), "geonames"
    return None, None


def run_country_enrichment(db: Session, raw_dir: Path, dry_run: bool = False, verbose: bool = True) -> dict[str, Any]:
    cities_zip, info_file = ensure_geo_files(raw_dir)
    by_name, code_to_name = _load_reference(cities_zip, info_file)

    # The city used for a venue = the most common non-empty match city for that venue name.
    city_counts: dict[str, Counter] = defaultdict(Counter)
    for venue_raw, city in db.query(Match.venue_raw, Match.city).all():
        if city:
            city_counts[venue_raw][city] += 1

    venues = db.query(Venue).all()
    resolved = unresolved = 0
    unresolved_list: list[str] = []
    for v in venues:
        city = counts_city = ""
        # Venue name is stored from Cricsheet venue_raw; fall back to all match cities if names differ.
        counts = city_counts.get(v.name) or city_counts.get(v.normalized_name)
        if counts:
            city = counts.most_common(1)[0][0]
        country, _method = resolve_country(city, v.name, by_name, code_to_name)
        if country:
            resolved += 1
            if not dry_run:
                v.country = country
        else:
            unresolved += 1
            unresolved_list.append(v.name)

    # Competitions: country = most common country among their matches (by venue).
    venue_country = {v.id: v.country for v in venues if v.country}
    comp_counts: dict[int, Counter] = defaultdict(Counter)
    for comp_id, venue_id in db.query(Match.competition_id, Match.venue_id).filter(Match.competition_id.isnot(None)).all():
        country = venue_country.get(venue_id) if venue_id else None
        if country:
            comp_counts[comp_id][country] += 1
    comps_updated = 0
    for comp in db.query(Competition).all():
        counts = comp_counts.get(comp.id)
        if counts:
            comp.country = counts.most_common(1)[0][0]
            comps_updated += 1

    # International teams: the team name is the country. Composite XIs stay NULL.
    teams_updated = 0
    for team in db.query(Team).filter(Team.team_type == "international").all():
        if team.name in INTERNATIONAL_TEAM_EXCLUDE:
            continue
        team.country = team.name
        teams_updated += 1

    if not dry_run:
        db.commit()
    if verbose:
        print(f"venues resolved: {resolved}/{len(venues)}, unresolved: {unresolved}")
        print(f"competitions with country: {comps_updated}, international teams: {teams_updated}")
        if unresolved_list:
            print("unresolved venues:", unresolved_list[:60])
    return {
        "venues_total": len(venues), "venues_resolved": resolved, "venues_unresolved": unresolved,
        "unresolved_venues": sorted(unresolved_list),
        "competitions_updated": comps_updated, "international_teams_updated": teams_updated,
        "source": "GeoNames (CC BY 4.0) + curated cricket venue overrides",
        "dry_run": dry_run,
    }
