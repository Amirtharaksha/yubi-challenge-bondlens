
import pytest

from fastapi.testclient import TestClient
from concurrent.futures import ThreadPoolExecutor

from backend.main import app


@pytest.fixture(scope="module")
def client():

    with TestClient(app) as test_client:

        yield test_client


def valid_payload():

    return {
        "cusip_id": "53117CAT9",
        "valuation_date": "2025-04-01",
        "confidence": 95
    }


def test_root(client):

    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_health(client):

    response = client.get("/api/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["model_loaded"]
    assert data["calibration_loaded"]
    assert data["feature_engine_ready"]


def test_metadata(client):

    response = client.get("/api/metadata")

    assert response.status_code == 200

    data = response.json()

    assert data["model"] == "Residual XGBoost"
    assert data["number_of_features"] == 37
    assert data["adjustment_strength"] == 0.75
    assert data["supported_confidence_levels"] == [
        90, 95, 99
    ]


def test_bond_search(client):

    response = client.get(
        "/api/bonds",
        params={
            "search": "53117",
            "limit": 10
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["count"] > 0
    assert data["count"] <= 10

    for bond in data["bonds"]:

        assert bond["cusip_id"].startswith("53117")


def test_unknown_bond_search(client):

    response = client.get(
        "/api/bonds",
        params={"search": "ZZZZZZZZZ"}
    )

    assert response.status_code == 200
    assert response.json()["count"] == 0


def test_invalid_search_limit(client):

    response = client.get(
        "/api/bonds",
        params={"limit": 101}
    )

    assert response.status_code == 422


def test_valid_valuation(client):

    response = client.post(
        "/api/valuation",
        json=valid_payload()
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"

    assert data["estimated_price"] == pytest.approx(
        91.09029,
        abs=0.001
    )

    assert (
        data["comparable_information"]["peer_count"]
        == 152
    )

    interval = data["prediction_interval"]

    assert (
        0 <= interval["lower_bound"]
        <= data["estimated_price"]
        <= interval["upper_bound"]
    )


@pytest.mark.parametrize(
    "confidence",
    [90, 95, 99]
)
def test_supported_confidence(client, confidence):

    payload = valid_payload()

    payload["confidence"] = confidence

    response = client.post(
        "/api/valuation",
        json=payload
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"

    assert (
        data["prediction_interval"]["nominal_coverage"]
        == confidence
    )


def test_invalid_confidence(client):

    payload = valid_payload()

    payload["confidence"] = 97

    response = client.post(
        "/api/valuation",
        json=payload
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "cusip",
    ["123", "1234567890", "53117@AT9"]
)
def test_invalid_cusip(client, cusip):

    payload = valid_payload()

    payload["cusip_id"] = cusip

    response = client.post(
        "/api/valuation",
        json=payload
    )

    assert response.status_code == 422


def test_cusip_normalization(client):

    payload = valid_payload()

    payload["cusip_id"] = " 53117cat9 "

    response = client.post(
        "/api/valuation",
        json=payload
    )

    assert response.status_code == 200

    assert response.json()["cusip_id"] == "53117CAT9"


def test_unknown_bond(client):

    payload = valid_payload()

    payload["cusip_id"] = "ZZZZZZZZZ"

    response = client.post(
        "/api/valuation",
        json=payload
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "insufficient_data"

    assert data["estimated_price"] is None


def test_unsupported_date(client):

    payload = valid_payload()

    payload["valuation_date"] = "2026-12-03"

    response = client.post(
        "/api/valuation",
        json=payload
    )

    assert response.status_code == 200

    assert (
        response.json()["status"]
        == "insufficient_data"
    )


def test_invalid_date_format(client):

    payload = valid_payload()

    payload["valuation_date"] = "invalid-date"

    response = client.post(
        "/api/valuation",
        json=payload
    )

    assert response.status_code == 422


def test_missing_required_fields(client):

    response = client.post(
        "/api/valuation",
        json={"confidence": 95}
    )

    assert response.status_code == 422


def test_concurrent_requests(client):

    def execute_request(_):

        response = client.post(
            "/api/valuation",
            json=valid_payload()
        )

        assert response.status_code == 200

        return response.json()

    with ThreadPoolExecutor(max_workers=4) as executor:

        results = list(
            executor.map(execute_request, range(8))
        )

    assert len(results) == 8

    for result in results:

        assert result["status"] == "success"

        assert result["estimated_price"] == pytest.approx(
            91.09029,
            abs=0.001
        )

        assert (
            result["comparable_information"]["peer_count"]
            == 152
        )

@pytest.mark.parametrize(
    "endpoint",
    ["/api/valuation", "/api/bonds"]
)
def test_service_pool_overload(client, endpoint):

    pool = app.state.service_pool

    original_timeout = pool.timeout

    pool.timeout = 0.1

    try:

        with pool.acquire():

            with pool.acquire():

                if endpoint == "/api/valuation":

                    response = client.post(
                        endpoint,
                        json=valid_payload()
                    )

                else:

                    response = client.get(
                        endpoint,
                        params={
                            "search": "53117"
                        }
                    )

                assert response.status_code == 503

                assert response.json()["detail"] == (
                    "All valuation services are busy"
                )

                assert response.headers[
                    "Retry-After"
                ] == "2"

    finally:

        pool.timeout = original_timeout

    assert pool.status()["available_services"] == 2


def test_api_exception_recovery(client, monkeypatch):

    pool = app.state.service_pool

    def simulated_failure(*args, **kwargs):

        raise RuntimeError(
            "Simulated internal valuation failure"
        )

    with monkeypatch.context() as patch:

        for service in pool.services:

            patch.setattr(
                service,
                "value_bond",
                simulated_failure
            )

        response = client.post(
            "/api/valuation",
            json=valid_payload()
        )

        assert response.status_code == 500

        assert response.json()["detail"] == (
            "Internal valuation engine error"
        )

        assert (
            pool.status()["available_services"] == 2
        )

    response = client.post(
        "/api/valuation",
        json=valid_payload()
    )

    assert response.status_code == 200

    assert response.json()["status"] == "success"

    assert response.json()["estimated_price"] == (
        pytest.approx(91.09029, abs=0.001)
    )


def test_health_during_saturation(client):

    pool = app.state.service_pool

    with pool.acquire():

        with pool.acquire():

            response = client.get("/api/health")

            assert response.status_code == 200

            data = response.json()

            assert data["status"] == "healthy"

            assert (
                data["service_pool"]["pool_size"] == 2
            )

            assert (
                data["service_pool"]["available_services"]
                == 0
            )

    assert (
        pool.status()["available_services"] == 2
    )

