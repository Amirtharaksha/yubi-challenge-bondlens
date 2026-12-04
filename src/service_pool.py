
from queue import Queue, Empty
from contextlib import contextmanager

from src.valuation_service import ValuationService


class ServicePoolTimeout(TimeoutError):
    pass


class ValuationServicePool:

    def __init__(
        self,
        pool_size=2,
        threads_per_service=2,
        memory_per_service="1GB",
        timeout=30
    ):

        if pool_size < 1:
            raise ValueError("Invalid pool size")

        self.pool_size = pool_size
        self.timeout = timeout

        self.services = []

        self.available = Queue(
            maxsize=pool_size
        )

        try:

            for index in range(pool_size):

                service = ValuationService(
                    threads=threads_per_service,
                    memory_limit=memory_per_service
                )

                self.services.append(service)

                self.available.put(service)

                print(
                    f"Valuation service {index + 1} initialized."
                )

        except Exception:

            self.close()

            raise

    @contextmanager
    def acquire(self):

        try:

            service = self.available.get(
                timeout=self.timeout
            )

        except Empty as error:

            raise ServicePoolTimeout(
                "All valuation services are busy"
            ) from error

        try:

            yield service

        finally:

            self.available.put(service)

    def status(self):

        return {
            "pool_size": self.pool_size,
            "available_services": (
                self.available.qsize()
            )
        }

    def close(self):

        for service in self.services:

            service.close()

        self.services.clear()
