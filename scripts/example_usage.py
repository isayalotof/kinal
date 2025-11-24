#!/usr/bin/env python3
"""
Example usage of the Surveillance Event System API
"""
import asyncio
import httpx
from datetime import datetime
import json

API_URL = "http://localhost:8000"


async def submit_single_event():
    """Example: Submit a single LINE_CROSS event"""
    print("\n" + "="*60)
    print("Example 1: Submit Single Event")
    print("="*60)

    event = {
        "date_time": datetime.utcnow().isoformat(),
        "type_log": "LINE_CROSS",
        "ip_cam": "192.168.1.100",
        "zone": "entrance",
        "in": 5,
        "out": 3,
        "direction": "in",
        "type_object": ["PERSON", "CAR"]
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{API_URL}/api/events/",
            json=event
        )

        print(f"Request: POST /api/events/")
        print(f"Event: {json.dumps(event, indent=2)}")
        print(f"\nResponse Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")


async def submit_batch_events():
    """Example: Submit batch of events"""
    print("\n" + "="*60)
    print("Example 2: Submit Batch of Events")
    print("="*60)

    batch = {
        "events": [
            {
                "date_time": datetime.utcnow().isoformat(),
                "type_log": "LINE_CROSS",
                "ip_cam": "192.168.1.100",
                "zone": "entrance",
                "in": 5,
                "out": 3,
                "direction": "in",
                "type_object": ["PERSON"]
            },
            {
                "date_time": datetime.utcnow().isoformat(),
                "type_log": "ZONE_CHECK",
                "ip_cam": "192.168.1.101",
                "from": 1,
                "to": 2,
                "objects": json.dumps({"count": 10})
            },
            {
                "date_time": datetime.utcnow().isoformat(),
                "type_log": "OBJECTS_COUNTER",
                "ip_cam": "192.168.1.102",
                "zone": "parking",
                "type_object": ["CAR", "TRUCK"]
            }
        ]
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{API_URL}/api/events/batch",
            json=batch
        )

        print(f"Request: POST /api/events/batch")
        print(f"Number of events: {len(batch['events'])}")
        print(f"\nResponse Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")


async def query_events():
    """Example: Query recent events"""
    print("\n" + "="*60)
    print("Example 3: Query Recent Events")
    print("="*60)

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{API_URL}/api/events/",
            params={"limit": 5}
        )

        print(f"Request: GET /api/events/?limit=5")
        print(f"\nResponse Status: {response.status_code}")

        data = response.json()
        print(f"Total events returned: {data.get('count', 0)}")

        if data.get('events'):
            print("\nFirst event:")
            print(json.dumps(data['events'][0], indent=2))


async def query_filtered_events():
    """Example: Query events with filters"""
    print("\n" + "="*60)
    print("Example 4: Query Filtered Events")
    print("="*60)

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{API_URL}/api/events/",
            params={
                "camera_ip": "192.168.1.100",
                "event_type": "LINE_CROSS",
                "limit": 10
            }
        )

        print(f"Request: GET /api/events/")
        print(f"Filters: camera_ip=192.168.1.100, event_type=LINE_CROSS, limit=10")
        print(f"\nResponse Status: {response.status_code}")

        data = response.json()
        print(f"Total events returned: {data.get('count', 0)}")


async def get_statistics():
    """Example: Get event statistics"""
    print("\n" + "="*60)
    print("Example 5: Get Event Statistics")
    print("="*60)

    async with httpx.AsyncClient() as client:
        response = await client.get(f"{API_URL}/api/events/stats")

        print(f"Request: GET /api/events/stats")
        print(f"\nResponse Status: {response.status_code}")
        print(f"Statistics: {json.dumps(response.json(), indent=2)}")


async def get_queue_stats():
    """Example: Get queue statistics"""
    print("\n" + "="*60)
    print("Example 6: Get Queue Statistics")
    print("="*60)

    async with httpx.AsyncClient() as client:
        response = await client.get(f"{API_URL}/api/events/queue/stats")

        print(f"Request: GET /api/events/queue/stats")
        print(f"\nResponse Status: {response.status_code}")
        print(f"Queue Stats: {json.dumps(response.json(), indent=2)}")


async def check_health():
    """Example: Check system health"""
    print("\n" + "="*60)
    print("Example 7: Check System Health")
    print("="*60)

    async with httpx.AsyncClient() as client:
        # Basic health
        response = await client.get(f"{API_URL}/health")
        print(f"Request: GET /health")
        print(f"Response: {json.dumps(response.json(), indent=2)}")

        # Detailed health
        response = await client.get(f"{API_URL}/health/detailed")
        print(f"\nRequest: GET /health/detailed")
        print(f"Response: {json.dumps(response.json(), indent=2)}")


async def main():
    """Run all examples"""
    print("\n" + "="*60)
    print("Surveillance Event System - API Examples")
    print("="*60)
    print(f"API URL: {API_URL}")

    try:
        # Check if API is available
        async with httpx.AsyncClient() as client:
            await client.get(f"{API_URL}/health")

        # Run examples
        await check_health()
        await submit_single_event()
        await submit_batch_events()

        # Wait a bit for events to be processed
        print("\nWaiting 3 seconds for events to be processed...")
        await asyncio.sleep(3)

        await query_events()
        await query_filtered_events()
        await get_statistics()
        await get_queue_stats()

        print("\n" + "="*60)
        print("All examples completed!")
        print("="*60 + "\n")

    except httpx.ConnectError:
        print(f"\n✗ Could not connect to API at {API_URL}")
        print("Please make sure the services are running:")
        print("  make up")
        print("  # or")
        print("  docker-compose up -d")


if __name__ == "__main__":
    asyncio.run(main())
