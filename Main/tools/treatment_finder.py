import requests
import json
from langchain_core.tools import tool
from typing import Optional, Tuple

def geocode_location(location: str) -> Optional[Tuple[float, float]]:
    """
    Geocode a location string to latitude and longitude using Nominatim (OpenStreetMap).
    Returns (lat, lon) tuple or None if geocoding fails.
    """
    try:
        # Use Nominatim geocoding service (free, no API key required)
        geocode_url = "https://nominatim.openstreetmap.org/search"
        params = {
            "q": location,
            "format": "json",
            "limit": 1,
            "addressdetails": 1
        }
        headers = {
            "User-Agent": "TreatmentFinder/1.0"  # Required by Nominatim
        }

        print(f"[TREATMENT_FINDER] Geocoding location: '{location}'")
        response = requests.get(geocode_url, params=params, headers=headers, timeout=10)

        if response.status_code == 200:
            data = response.json()
            if data and len(data) > 0:
                lat = float(data[0]["lat"])
                lon = float(data[0]["lon"])
                print(f"[TREATMENT_FINDER] Geocoded to coordinates: {lat}, {lon}")
                return (lat, lon)

        print(f"[TREATMENT_FINDER] Geocoding failed for: '{location}'")
        return None
    except Exception as e:
        print(f"[TREATMENT_FINDER] Geocoding error: {str(e)}")
        return None

def parse_location(location: str) -> Optional[Tuple[float, float]]:
    """
    Parse location input and return coordinates (lat, lon).
    Handles: coordinates directly, zip codes, city names, city/state, state abbreviations.
    """
    location = location.strip()
    print(f"[TREATMENT_FINDER] Received location request: '{location}'")

    # Check if it's already coordinates (format: "lat,lon" or "lat, lon")
    if "," in location:
        parts = [p.strip() for p in location.split(",")]
        if len(parts) == 2:
            try:
                lat = float(parts[0])
                lon = float(parts[1])
                # Validate reasonable coordinate ranges
                if -90 <= lat <= 90 and -180 <= lon <= 180:
                    print(f"[TREATMENT_FINDER] Using provided coordinates: {lat}, {lon}")
                    return (lat, lon)
            except ValueError:
                pass  # Not coordinates, continue to geocoding

    # Geocode the location
    return geocode_location(location)

