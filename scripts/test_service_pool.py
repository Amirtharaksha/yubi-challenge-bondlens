
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

import math

from src.service_pool import ValuationServicePool


pool = ValuationServicePool(
    pool_size=2,
    threads_per_service=2,
    memory_per_service="1GB"
)


def execute_valuation(index):

    start = perf_counter()

    with pool.acquire() as service:

        result = service.value_bond(
            "53117CAT9",
            "2025-04-01",
            95
        )

    elapsed = perf_counter() - start

    assert result["status"] == "success"

    assert math.isclose(
        result["estimated_price"],
        91.09029,
        abs_tol=0.001
    )

    return {
        "request": index,
        "price": result["estimated_price"],
        "latency_ms": round(elapsed * 1000, 2)
    }


try:

    print("\nInitial pool status:")
    print(pool.status())

    start = perf_counter()

    with ThreadPoolExecutor(
        max_workers=4
    ) as executor:

        results = list(
            executor.map(
                execute_valuation,
                range(1, 9)
            )
        )

    elapsed = perf_counter() - start

    print("\nConcurrent valuation results:")

    for result in results:

        print(result)

    print("\nFinal pool status:")
    print(pool.status())

    assert (
        pool.status()["available_services"] == 2
    )

    print("\nSuccessful requests:", len(results))

    print("Total execution time:",
          round(elapsed, 4), "seconds")

    print("Requests per second:",
          round(len(results) / elapsed, 4))

    print("\nConcurrent valuation test: PASSED")
    print("Service release invariant: PASSED")
    print("Prediction consistency: PASSED")

finally:

    pool.close()
