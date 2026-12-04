
import httpx
import numpy as np
import pandas as pd

from pathlib import Path
from time import perf_counter
from concurrent.futures import ThreadPoolExecutor


URL = "http://127.0.0.1:8000/api/valuation"

TOTAL_REQUESTS = 20

CONCURRENCY_LEVELS = [1, 2, 4, 8]

PAYLOAD = {
    "cusip_id": "53117CAT9",
    "valuation_date": "2025-04-01",
    "confidence": 95
}

Path("benchmarks").mkdir(exist_ok=True)


def send_request(client):

    start = perf_counter()

    try:

        response = client.post(
            URL,
            json=PAYLOAD
        )

        response.raise_for_status()

        data = response.json()

        if data["status"] != "success":

            raise ValueError(
                "Valuation unsuccessful"
            )

        if not np.isclose(
            data["estimated_price"],
            91.09029,
            atol=0.001,
            rtol=0
        ):

            raise ValueError(
                "Unexpected valuation result"
            )

        return {
            "success": True,
            "latency_ms": (
                perf_counter() - start
            ) * 1000,
            "price": data["estimated_price"]
        }

    except Exception as error:

        return {
            "success": False,
            "latency_ms": (
                perf_counter() - start
            ) * 1000,
            "error": str(error)
        }


print("=" * 60)
print("API PERFORMANCE BENCHMARK")
print("=" * 60)

reports = []

with httpx.Client(timeout=60.0) as client:

    print("\nChecking backend availability...")

    health = client.get(
        "http://127.0.0.1:8000/api/health"
    )

    health.raise_for_status()

    print(health.json())

    print("\nWarming up valuation engine...")

    for _ in range(3):

        result = send_request(client)

        if not result["success"]:

            raise RuntimeError(result["error"])

    print("Warm-up completed.")

    for workers in CONCURRENCY_LEVELS:

        print("\nConcurrency level:", workers)

        start = perf_counter()

        with ThreadPoolExecutor(
            max_workers=workers
        ) as executor:

            results = list(
                executor.map(
                    lambda _: send_request(client),
                    range(TOTAL_REQUESTS)
                )
            )

        elapsed = perf_counter() - start

        successful = [
            result for result in results
            if result["success"]
        ]

        failures = len(results) - len(successful)

        latencies = np.array([
            result["latency_ms"]
            for result in successful
        ])

        report = {
            "concurrency": workers,
            "requests": TOTAL_REQUESTS,
            "successful": len(successful),
            "failed": failures,
            "success_rate_percent": (
                100 * len(successful)
                / TOTAL_REQUESTS
            ),
            "mean_latency_ms": (
                latencies.mean()
                if len(latencies) else np.nan
            ),
            "p50_latency_ms": (
                np.percentile(latencies, 50)
                if len(latencies) else np.nan
            ),
            "p95_latency_ms": (
                np.percentile(latencies, 95)
                if len(latencies) else np.nan
            ),
            "max_latency_ms": (
                latencies.max()
                if len(latencies) else np.nan
            ),
            "requests_per_second": (
                len(successful) / elapsed
            ),
            "total_time_seconds": elapsed
        }

        reports.append(report)

        print("Successful requests:", len(successful))
        print("Failed requests:", failures)

        print(
            "Mean latency (ms):",
            round(report["mean_latency_ms"], 2)
        )

        print(
            "P95 latency (ms):",
            round(report["p95_latency_ms"], 2)
        )

        print(
            "Requests per second:",
            round(report["requests_per_second"], 2)
        )

        for result in results:

            if not result["success"]:

                print("Error:", result["error"])


report_df = pd.DataFrame(reports)

print("\n" + "=" * 60)
print("API BENCHMARK SUMMARY")
print("=" * 60)

print(
    report_df.round(4).to_string(index=False)
)

report_df.to_csv(
    "benchmarks/api_performance.csv",
    index=False
)

print("\nBenchmark saved to:")
print("benchmarks/api_performance.csv")

if report_df["failed"].sum() == 0:

    print("\nConcurrent request verification: PASSED")

else:

    raise RuntimeError(
        "API benchmark encountered failed requests"
    )
