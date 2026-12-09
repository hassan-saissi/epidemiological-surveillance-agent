
def fetch_who_data():
    """Simulate epidemiological data from WHO."""

    return [
        {
            "source": "WHO",
            "disease": "Influenza",
            "country": "Morocco",
            "country_code": "MA",
            "region": "Casablanca",
            "date": "2026-11-01",
            "cases": 120
        },
        {
            "source": "WHO",
            "disease": "Influenza",
            "country": "Morocco",
            "country_code": "MA",
            "region": "Casablanca",
            "date": "2026-11-08",
            "cases": 145
        }
    ]


def fetch_ecdc_data():
    """Simulate epidemiological data from ECDC."""

    return [
        {
            "source": "ECDC",
            "disease": "Influenza",
            "country": "Spain",
            "country_code": "ES",
            "region": "Madrid",
            "date": "2026-11-01",
            "cases": 90
        },
        {
            "source": "ECDC",
            "disease": "Influenza",
            "country": "Spain",
            "country_code": "ES",
            "region": "Madrid",
            "date": "2026-11-08",
            "cases": 135
        }
    ]


def fetch_hdx_data():
    """Simulate contextual epidemiological data from HDX."""

    return [
        {
            "source": "HDX",
            "disease": "Influenza",
            "country": "Morocco",
            "country_code": "MA",
            "region": "Rabat",
            "date": "2026-11-08",
            "cases": 75
        }
    ]


def fetch_all_sources():
    """Collect records from all simulated sources."""

    return (
        fetch_who_data()
        + fetch_ecdc_data()
        + fetch_hdx_data()
    )


if __name__ == "__main__":
    print(fetch_all_sources())
