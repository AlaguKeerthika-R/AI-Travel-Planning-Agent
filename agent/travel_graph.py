
import os
import sys
import re
import json
import asyncio
from pathlib import Path
from typing import TypedDict, Any

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from langchain_mcp_adapters.client import MultiServerMCPClient

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
SERVER_PATH = BASE_DIR / "mcp_server" / "travel_tools.py"

model = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0.1
)


class TravelState(TypedDict, total=False):
    request: str
    requirements: dict
    attractions: Any
    weather: Any
    budget: Any
    itinerary: Any
    final_plan: str


async def create_graph():

    client = MultiServerMCPClient({
        "travel": {
            "transport": "stdio",
            "command": sys.executable,
            "args": [str(SERVER_PATH)]
        }
    })

    tools = await client.get_tools()
    tool_map = {tool.name: tool for tool in tools}

    print("\nMCP SERVER CONNECTED!")
    print("Available Tools:")

    for tool in tools:
        print("-", tool.name)

    async def extract_requirements(state: TravelState):

        print("\nSTEP 1: Understanding travel requirements...")

        response = await model.ainvoke([
            ("system", """
Extract travel details from the user's request.

Return ONLY a valid JSON object.

Required keys:
destination, starting_city, days, people, budget, interests,
start_date, end_date.

Rules:
- days, people and budget must be numbers.
- starting_city should be "Not provided" if missing.
- interests should be a list of strings.
- start_date and end_date should be strings or "Not provided".
- Use reasonable defaults only for missing details:
  days = 2, people = 1, budget = 10000.
- Do not include Markdown or explanations.
"""),
            ("user", state["request"])
        ])

        raw = response.content
        match = re.search(r"\{.*\}", raw, re.DOTALL)

        if not match:
            raise ValueError("Could not understand travel requirements. Please try again.")

        details = json.loads(match.group())

        details["days"] = int(details.get("days", 2))
        details["people"] = int(details.get("people", 1))
        details["budget"] = float(details.get("budget", 10000))

        if not isinstance(details.get("interests"), list):
            details["interests"] = [str(details.get("interests", "General sightseeing"))]

        print("Destination:", details["destination"])
        print("Starting city:", details["starting_city"])
        print("Days:", details["days"])
        print("People:", details["people"])
        print("Budget:", details["budget"])

        return {"requirements": details}

    async def search_attractions(state: TravelState):

        print("\nSTEP 2: Calling search_destinations...")

        destination = state["requirements"]["destination"]

        result = await tool_map["search_destinations"].ainvoke({
            "destination": destination
        })

        print("search_destinations completed.")

        return {"attractions": result}

    async def check_weather(state: TravelState):

        print("\nSTEP 3: Calling get_weather...")

        destination = state["requirements"]["destination"]

        result = await tool_map["get_weather"].ainvoke({
            "city": destination
        })

        print("get_weather completed.")

        return {"weather": result}

    async def calculate_trip_budget(state: TravelState):

        print("\nSTEP 4: Calling calculate_budget...")

        details = state["requirements"]

        people = int(details["people"])
        days = int(details["days"])

        starting_city = details["starting_city"].lower()
        destination = details["destination"].lower()

        # Approximate transport cost assumptions in rupees
        if "coimbatore" in starting_city and "ooty" in destination:
            transport_cost = 3000
        else:
            transport_cost = 5000

        result = await tool_map["calculate_budget"].ainvoke({
            "people": people,
            "days": days,
            "transport_cost": transport_cost,
            "hotel_per_night": 2000,
            "food_per_person_per_day": 300,
            "sightseeing_per_person": 500,
            "total_budget": float(details["budget"])
        })

        print("calculate_budget completed.")

        return {"budget": result}

    async def create_itinerary(state: TravelState):

        print("\nSTEP 5: Calling generate_itinerary...")

        details = state["requirements"]
        search_result = state["attractions"]

        attraction_list = []

        if isinstance(search_result, dict):
            attraction_list = search_result.get("attractions", [])

        attraction_names = [
            item["name"]
            for item in attraction_list
            if isinstance(item, dict) and item.get("name")
        ]

        # Do not generate an itinerary using unverified places
        if not attraction_names:

            print("No verified attractions found.")

            return {
                "itinerary": {
                    "error": "No verified attractions were found.",
                    "itinerary": []
                }
            }

        # Convert interests list into a string for the MCP tool
        interests = ", ".join(
            str(item) for item in details["interests"]
        )

        result = await tool_map["generate_itinerary"].ainvoke({
            "destination": details["destination"],
            "days": int(details["days"]),
            "attractions": attraction_names,
            "interests": interests
        })

        print("generate_itinerary completed.")

        return {"itinerary": result}

    
    async def create_final_plan(state: TravelState):

        print("\nSTEP 6: Preparing your final travel plan...")

        information = {
            "requirements": state["requirements"],
            "attractions": state["attractions"],
            "weather": state["weather"],
            "budget": state["budget"],
            "itinerary": state["itinerary"]
        }

        response = await model.ainvoke([
            ("system", """
You are a professional AI travel planner.

Create a detailed, time-based, day-wise travel itinerary.

Use the following format:

1. TRAVEL OVERVIEW
- Destination
- Starting city
- Travel dates
- Number of days
- Number of travellers
- Total budget

2. VERIFIED ATTRACTIONS
List the places returned by the search tool.
Use their descriptions and distances when available.

3. DAY-WISE ITINERARY WITH TIMINGS

For EVERY travel day, create a schedule in this format:

| Time | Activity | Place | Details |
|------|----------|-------|---------|
| 6:00 AM - 7:00 AM | Departure / Morning routine | Starting location | Details |
| 7:00 AM - 8:00 AM | Breakfast | Restaurant / hotel | Breakfast break |
| 8:00 AM - 10:00 AM | Sightseeing | Verified attraction | Details |
| 10:00 AM - 12:00 PM | Sightseeing | Verified attraction | Details |
| 12:00 PM - 1:00 PM | Lunch | Nearby area | Lunch break |
| 1:00 PM - 3:00 PM | Sightseeing | Verified attraction | Details |
| 3:00 PM - 4:00 PM | Rest / Refreshments | Nearby area | Relax |
| 4:00 PM - 6:00 PM | Evening visit | Verified attraction | Details |
| 6:00 PM - 7:00 PM | Return to hotel | Hotel | Rest |
| 7:00 PM onwards | Dinner | Hotel / nearby area | Dinner |

IMPORTANT:
- Create schedules for all requested days.
- Use only attractions returned by the search tool.
- Do not invent attraction names.
- Do not claim an activity such as boating or trekking is available unless supported by the data.
- Do not invent opening hours or exact travel durations.
- Time slots are suggested planning estimates, not confirmed operating hours.
- Include suitable meal and rest breaks.
- On Day 1, include travel from the starting city to the destination.
- On the final day, include checkout and return journey where appropriate.
- Do not repeat attractions.
- If there are insufficient verified attractions, show free time, relaxation or hotel rest instead of inventing places.
- Do not assign places from other towns to the destination.

4. WEATHER INFORMATION
Summarize the weather tool results.
Mention that the forecast is not guaranteed for future travel dates.

5. BUDGET BREAKDOWN
Show:
- Transport
- Accommodation
- Food
- Sightseeing
- Total estimated cost
- Remaining budget
- Whether the trip is within budget.

Use exact figures from the budget tool. Do not change them.

6. TRAVEL TIPS
Give practical suggestions.

Use clear headings, tables and simple professional language.
All costs must be labelled as estimates.
"""),
            ("user", json.dumps(
                information,
                ensure_ascii=False,
                default=str
            ))
        ])

        return {"final_plan": response.content}

async def main():

    print("\n===== AI TRAVEL PLANNING AGENT =====")

    request = input("\nEnter your travel requirements: ")

    graph = await create_graph()

    result = await graph.ainvoke(
        {"request": request},
        config={"recursion_limit": 20}
    )

    print("\n===== YOUR TRAVEL PLAN =====\n")
    print(result["final_plan"])


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except Exception as e:
        print("\nERROR:", e)
