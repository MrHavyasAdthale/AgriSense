"""Geometry helpers for plot polygons."""
from shapely.geometry import Polygon, mapping, shape
from sqlalchemy import func, select
from sqlalchemy.orm import Session

SQM_PER_HECTARE = 10_000
SQM_PER_ACRE = 4046.8564224


def polygon_from_lonlat(coords: list[tuple[float, float]]) -> Polygon:
    poly = Polygon(coords)
    if not poly.is_valid or poly.area == 0:
        raise ValueError("Plot boundary is not a valid polygon")
    return poly


def geodesic_area_sqm(db: Session, poly: Polygon) -> float:
    """True ground area in square metres, computed by PostGIS on the spheroid."""
    wkt = f"SRID=4326;{poly.wkt}"
    return float(db.scalar(select(func.ST_Area(func.Geography(func.ST_GeomFromEWKT(wkt))))))


def area_fields(db: Session, poly: Polygon) -> dict[str, float]:
    sqm = geodesic_area_sqm(db, poly)
    return {
        "area_hectares": round(sqm / SQM_PER_HECTARE, 3),
        "area_acres": round(sqm / SQM_PER_ACRE, 3),
    }


def to_geojson(poly: Polygon) -> dict:
    return mapping(poly)


def from_geojson(geojson: dict) -> Polygon:
    return shape(geojson)
