
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal

import logging

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    Query
)

from fastapi.middleware.cors import CORSMiddleware

from pydantic import (
    BaseModel,
    Field,
    field_validator
)

from src.service_pool import (
    ValuationServicePool,
    ServicePoolTimeout
)

from backend.schemas import (
    ValuationResponse,
    BondSearchResponse,
    HealthResponse,
    ErrorResponse
)


logger = logging.getLogger("valuation_api")


POOL_SIZE = 2
THREADS_PER_SERVICE = 2
MEMORY_PER_SERVICE = "1GB"
POOL_TIMEOUT = 30


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Initializing Bond Valuation API...")

    pool = ValuationServicePool(
        pool_size=POOL_SIZE,
        threads_per_service=THREADS_PER_SERVICE,
        memory_per_service=MEMORY_PER_SERVICE,
        timeout=POOL_TIMEOUT
    )

    app.state.service_pool = pool

    try:

        print("Residual valuation models loaded.")
        print("Uncertainty calibration loaded.")
        print("Independent feature engines initialized.")
        print("Valuation service pool ready.")

        print("Pool size:", POOL_SIZE)

        print(
            "Dataset mode:",
            pool.services[0].feature_engine.data_mode
        )

        print("Bond Valuation API is ready.")

        yield

    finally:

        pool.close()

        print("Valuation service pool closed.")


app = FastAPI(
    title="Illiquid Asset Valuation API",
    description=(
        "Fixed-income valuation using residual XGBoost, "
        "liquidity-aware conformal prediction and "
        "bounded concurrent valuation services. "
        "Supports full historical and lightweight demo datasets."
    ),
    version="1.2.0",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"]
)


class ValuationRequest(BaseModel):

    cusip_id: str = Field(
        min_length=9,
        max_length=9
    )

    valuation_date: date

    confidence: Literal[90, 95, 99] = 95

    @field_validator("cusip_id", mode="before")
    @classmethod
    def normalize_cusip(cls, value):

        if not isinstance(value, str):

            raise ValueError(
                "CUSIP must be a string"
            )

        value = value.strip().upper()

        if not value.isascii() or not value.isalnum():

            raise ValueError(
                "CUSIP must contain ASCII letters and numbers"
            )

        return value


@app.get("/")
def root():

    return {
        "application": "Illiquid Asset Valuation Engine",
        "version": "1.2.0",
        "status": "running",
        "documentation": "/docs",
        "execution_mode": "bounded_concurrency"
    }


@app.get(
    "/api/health",
    response_model=HealthResponse
)
def health(request: Request):

    pool = request.app.state.service_pool

    return {
        "status": "healthy",

        "model_loaded": all(
            service.model is not None
            for service in pool.services
        ),

        "calibration_loaded": all(
            bool(service.calibration)
            for service in pool.services
        ),

        "feature_engine_ready": all(
            service.feature_engine is not None
            for service in pool.services
        ),

        "execution_mode": "bounded_concurrency",

        "dataset_mode": (
            pool.services[0].feature_engine.data_mode
        ),

        "service_pool": pool.status()
    }


@app.get("/api/metadata")
def metadata(request: Request):

    pool = request.app.state.service_pool

    service = pool.services[0]

    engine = service.feature_engine

    config = engine.data_config

    return {
        "model": "Residual XGBoost",

        "prediction_target": "Price change",

        "adjustment_strength": service.strength,

        "number_of_features": len(
            service.features
        ),

        "dataset_mode": config.mode,

        "supported_start_date": str(
            engine.start_date
        ),

        "supported_end_date": str(
            engine.end_date
        ),

        "supported_target_bond_count": (
            len(config.supported_bonds)
            if config.mode == "demo"
            else None
        ),

        "supported_confidence_levels": [
            90, 95, 99
        ],

        "price_unit": "USD per 100 face value",

        "calibration_method": (
            "Liquidity-aware split conformal prediction"
        ),

        "calibration_period": (
            service.calibration["calibration_period"]
        ),

        "training_period": (
            service.metadata["training_period"]
        ),

        "liquidity_categories": [
            {
                "name": "recent",
                "minimum_days": 1,
                "maximum_days": 7
            },
            {
                "name": "moderately_stale",
                "minimum_days": 8,
                "maximum_days": 30
            },
            {
                "name": "illiquid",
                "minimum_days": 31,
                "maximum_days": 90
            },
            {
                "name": "highly_stale",
                "minimum_days": 91,
                "maximum_days": None
            }
        ],

        "evaluation_type": "Retrospective",

        "market_data_type": "Historical end-of-day",

        "demo_sample_cases": (
            config.manifest["sample_cases"]
            if config.mode == "demo"
            else None
        ),

        "execution_configuration": {
            "mode": "bounded_concurrency",
            "pool_size": POOL_SIZE,
            "threads_per_service": THREADS_PER_SERVICE,
            "memory_limit_per_service": MEMORY_PER_SERVICE,
            "acquisition_timeout_seconds": POOL_TIMEOUT
        }
    }


