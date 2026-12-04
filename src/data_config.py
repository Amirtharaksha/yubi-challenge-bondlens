
import os
import json

from pathlib import Path


class DataConfig:

    def __init__(self, mode=None):

        self.mode = (
            mode
            or os.getenv(
                "VALUATION_DATA_MODE",
                "full"
            )
        ).strip().lower()

        if self.mode not in ("full", "demo"):

            raise ValueError(
                "Dataset mode must be full or demo"
            )

        self.directory = Path(
            "data/demo"
            if self.mode == "demo"
            else "data/processed"
        )

        self.market_path = (
            self.directory
            / "bonds_merged.parquet"
        )

        self.treasury_path = (
            self.directory
            / "treasury_clean.parquet"
        )

        self.features_path = (
            self.directory
            / "valuation_features.parquet"
        )

        self.manifest = None
        self.supported_bonds = None

        for path in [
            self.market_path,
            self.treasury_path,
            self.features_path
        ]:

            if not path.is_file():

                raise FileNotFoundError(
                    f"Required dataset missing: {path}"
                )

        if self.mode == "demo":

            manifest_path = (
                self.directory / "manifest.json"
            )

            with open(
                manifest_path,
                encoding="utf-8"
            ) as file:

                self.manifest = json.load(file)

            self.supported_bonds = frozenset(
                self.manifest[
                    "supported_target_bonds"
                ]
            )

            if not self.supported_bonds:

                raise ValueError(
                    "Demo dataset contains no supported bonds"
                )

    def supports_bond(self, cusip_id):

        if self.mode == "full":

            return True

        return cusip_id in self.supported_bonds

    def supports_date(self, valuation_date):

        if self.mode == "full":

            return True

        return (
            self.manifest["supported_start_date"]
            <= str(valuation_date)
            <= self.manifest["supported_end_date"]
        )
