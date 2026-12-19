"""Optional modular terrain & administrative boundary provider interface for TerraVerify AI.

Default implementation is a deterministic fallback (NullFallbackTerrainProvider)
that reports data unavailability cleanly and NEVER fabricates elevation, slope,
or administrative boundary containment results.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional, Protocol


@dataclass(frozen=True)
class DatasetProvenanceInfo:
    provider_name: str
    dataset_identifier: str
    data_category: str  # DEM | ADMIN_BOUNDARY | GEO_REFERENCE | ENVIRONMENTAL
    spatial_resolution: Optional[str]
    coordinate_reference_system: str
    retrieved_at: Optional[datetime]
    coverage: str
    source_reliability: str  # AUTHORITATIVE | ESTABLISHED_PUBLIC | PRELIMINARY | UNAVAILABLE
    available: bool
    notes: str


@dataclass(frozen=True)
class TerrainSample:
    available: bool
    elevation_meters: Optional[float] = None
    slope_degrees: Optional[float] = None
    elevation_variation_meters: Optional[float] = None
    accessibility_indicator: Optional[str] = None
    provenance: Optional[DatasetProvenanceInfo] = None
    status: str = "INSUFFICIENT_TERRAIN_DATA"  # AVAILABLE | INSUFFICIENT_TERRAIN_DATA | PROVIDER_ERROR
    message: str = "No authoritative digital elevation model (DEM) dataset is configured."


@dataclass(frozen=True)
class BoundaryCheckResult:
    available: bool
    matches_reported_state: Optional[bool] = None
    matches_reported_district: Optional[bool] = None
    matched_state: Optional[str] = None
    matched_district: Optional[str] = None
    provenance: Optional[DatasetProvenanceInfo] = None
    status: str = "INSUFFICIENT_BOUNDARY_DATA"  # VERIFIED | MISMATCH | INSUFFICIENT_BOUNDARY_DATA | PROVIDER_ERROR
    message: str = (
        "No authoritative administrative boundary polygon dataset is configured; "
        "district/state boundaries are not inferred from coordinates."
    )


class TerrainDataProvider(Protocol):
    def get_terrain_sample(self, latitude: float, longitude: float) -> TerrainSample: ...
    def check_admin_boundary(
        self, latitude: float, longitude: float, reported_state: str, reported_district: str
    ) -> BoundaryCheckResult: ...
    def list_provenance(self) -> List[DatasetProvenanceInfo]: ...


class NullFallbackTerrainProvider:
    """Deterministic fallback when no external DEM or boundary dataset is attached."""

    def list_provenance(self) -> List[DatasetProvenanceInfo]:
        now = datetime.now(timezone.utc)
        return [
            DatasetProvenanceInfo(
                provider_name="UrbaSight Deterministic Fallback (No External DEM Configured)",
                dataset_identifier="none-dem-unconfigured",
                data_category="DEM",
                spatial_resolution=None,
                coordinate_reference_system="EPSG:4326",
                retrieved_at=now,
                coverage="None — terrain elevation/slope requires attaching an authoritative DEM provider",
                source_reliability="UNAVAILABLE",
                available=False,
                notes="Does not fabricate elevation, slope, or terrain suitability values.",
            ),
            DatasetProvenanceInfo(
                provider_name="UrbaSight Deterministic Fallback (No External Boundary Dataset Configured)",
                dataset_identifier="none-admin-boundary-unconfigured",
                data_category="ADMIN_BOUNDARY",
                spatial_resolution=None,
                coordinate_reference_system="EPSG:4326",
                retrieved_at=now,
                coverage="None — authoritative state/district polygons not loaded",
                source_reliability="UNAVAILABLE",
                available=False,
                notes="Does not infer district or state boundaries from raw coordinates.",
            ),
        ]

    def get_terrain_sample(self, latitude: float, longitude: float) -> TerrainSample:
        dem_prov = self.list_provenance()[0]
        return TerrainSample(
            available=False,
            provenance=dem_prov,
            status="INSUFFICIENT_TERRAIN_DATA",
            message=(
                "No external digital elevation model (DEM) provider is configured. "
                "Elevation and slope metrics are not fabricated."
            ),
        )

    def check_admin_boundary(
        self, latitude: float, longitude: float, reported_state: str, reported_district: str
    ) -> BoundaryCheckResult:
        bnd_prov = self.list_provenance()[1]
        return BoundaryCheckResult(
            available=False,
            provenance=bnd_prov,
            status="INSUFFICIENT_BOUNDARY_DATA",
            message=(
                "No authoritative administrative boundary dataset is configured. "
                "Reported state and district cannot be polygon-verified automatically."
            ),
        )


_ACTIVE_PROVIDER: TerrainDataProvider = NullFallbackTerrainProvider()


def get_terrain_provider() -> TerrainDataProvider:
    return _ACTIVE_PROVIDER


def set_terrain_provider(provider: TerrainDataProvider) -> None:
    """Replace active terrain provider (used for configuration or automated testing)."""
    global _ACTIVE_PROVIDER
    _ACTIVE_PROVIDER = provider


def reset_terrain_provider() -> None:
    global _ACTIVE_PROVIDER
    _ACTIVE_PROVIDER = NullFallbackTerrainProvider()


def safe_get_terrain_sample(
    provider: TerrainDataProvider, latitude: float, longitude: float
) -> TerrainSample:
    """Invoke terrain provider safely, catching runtime provider errors without leaking secrets."""
    try:
        return provider.get_terrain_sample(latitude, longitude)
    except Exception:
        return TerrainSample(
            available=False,
            provenance=DatasetProvenanceInfo(
                provider_name=provider.__class__.__name__,
                dataset_identifier="provider-runtime-error",
                data_category="DEM",
                spatial_resolution=None,
                coordinate_reference_system="EPSG:4326",
                retrieved_at=datetime.now(timezone.utc),
                coverage="Unavailable due to external provider error",
                source_reliability="UNAVAILABLE",
                available=False,
                notes="Provider invocation failed safely; deterministic fallback returned.",
            ),
            status="PROVIDER_ERROR",
            message="External terrain provider failed to respond; deterministic fallback applied without fabricating data.",
        )


def safe_check_admin_boundary(
    provider: TerrainDataProvider,
    latitude: float,
    longitude: float,
    reported_state: str,
    reported_district: str,
) -> BoundaryCheckResult:
    try:
        return provider.check_admin_boundary(
            latitude, longitude, reported_state, reported_district
        )
    except Exception:
        return BoundaryCheckResult(
            available=False,
            provenance=DatasetProvenanceInfo(
                provider_name=provider.__class__.__name__,
                dataset_identifier="boundary-provider-runtime-error",
                data_category="ADMIN_BOUNDARY",
                spatial_resolution=None,
                coordinate_reference_system="EPSG:4326",
                retrieved_at=datetime.now(timezone.utc),
                coverage="Unavailable due to external provider error",
                source_reliability="UNAVAILABLE",
                available=False,
                notes="Boundary provider invocation failed safely; deterministic fallback returned.",
            ),
            status="PROVIDER_ERROR",
            message="External boundary dataset provider failed; deterministic fallback applied.",
        )