@app.get(
    "/api/bonds",
    response_model=BondSearchResponse,
    responses={
        500: {
            "model": ErrorResponse,
            "description": "Bond search failed"
        },
        503: {
            "model": ErrorResponse,
            "description": "All services are busy"
        }
    }
)
def search_bonds(
    request: Request,
    search: str = Query(
        default="",
        max_length=9
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=100
    )
):

    pool = request.app.state.service_pool

    search = search.strip().upper()

    if search and (
        not search.isascii()
        or not search.isalnum()
    ):

        raise HTTPException(
            status_code=422,
            detail="Invalid bond search value"
        )

    try:

        with pool.acquire() as service:

            engine = service.feature_engine

            config = engine.data_config

            if config.mode == "demo":

                eligible_bonds = sorted(
                    config.supported_bonds
                )

                rows = engine.con.execute("""
                    SELECT
                        cusip_id,
                        MIN(trade_date) AS first_date,
                        MAX(trade_date) AS last_date,
                        COUNT(*) AS observations

                    FROM market

                    WHERE STARTS_WITH(cusip_id, ?)

                        AND cusip_id IN (
                            SELECT UNNEST(?)
                        )

                    GROUP BY cusip_id

                    ORDER BY cusip_id

                    LIMIT ?
                """, [
                    search,
                    eligible_bonds,
                    limit
                ]).fetchall()

            else:

                rows = engine.con.execute("""
                    SELECT
                        cusip_id,
                        MIN(valuation_date) AS first_date,
                        MAX(valuation_date) AS last_date,
                        COUNT(*) AS observations

                    FROM features

                    WHERE STARTS_WITH(cusip_id, ?)

                        AND last_price IS NOT NULL

                        AND remaining_maturity > 0

                    GROUP BY cusip_id

                    ORDER BY cusip_id

                    LIMIT ?
                """, [
                    search,
                    limit
                ]).fetchall()

        bonds = []

        for row in rows:

            bonds.append({
                "cusip_id": row[0],
                "first_observed_date": str(row[1]),
                "last_observed_date": str(row[2]),
                "observations": int(row[3])
            })

        return {
            "count": len(bonds),
            "bonds": bonds
        }

    except ServicePoolTimeout:

        raise HTTPException(
            status_code=503,
            detail="All valuation services are busy",
            headers={"Retry-After": "2"}
        )

    except Exception:

        logger.exception("Bond search failed")

        raise HTTPException(
            status_code=500,
            detail="Bond search failed"
        )


@app.post(
    "/api/valuation",
    response_model=ValuationResponse,
    responses={
        500: {
            "model": ErrorResponse,
            "description": "Internal valuation failure"
        },
        503: {
            "model": ErrorResponse,
            "description": "All services are busy"
        }
    }
)
def value_bond(
    payload: ValuationRequest,
    request: Request
):

    pool = request.app.state.service_pool

    try:

        with pool.acquire() as service:

            result = service.value_bond(
                cusip_id=payload.cusip_id,
                valuation_date=payload.valuation_date,
                confidence=payload.confidence
            )

        return result

    except ServicePoolTimeout:

        raise HTTPException(
            status_code=503,
            detail="All valuation services are busy",
            headers={"Retry-After": "2"}
        )

    except ValueError:

        logger.exception(
            "Valuation input or invariant error"
        )

        raise HTTPException(
            status_code=500,
            detail="Valuation could not be completed safely"
        )

    except Exception:

        logger.exception("Valuation failed")

        raise HTTPException(
            status_code=500,
            detail="Internal valuation engine error"
        )
