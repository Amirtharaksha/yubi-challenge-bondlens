
import json
import pytest

from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(scope="module")
def manifest():

    with open(
        "data/demo/manifest.json",
        encoding="utf-8"
    ) as file:

        return json.load(file)


@pytest.fixture(scope="module")
def demo_client():

    with pytest.MonkeyPatch.context() as patch:

        patch.setenv(
            "VALUATION_DATA_MODE",
            "demo"
        )

        with TestClient(app) as client:

            yield client


def test_demo_health(demo_client):

    response = demo_client.get("/api/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["dataset_mode"] == "demo"
    assert data["model_loaded"]
    assert data["calibration_loaded"]
    assert data["feature_engine_ready"]


def test_demo_metadata(demo_client, manifest):

    response = demo_client.get("/api/metadata")

    assert response.status_code == 200

    data = response.json()

    assert data["dataset_mode"] == "demo"

    assert data["supported_target_bond_count"] == len(
        manifest["supported_target_bonds"]
    )

    assert data["supported_start_date"] == (
        manifest["supported_start_date"]
    )

    assert data["supported_end_date"] == (
        manifest["supported_end_date"]
    )

    assert data["number_of_features"] == 37


def test_demo_bond_search(demo_client, manifest):

    response = demo_client.get(
        "/api/bonds",
        params={"limit": 100}
    )

    assert response.status_code == 200

    data = response.json()

    expected = set(
        manifest["supported_target_bonds"]
    )

    observed = {
        bond["cusip_id"]
        for bond in data["bonds"]
    }

    assert observed == expected

    assert data["count"] == len(expected)


@pytest.mark.parametrize(
    "confidence",
    [90, 95, 99]
)
def test_demo_valuation(demo_client, confidence):

    response = demo_client.post(
        "/api/valuation",
        json={
            "cusip_id": "53117CAT9",
            "valuation_date": "2025-04-01",
            "confidence": confidence
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"

    assert data["estimated_price"] == pytest.approx(
        91.09029,
        abs=0.0001
    )

    interval = data["prediction_interval"]

    assert interval["nominal_coverage"] == confidence

    assert (
        0 <= interval["lower_bound"]
        <= data["estimated_price"]
        <= interval["upper_bound"]
    )

    assert (
        data["comparable_information"]["peer_count"]
        == 152
    )


def test_demo_unsupported_bond(demo_client):

    response = demo_client.post(
        "/api/valuation",
        json={
            "cusip_id": "ZZZZZZZZZ",
            "valuation_date": "2025-04-01",
            "confidence": 95
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "insufficient_data"
    assert data["estimated_price"] is None
    assert data["prediction_interval"] is None


def test_demo_unsupported_date(demo_client):

    response = demo_client.post(
        "/api/valuation",
        json={
            "cusip_id": "53117CAT9",
            "valuation_date": "2025-04-07",
            "confidence": 95
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "insufficient_data"
    assert data["estimated_price"] is None


def test_all_demo_sample_cases(demo_client, manifest):

    groups = set()

    for case in manifest["sample_cases"]:

        response = demo_client.post(
            "/api/valuation",
            json={
                "cusip_id": case["cusip_id"],
                "valuation_date": case["valuation_date"][:10],
                "confidence": 95
            }
        )

        assert response.status_code == 200

        data = response.json()

        assert data["status"] == "success"

        assert data["estimated_price"] > 0

        group = data["historical_information"][
            "liquidity_group"
        ]

        assert group == case["liquidity_group"]

        groups.add(group)

        interval = data["prediction_interval"]

        assert (
            0 <= interval["lower_bound"]
            <= data["estimated_price"]
            <= interval["upper_bound"]
        )

    assert groups == {
        "recent",
        "moderately_stale",
        "illiquid",
        "highly_stale"
    }
