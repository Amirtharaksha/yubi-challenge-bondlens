
import pytest

from threading import Lock
from time import sleep
from concurrent.futures import ThreadPoolExecutor

from src import service_pool


class MockValuationService:

    def __init__(
        self,
        threads=2,
        memory_limit="1GB"
    ):

        self.threads = threads
        self.memory_limit = memory_limit
        self.closed = False

    def close(self):

        self.closed = True


@pytest.fixture
def pool(monkeypatch):

    monkeypatch.setattr(
        service_pool,
        "ValuationService",
        MockValuationService
    )

    instance = service_pool.ValuationServicePool(
        pool_size=2,
        threads_per_service=2,
        memory_per_service="1GB",
        timeout=0.1
    )

    yield instance

    instance.close()


def test_pool_initialization(pool):

    assert pool.status()["pool_size"] == 2

    assert pool.status()["available_services"] == 2

    assert len(pool.services) == 2

    assert pool.services[0] is not pool.services[1]


def test_service_acquisition(pool):

    with pool.acquire() as service:

        assert service is not None

        assert (
            pool.status()["available_services"] == 1
        )

    assert (
        pool.status()["available_services"] == 2
    )


def test_independent_services(pool):

    with pool.acquire() as first:

        with pool.acquire() as second:

            assert first is not second

            assert (
                pool.status()["available_services"]
                == 0
            )

    assert (
        pool.status()["available_services"] == 2
    )


def test_pool_timeout(pool):

    with pool.acquire():

        with pool.acquire():

            with pytest.raises(
                service_pool.ServicePoolTimeout
            ):

                with pool.acquire():

                    pytest.fail(
                        "Unexpected service acquisition"
                    )

    assert (
        pool.status()["available_services"] == 2
    )


def test_exception_releases_service(pool):

    with pytest.raises(RuntimeError):

        with pool.acquire():

            raise RuntimeError(
                "Simulated valuation failure"
            )

    assert (
        pool.status()["available_services"] == 2
    )


def test_pool_reusable_after_timeout(pool):

    with pool.acquire():

        with pool.acquire():

            with pytest.raises(
                service_pool.ServicePoolTimeout
            ):

                with pool.acquire():

                    pass

    with pool.acquire() as service:

        assert service is not None

    assert (
        pool.status()["available_services"] == 2
    )


def test_bounded_concurrency(pool):

    active = 0
    maximum_active = 0

    lock = Lock()

    pool.timeout = 5

    def execute_request(index):

        nonlocal active
        nonlocal maximum_active

        with pool.acquire():

            with lock:

                active += 1

                maximum_active = max(
                    maximum_active,
                    active
                )

            try:

                sleep(0.03)

                return index

            finally:

                with lock:

                    active -= 1

    with ThreadPoolExecutor(
        max_workers=8
    ) as executor:

        results = list(
            executor.map(
                execute_request,
                range(20)
            )
        )

    assert len(results) == 20

    assert maximum_active <= 2

    assert active == 0

    assert (
        pool.status()["available_services"] == 2
    )


def test_pool_shutdown(pool):

    services = list(pool.services)

    pool.close()

    assert all(
        service.closed
        for service in services
    )

    assert len(pool.services) == 0


@pytest.mark.parametrize(
    "size",
    [0, -1]
)
def test_invalid_pool_size(size):

    with pytest.raises(ValueError):

        service_pool.ValuationServicePool(
            pool_size=size
        )


def test_partial_initialization_failure(monkeypatch):

    created = []

    def create_service(**kwargs):

        if created:

            raise RuntimeError(
                "Simulated initialization failure"
            )

        service = MockValuationService(**kwargs)

        created.append(service)

        return service

    monkeypatch.setattr(
        service_pool,
        "ValuationService",
        create_service
    )

    with pytest.raises(RuntimeError):

        service_pool.ValuationServicePool(
            pool_size=2
        )

    assert len(created) == 1

    assert created[0].closed