@tool
def find_treatment_resources(location: str, distance_miles: float = 25.0):
    """
    Finds the closest mental health and substance use treatment resources based on user's location.
    Location can be provided as:
    - Coordinates: "latitude,longitude" (e.g., "39.141375,-77.203552")
    - Zip code: "10001"
    - City name: "New York"
    - City, State: "New York, NY"
    - State abbreviation: "NY"

    distance_miles: Search radius in miles (default: 25 miles, max recommended: 50 miles)
    Returns a list of nearby treatment facilities with their contact information.
    """
    try:
        # Base API URL for findtreatment.gov SAMHSA API
        base_url = "https://findtreatment.gov/locator/exportsAsJson/v2"

        # Parse location to get coordinates
        coords = parse_location(location)
        if coords is None:
            return f"Error: Could not determine coordinates for location '{location}'. Please provide coordinates in 'latitude,longitude' format (e.g., '39.141375,-77.203552') or a valid address."

        lat, lon = coords

        # Convert miles to meters (API uses meters)
        distance_meters = distance_miles * 1609.34

        # Build API parameters - use distance-based search (limitType=2)
        params = {
            "sAddr": f"{lat},{lon}",
            "limitType": 2,  # Distance-based search
            "limitValue": distance_meters,
            "pageSize": 100,
            "page": 1,
            "sort": 0
        }

        print(f"[TREATMENT_FINDER] Calling API: {base_url}")
        print(f"[TREATMENT_FINDER] Request parameters: {params}")

        # Make API request
        headers = {"Accept": "application/json"}
        response = requests.get(base_url, params=params, headers=headers, timeout=30)

        print(f"[TREATMENT_FINDER] API Response Status: {response.status_code}")

        if response.status_code != 200:
            print(f"[TREATMENT_FINDER] Error: API returned status {response.status_code}")
            print(f"[TREATMENT_FINDER] Response text (first 500 chars): {response.text[:500]}")
            return f"Error: Unable to retrieve treatment resources. API returned status code {response.status_code}."

        # Parse JSON response
        try:
            data = response.json()
        except json.JSONDecodeError as e:
            print(f"[TREATMENT_FINDER] JSON decode error: {str(e)}")
            print(f"[TREATMENT_FINDER] Response text (first 500 chars): {response.text[:500]}")
            return f"Error: Invalid JSON response from API. {str(e)}"

        # Log raw response summary
        print(f"[TREATMENT_FINDER] Response received successfully")
        if isinstance(data, dict):
            print(f"[TREATMENT_FINDER] Response type: dict with keys: {list(data.keys())[:10]}")
            # Print a sample of the response structure
            sample_str = json.dumps(data, indent=2)[:1000]  # First 1000 chars
            print(f"[TREATMENT_FINDER] Raw response sample:\n{sample_str}...")
        elif isinstance(data, list):
            print(f"[TREATMENT_FINDER] Response type: list with {len(data)} items")
            if len(data) > 0:
                # Print first item as sample
                sample_str = json.dumps(data[0], indent=2)[:1000]  # First 1000 chars
                print(f"[TREATMENT_FINDER] First facility sample:\n{sample_str}...")
        else:
            print(f"[TREATMENT_FINDER] Response type: {type(data)}")
            print(f"[TREATMENT_FINDER] Raw response (first 500 chars): {str(data)[:500]}")

        # Handle different response formats - API returns dict with "rows" key containing facilities
        if isinstance(data, dict):
            # API returns: {"page": 1, "totalPages": 1, "recordCount": 60, "rows": [...]}
            facilities = data.get("rows", data.get("data", data.get("facilities", data.get("results", []))))
            print(f"[TREATMENT_FINDER] Extracted {len(facilities)} facilities from dict response")
            if "recordCount" in data:
                print(f"[TREATMENT_FINDER] Total record count: {data.get('recordCount')}")
        elif isinstance(data, list):
            facilities = data
            print(f"[TREATMENT_FINDER] Using list response directly: {len(facilities)} facilities")
        else:
            print(f"[TREATMENT_FINDER] Unexpected response format: {type(data)}")
            return "Error: Unexpected response format from API."

        if not facilities:
            print(f"[TREATMENT_FINDER] No facilities found for location: {location}")
            return f"No treatment facilities found within {distance_miles} miles of {location}. Please try a different location or increase the search radius."

        print(f"[TREATMENT_FINDER] Processing {len(facilities)} facilities, limiting to top 10")

        # Format results - limit to top 10 closest
        results = []
        # Use recordCount if available (total across all pages), otherwise use current page count
        total_count = data.get("recordCount", len(facilities)) if isinstance(data, dict) else len(facilities)
        if total_count > len(facilities):
            results.append(f"Found {total_count} treatment resource(s) within {distance_miles} miles of {location} (showing first {len(facilities)}):\n")
        else:
            results.append(f"Found {len(facilities)} treatment resource(s) within {distance_miles} miles of {location}:\n")

        for i, facility in enumerate(facilities[:10], 1):  # Limit to top 10
            # Extract facility name - API uses name1 and name2
            name1 = facility.get("name1", facility.get("name", facility.get("facilityName", "")))
            name2 = facility.get("name2", "")
            if name2:
                name = f"{name1} - {name2}".strip(" -")
            else:
                name = name1 if name1 else "Unknown Facility"

            # Extract address - API uses street1, street2, city, state, zip directly
            street1 = facility.get("street1", facility.get("street", ""))
            street2 = facility.get("street2", "")
            city = facility.get("city", "")
            state = facility.get("state", "")
            zip_code = facility.get("zip", "")

            # Build full address
            address_parts = []
            if street1:
                address_parts.append(street1)
            if street2:
                address_parts.append(street2)
            if city:
                address_parts.append(city)
            if state:
                address_parts.append(state)
            if zip_code:
                address_parts.append(zip_code)

            full_address = ", ".join(address_parts) if address_parts else "Address not available"

            # Get phone
            phone = facility.get("phone", facility.get("phoneNumber", "Phone not available"))

            # Get services - API returns array of objects with f1, f2, f3 fields
            services = facility.get("services", [])
            service_descriptions = []
            if services and isinstance(services, list):
                for service in services:
                    if isinstance(service, dict):
                        # f3 contains the description, f2 contains the code
                        desc = service.get("f3", service.get("f2", ""))
                        if desc:
                            service_descriptions.append(desc)

            # Also check for typeFacility
            facility_type = facility.get("typeFacility", "")
            if facility_type:
                service_descriptions.append(f"Type: {facility_type}")

            # Get distance if available
            distance = facility.get("miles", "")
            distance_str = f" ({distance} miles away)" if distance else ""

            services_str = "; ".join(service_descriptions[:3]) if service_descriptions else "Services available"

            results.append(f"{i}. {name}{distance_str}")
            results.append(f"   Address: {full_address}")
            results.append(f"   Phone: {phone}")
            if service_descriptions:
                results.append(f"   Services: {services_str}")
            results.append("")

        # Show remaining count message
        if total_count > 10:
            remaining = total_count - 10
            results.append(f"... and {remaining} more facilities. Visit findtreatment.gov for complete listings.")

        formatted_result = "\n".join(results)
        print(f"[TREATMENT_FINDER] Formatted result length: {len(formatted_result)} characters")
        print(f"[TREATMENT_FINDER] Returning formatted results to user")

        return formatted_result

    except requests.exceptions.RequestException as e:
        print(f"[TREATMENT_FINDER] RequestException occurred: {str(e)}")
        return f"Error connecting to treatment resource API: {str(e)}"
    except Exception as e:
        print(f"[TREATMENT_FINDER] Unexpected error: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        return f"Error finding treatment resources: {str(e)}"

