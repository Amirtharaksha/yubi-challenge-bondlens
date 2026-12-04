
from contextlib import asynccontextmanager
from datetime import date
from threading import Lock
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

from src.valuation_service import ValuationService


logger = logging.getLogger("valuation_api")


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Initializing Bond Valuation API...")

    service = ValuationService()

    app.state.valuation_service = service
    app.state.service_lock = Lock()

    try:

        print("Residual valuation model loaded.")
        print("Uncertainty calibration loaded.")
        print("Feature engine initialized.")
        print("Bond Valuation API is ready.")

        yield

    finally:

        service.close()

        print("Valuation service closed.")


app = FastAPI(
    title="Illiquid Asset Valuation API",
    description=(
        "Fixed-income valuation using residual XGBoost "
        "and liquidity-aware conformal prediction."
    ),
    version="1.0.0",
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
        "version": "1.0.0",
        "status": "running",
        "documentation": "/docs"
    }


@app.get("/api/health")
def health(request: Request):

    service = request.app.state.valuation_service

    return {
        "status": "healthy",
        "model_loaded": service.model is not None,
        "calibration_loaded": bool(
            service.calibration
        ),
        "feature_engine_ready": (
            service.feature_engine is not None
        )
    }


@app.get("/api/metadata")
def metadata(request: Request):

    service = request.app.state.valuation_service

    engine = service.feature_engine

    return {
        "model": "Residual XGBoost",

        "prediction_target": "Price change",

        "adjustment_strength": service.strength,

        "number_of_features": len(
            service.features
        ),

        "supported_start_date": str(
            engine.start_date
        ),

        "supported_end_date": str(
            engine.end_date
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

        "market_data_type": "Historical end-of-day"
    }


@app.get("/api/bonds")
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

    service = request.app.state.valuation_service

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

        with request.app.state.service_lock:

            rows = service.feature_engine.con.execute("""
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

    except Exception:

        logger.exception("Bond search failed")

        raise HTTPException(
            status_code=500,
            detail="Bond search failed"
        )


@app.post("/api/valuation")
def value_bond(
    payload: ValuationRequest,
    request: Request
):

    service = request.app.state.valuation_service

    try:

        with request.app.state.service_lock:

            result = service.value_bond(
                cusip_id=payload.cusip_id,
                valuation_date=payload.valuation_date,
                confidence=payload.confidence
            )

        return result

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
