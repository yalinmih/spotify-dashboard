"""Which clock to use for each country code in the export.

Countries with several time zones are mapped to the zone most people live in,
so plays there can be off by a few hours.
"""

COUNTRY_TIMEZONES = {
    # Europe
    "AL": "Europe/Tirane", "AT": "Europe/Vienna", "BA": "Europe/Sarajevo",
    "BE": "Europe/Brussels", "BG": "Europe/Sofia", "CH": "Europe/Zurich",
    "CY": "Asia/Nicosia", "CZ": "Europe/Prague", "DE": "Europe/Berlin",
    "DK": "Europe/Copenhagen", "EE": "Europe/Tallinn", "ES": "Europe/Madrid",
    "FI": "Europe/Helsinki", "FR": "Europe/Paris", "GB": "Europe/London",
    "GR": "Europe/Athens", "HR": "Europe/Zagreb", "HU": "Europe/Budapest",
    "IE": "Europe/Dublin", "IS": "Atlantic/Reykjavik", "IT": "Europe/Rome",
    "LT": "Europe/Vilnius", "LU": "Europe/Luxembourg", "LV": "Europe/Riga",
    "ME": "Europe/Podgorica", "MK": "Europe/Skopje", "MT": "Europe/Malta",
    "NL": "Europe/Amsterdam", "NO": "Europe/Oslo", "PL": "Europe/Warsaw",
    "PT": "Europe/Lisbon", "RO": "Europe/Bucharest", "RS": "Europe/Belgrade",
    "RU": "Europe/Moscow", "SE": "Europe/Stockholm", "SI": "Europe/Ljubljana",
    "SK": "Europe/Bratislava", "TR": "Europe/Istanbul", "UA": "Europe/Kyiv",
    # Middle East and Africa
    "AE": "Asia/Dubai", "AZ": "Asia/Baku", "EG": "Africa/Cairo", "GE": "Asia/Tbilisi",
    "IL": "Asia/Jerusalem", "JO": "Asia/Amman", "KE": "Africa/Nairobi",
    "LB": "Asia/Beirut", "MA": "Africa/Casablanca", "NG": "Africa/Lagos",
    "QA": "Asia/Qatar", "SA": "Asia/Riyadh", "TN": "Africa/Tunis",
    "ZA": "Africa/Johannesburg",
    # Asia and Oceania
    "AU": "Australia/Sydney", "CN": "Asia/Shanghai", "HK": "Asia/Hong_Kong",
    "ID": "Asia/Jakarta", "IN": "Asia/Kolkata", "JP": "Asia/Tokyo", "KR": "Asia/Seoul",
    "KZ": "Asia/Almaty", "MY": "Asia/Kuala_Lumpur", "NZ": "Pacific/Auckland",
    "PH": "Asia/Manila", "SG": "Asia/Singapore", "TH": "Asia/Bangkok",
    "TW": "Asia/Taipei", "VN": "Asia/Ho_Chi_Minh",
    # Americas
    "AR": "America/Argentina/Buenos_Aires", "BR": "America/Sao_Paulo",
    "CA": "America/Toronto", "CL": "America/Santiago", "CO": "America/Bogota",
    "MX": "America/Mexico_City", "PE": "America/Lima", "US": "America/New_York",
}  # fmt: skip
