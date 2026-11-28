
import requests
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Travel Planning Tools")


# TOOL 1: DESTINATION SEARCH
@mcp.tool()
def search_destinations(destination: str) -> dict:
    """Find geographically relevant tourist places around a destination."""

    # STEP 1: Find destination coordinates
    geo_url = "https://geocoding-api.open-meteo.com/v1/search"

    geo_response = requests.get(
        geo_url,
        params={
            "name": destination,
            "count": 5,
            "language": "en",
            "format": "json"
        },
        timeout=15
    )

    geo_response.raise_for_status()

    locations = geo_response.json().get("results", [])

    if not locations:
        return {
            "destination": destination,
            "error": "Destination not found",
            "attractions": []
        }

    # Prefer a matching city/town name
    location = next(
        (item for item in locations
         if item["name"].lower() == destination.lower()),
        locations[0]
    )

    latitude = location["latitude"]
    longitude = location["longitude"]

    # STEP 2: Search Wikipedia geographically
    wiki_url = "https://en.wikipedia.org/w/api.php"

    params = {
        "action": "query",
        "list": "geosearch",
        "gscoord": f"{latitude}|{longitude}",
        "gsradius": 10000,
        "gsrlimit": 50,
        "format": "json"
    }

    response = requests.get(
        wiki_url,
        params=params,
        headers={
            "User-Agent": "AITravelPlanningAgent/1.0 (travel planning project)"
        },
        timeout=15
    )

    response.raise_for_status()

    nearby_pages = response.json().get(
        "query", {}
    ).get("geosearch", [])

    if not nearby_pages:
        return {
            "destination": destination,
            "attractions": [],
            "message": "No nearby Wikipedia places found."
        }

    # STEP 3: Get descriptions for nearby articles
    page_ids = [
        str(page["pageid"]) for page in nearby_pages
    ]

    details_response = requests.get(
        wiki_url,
        params={
            "action": "query",
            "pageids": "|".join(page_ids),
            "prop": "extracts",
            "exintro": True,
            "explaintext": True,
            "format": "json"
        },
        headers={
            "User-Agent": "AITravelPlanningAgent/1.0 (travel planning project)"
        },
        timeout=15
    )

    details_response.raise_for_status()

    pages = details_response.json().get(
        "query", {}
    ).get("pages", {})

    # STEP 4: Keep likely tourist attractions
    keywords = [
        "lake", "waterfall", "falls", "garden",
        "park", "peak", "hill", "viewpoint",
        "dam", "museum", "temple", "sanctuary",
        "reserve", "forest", "botanical",
        "rose garden", "wildlife", "beach",
        "fort", "national park", "valley"
    ]

    attractions = []

    for nearby in nearby_pages:

        page = pages.get(str(nearby["pageid"]), {})

        title = page.get("title", "")
        description = page.get("extract", "")

        text = (title + " " + description).lower()

        # Exclude the destination's own general article
        if title.lower() == destination.lower():
            continue

        # Keep likely tourist-related places
        if any(word in text for word in keywords):

            attractions.append({
                "name": title,
                "description": description[:500],
                "distance_km": round(
                    nearby["dist"] / 1000, 2
                ),
                "url": (
                    "https://en.wikipedia.org/?curid="
                    + str(nearby["pageid"])
                )
            })

    return {
        "destination": destination,
        "location": location.get("name"),
        "country": location.get("country"),
        "search_radius_km": 10,
        "attractions": attractions[:15],
        "message": (
            "Nearby geographically relevant Wikipedia articles found."
            if attractions
            else "No likely tourist attractions found nearby."
        )
    }



# TOOL 2: WEATHER INFORMATION
@mcp.tool()
def get_weather(city: str) -> dict:
    """Get current weather and a seven-day weather forecast for a city."""

    geo_url = "https://geocoding-api.open-meteo.com/v1/search"

    geo_response = requests.get(
        geo_url,
        params={
            "name": city,
            "count": 1,
            "language": "en",
            "format": "json"
        },
        timeout=15
    )

    geo_response.raise_for_status()

    locations = geo_response.json().get("results", [])

    if not locations:
        return {"error": "City not found"}

    location = locations[0]

    latitude = location["latitude"]
    longitude = location["longitude"]

    weather_url = "https://api.open-meteo.com/v1/forecast"

    weather_response = requests.get(
        weather_url,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,precipitation",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "forecast_days": 7,
            "timezone": "auto"
        },
        timeout=15
    )

    weather_response.raise_for_status()

    data = weather_response.json()

    return {
        "city": location["name"],
        "country": location.get("country", ""),
        "current_weather": data.get("current", {}),
        "weather_forecast": data.get("daily", {})
    }


# TOOL 3: BUDGET CALCULATOR
@mcp.tool()
def calculate_budget(
    people: int,
    days: int,
    transport_cost: float,
    hotel_per_night: float,
    food_per_person_per_day: float,
    sightseeing_per_person: float,
    total_budget: float
) -> dict:
    """Calculate travel expenses and check whether the trip is within budget."""

    if people < 1 or days < 1:
        return {"error": "People and days must be at least 1"}

    costs = [
        transport_cost,
        hotel_per_night,
        food_per_person_per_day,
        sightseeing_per_person,
        total_budget
    ]

    if any(cost < 0 for cost in costs):
        return {"error": "Costs and budget cannot be negative"}

    transport = transport_cost

    accommodation = hotel_per_night * max(days - 1, 0)

    food = food_per_person_per_day * people * days

    sightseeing = sightseeing_per_person * people

    total = transport + accommodation + food + sightseeing

    remaining_budget = total_budget - total

    within_budget = total <= total_budget

    return {
        "number_of_people": people,
        "number_of_days": days,
        "transport_cost": transport,
        "accommodation_cost": accommodation,
        "food_cost": food,
        "sightseeing_cost": sightseeing,
        "total_estimated_cost": total,
        "total_budget": total_budget,
        "remaining_budget": remaining_budget,
        "within_budget": within_budget,
        "message": (
            "Trip is within budget"
            if within_budget
            else "Trip exceeds the available budget"
        )
    }


# TOOL 4: ITINERARY GENERATOR

# TOOL 4: ITINERARY GENERATOR
@mcp.tool()
def generate_itinerary(
    destination: str,
    days: int,
    attractions: list[str],
    interests: str
) -> dict:
    """Create an organized day-wise itinerary using verified attractions."""

    if days < 1:
        return {"error": "Number of days must be at least 1"}

    if not attractions:
        return {
            "destination": destination,
            "error": "No verified attractions were found.",
            "itinerary": []
        }

    # Remove duplicate attraction names
    unique_attractions = list(dict.fromkeys(attractions))

    # Distribute attractions evenly across travel days
    itinerary = []

    for day in range(days):

        start = (day * len(unique_attractions)) // days
        end = ((day + 1) * len(unique_attractions)) // days

        daily_places = unique_attractions[start:end]

        itinerary.append({
            "day": day + 1,
            "destination": destination,
            "places_to_visit": daily_places,
            "interests": interests,
            "instruction": (
                "Suggest activities only at the listed places. "
                "Do not invent additional attractions."
                if daily_places
                else "No verified attraction is assigned to this day. "
                     "Do not invent places."
            )
        })

    return {
        "destination": destination,
        "number_of_days": days,
        "interests": interests,
        "itinerary": itinerary
    }


# START MCP SERVER
if __name__ == "__main__":
    mcp.run(transport="stdio")
