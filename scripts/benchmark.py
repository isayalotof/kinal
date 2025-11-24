#!/usr/bin/env python3
"""
Simple benchmark script for testing event ingestion performance
"""
import asyncio
import httpx
import time
from datetime import datetime
import random

API_URL = "http://localhost:8000"
NUM_EVENTS = 1000
BATCH_SIZE = 100
CONCURRENT_REQUESTS = 10


def generate_event():
    """Generate a random camera event"""
    return {
        "date_time": datetime.utcnow().isoformat(),
        "type_log": random.choice(["LINE_CROSS", "ZONE_CHECK", "CLUSTER_CHECK", "OBJECTS_COUNTER"]),
        "ip_cam": f"192.168.1.{random.randint(100, 110)}",
        "zone": f"zone_{random.randint(1, 5)}",
        "in": random.randint(0, 10),
        "out": random.randint(0, 10),
        "direction": random.choice(["in", "out"]),
        "type_object": random.sample(["PERSON", "CAR", "TRUCK"], k=random.randint(1, 2))
    }


async def send_single_event(client: httpx.AsyncClient):
    """Send a single event"""
    event = generate_event()
    response = await client.post(f"{API_URL}/api/events/", json=event)
    return response.status_code == 200


async def send_batch_events(client: httpx.AsyncClient, batch_size: int):
    """Send a batch of events"""
    events = [generate_event() for _ in range(batch_size)]
    batch = {"events": events}
    response = await client.post(f"{API_URL}/api/events/batch", json=batch)
    return response.status_code == 200


async def benchmark_single_events():
    """Benchmark single event submission"""
    print(f"\n{'='*60}")
    print(f"Benchmarking single event submission ({NUM_EVENTS} events)")
    print(f"{'='*60}")

    async with httpx.AsyncClient(timeout=30.0) as client:
        start_time = time.time()

        tasks = [send_single_event(client) for _ in range(NUM_EVENTS)]
        results = await asyncio.gather(*tasks)

        end_time = time.time()
        duration = end_time - start_time

        success_count = sum(results)
        throughput = NUM_EVENTS / duration

        print(f"Total events: {NUM_EVENTS}")
        print(f"Successful: {success_count}")
        print(f"Duration: {duration:.2f} seconds")
        print(f"Throughput: {throughput:.2f} events/sec")
        print(f"Average latency: {(duration / NUM_EVENTS) * 1000:.2f} ms/event")


async def benchmark_batch_events():
    """Benchmark batch event submission"""
    print(f"\n{'='*60}")
    print(f"Benchmarking batch event submission ({NUM_EVENTS} events in batches of {BATCH_SIZE})")
    print(f"{'='*60}")

    num_batches = NUM_EVENTS // BATCH_SIZE

    async with httpx.AsyncClient(timeout=30.0) as client:
        start_time = time.time()

        tasks = [send_batch_events(client, BATCH_SIZE) for _ in range(num_batches)]
        results = await asyncio.gather(*tasks)

        end_time = time.time()
        duration = end_time - start_time

        success_count = sum(results)
        total_events = success_count * BATCH_SIZE
        throughput = total_events / duration

        print(f"Total batches: {num_batches}")
        print(f"Successful batches: {success_count}")
        print(f"Total events: {total_events}")
        print(f"Duration: {duration:.2f} seconds")
        print(f"Throughput: {throughput:.2f} events/sec")
        print(f"Average latency: {(duration / num_batches) * 1000:.2f} ms/batch")


async def benchmark_concurrent_batches():
    """Benchmark concurrent batch submissions"""
    print(f"\n{'='*60}")
    print(f"Benchmarking concurrent batches ({CONCURRENT_REQUESTS} concurrent requests)")
    print(f"{'='*60}")

    async with httpx.AsyncClient(timeout=30.0) as client:
        start_time = time.time()

        tasks = [
            send_batch_events(client, BATCH_SIZE)
            for _ in range(CONCURRENT_REQUESTS)
        ]
        results = await asyncio.gather(*tasks)

        end_time = time.time()
        duration = end_time - start_time

        success_count = sum(results)
        total_events = success_count * BATCH_SIZE
        throughput = total_events / duration

        print(f"Concurrent requests: {CONCURRENT_REQUESTS}")
        print(f"Successful requests: {success_count}")
        print(f"Total events: {total_events}")
        print(f"Duration: {duration:.2f} seconds")
        print(f"Throughput: {throughput:.2f} events/sec")


async def check_health():
    """Check API health before benchmarking"""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(f"{API_URL}/health")
            if response.status_code == 200:
                print(f"✓ API is healthy")
                return True
            else:
                print(f"✗ API returned status {response.status_code}")
                return False
        except Exception as e:
            print(f"✗ Failed to connect to API: {e}")
            return False


async def main():
    """Main benchmark function"""
    print("\nSurveillance Event System - Benchmark")
    print(f"API URL: {API_URL}")

    # Check health
    if not await check_health():
        print("\nAPI is not available. Please start the services first.")
        print("Run: make up")
        return

    # Run benchmarks
    await benchmark_single_events()
    await asyncio.sleep(2)

    await benchmark_batch_events()
    await asyncio.sleep(2)

    await benchmark_concurrent_batches()

    print(f"\n{'='*60}")
    print("Benchmark completed!")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    asyncio.run(main())
