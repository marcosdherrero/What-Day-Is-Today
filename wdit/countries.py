import re

# Official country names used when a holiday belongs to one country.
COUNTRIES = [
    'Antigua and Barbuda',
    'Bosnia and Herzegovina',
    'Central African Republic',
    'Czech Republic',
    'Democratic Republic of the Congo',
    'Dominican Republic',
    'Equatorial Guinea',
    'Marshall Islands',
    'Netherlands',
    'New Zealand',
    'North Macedonia',
    'Northern Ireland',
    'Papua New Guinea',
    'Saint Kitts and Nevis',
    'Saint Vincent and the Grenadines',
    'Sao Tome and Principe',
    'Solomon Islands',
    'South Africa',
    'South Korea',
    'South Sudan',
    'Sri Lanka',
    'Trinidad and Tobago',
    'United Arab Emirates',
    'United Kingdom',
    'United States',
    'Vatican City',
    'Afghanistan',
    'Albania',
    'Algeria',
    'Andorra',
    'Angola',
    'Argentina',
    'Armenia',
    'Australia',
    'Austria',
    'Azerbaijan',
    'Bahamas',
    'Bahrain',
    'Bangladesh',
    'Barbados',
    'Belarus',
    'Belgium',
    'Belize',
    'Benin',
    'Bhutan',
    'Bolivia',
    'Botswana',
    'Brazil',
    'Brunei',
    'Bulgaria',
    'Burkina Faso',
    'Burundi',
    'Cambodia',
    'Cameroon',
    'Canada',
    'Cape Verde',
    'Chad',
    'Chile',
    'China',
    'Colombia',
    'Comoros',
    'Congo',
    'Costa Rica',
    'Croatia',
    'Cuba',
    'Cyprus',
    'Denmark',
    'Djibouti',
    'Dominica',
    'Ecuador',
    'Egypt',
    'El Salvador',
    'England',
    'Eritrea',
    'Estonia',
    'Eswatini',
    'Ethiopia',
    'Fiji',
    'Finland',
    'France',
    'Gabon',
    'Gambia',
    'Georgia',
    'Germany',
    'Ghana',
    'Greece',
    'Grenada',
    'Guatemala',
    'Guinea',
    'Guinea-Bissau',
    'Guyana',
    'Haiti',
    'Honduras',
    'Hungary',
    'Iceland',
    'India',
    'Indonesia',
    'Iran',
    'Iraq',
    'Ireland',
    'Israel',
    'Italy',
    'Jamaica',
    'Japan',
    'Jordan',
    'Kazakhstan',
    'Kenya',
    'Kiribati',
    'Kosovo',
    'Kuwait',
    'Kyrgyzstan',
    'Laos',
    'Latvia',
    'Lebanon',
    'Lesotho',
    'Liberia',
    'Libya',
    'Liechtenstein',
    'Lithuania',
    'Luxembourg',
    'Madagascar',
    'Malawi',
    'Malaysia',
    'Maldives',
    'Mali',
    'Malta',
    'Mauritania',
    'Mauritius',
    'Mexico',
    'Micronesia',
    'Moldova',
    'Monaco',
    'Mongolia',
    'Montenegro',
    'Morocco',
    'Mozambique',
    'Myanmar',
    'Namibia',
    'Nauru',
    'Nepal',
    'Nicaragua',
    'Niger',
    'Nigeria',
    'North Korea',
    'Norway',
    'Oman',
    'Pakistan',
    'Palau',
    'Palestine',
    'Panama',
    'Paraguay',
    'Peru',
    'Philippines',
    'Poland',
    'Portugal',
    'Qatar',
    'Romania',
    'Russia',
    'Rwanda',
    'Samoa',
    'San Marino',
    'Saudi Arabia',
    'Scotland',
    'Senegal',
    'Serbia',
    'Seychelles',
    'Sierra Leone',
    'Singapore',
    'Slovakia',
    'Slovenia',
    'Somalia',
    'Spain',
    'Sudan',
    'Suriname',
    'Sweden',
    'Switzerland',
    'Syria',
    'Taiwan',
    'Tajikistan',
    'Tanzania',
    'Thailand',
    'Togo',
    'Tonga',
    'Tunisia',
    'Turkey',
    'Turkmenistan',
    'Tuvalu',
    'Uganda',
    'Ukraine',
    'Uruguay',
    'Uzbekistan',
    'Vanuatu',
    'Venezuela',
    'Vietnam',
    'Wales',
    'Yemen',
    'Zambia',
    'Zimbabwe',
]

# Short or alternate names mapped to one country in COUNTRIES.
ALIASES = {
    'us': 'United States',
    'usa': 'United States',
    'u.s.': 'United States',
    'u.s.a.': 'United States',
    'uk': 'United Kingdom',
    'u.k.': 'United Kingdom',
    'great britain': 'United Kingdom',
    'britain': 'United Kingdom',
    'czechia': 'Czech Republic',
    'republic of ireland': 'Ireland',
    'holland': 'Netherlands',
    'russian federation': 'Russia',
}

# Same countries, longest name first, so Niger is not taken out of Nigeria.
BY_LENGTH = sorted(COUNTRIES, key=len, reverse=True)

# Turn "USA" or "usa" into "United States", and leave an unknown name cleaned.
def canonical_country(name):
    # cleaned: the name with extra spaces removed.
    cleaned = re.sub(r"\s+", " ", name).strip()
    if not cleaned:
        return ""
    alias = ALIASES.get(cleaned.lower())
    if alias:
        return alias
    for country in COUNTRIES:
        if country.lower() == cleaned.lower():
            return country
    return cleaned


# Keep the first copy of each country and drop blanks.
def unique_countries(names):
    # seen: lowercase names already kept. countries: the unique list.
    seen = set()
    countries = []
    for name in names:
        country = canonical_country(name)
        if not country:
            continue
        key = country.lower()
        if key in seen:
            continue
        seen.add(key)
        countries.append(country)
    return countries


# Pull country words out of a holiday name. Finland Independence Day becomes Finland.
def extract_countries_from_name(name):
    # rest: the title after each country is removed. found: countries taken out of it.
    rest = re.sub(r"\s+", " ", name).strip()
    found = []
    changed = True
    while changed:
        changed = False
        for country in BY_LENGTH:
            pattern = re.compile(rf"(^|\s){re.escape(country)}(?=\s|$)", re.I)
            if not pattern.search(rest):
                continue
            found.append(country)
            rest = pattern.sub(" ", rest, count=1)
            rest = re.sub(r"\s+", " ", rest).strip()
            changed = True
            break
    return {"countries": unique_countries(found), "rest": rest}


# True when the country is already a whole word in the holiday name.
def name_includes_country(name, country):
    if not country:
        return False
    pattern = re.compile(rf"(^|\s){re.escape(country)}(?=\s|$)", re.I)
    return bool(pattern.search(name))
