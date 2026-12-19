"""Add PostGIS geography(Point, 4326) column, GiST index, and sync trigger to projects

Revision ID: 0004_add_postgis_location_geom
Revises: 0003_extend_projects_phase4
Create Date: 2026-12-18

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0004_add_postgis_location_geom"
down_revision: Union[str, Sequence[str], None] = "0003_extend_projects_phase4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add PostGIS geography(Point, 4326) column, backfill coordinates, index, and sync trigger."""
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
    op.execute("ALTER TABLE projects ADD COLUMN location_geom geography(Point, 4326);")
    op.execute(
        """
        UPDATE projects
        SET location_geom = ST_SetSRID(
            ST_MakePoint(longitude::double precision, latitude::double precision),
            4326
        )::geography
        WHERE latitude IS NOT NULL AND longitude IS NOT NULL;
        """
    )
    op.execute("CREATE INDEX ix_projects_location_geom ON projects USING GIST (location_geom);")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION sync_project_location_geom()
        RETURNS TRIGGER AS $$
        BEGIN
            IF NEW.latitude IS NOT NULL AND NEW.longitude IS NOT NULL THEN
                NEW.location_geom := ST_SetSRID(
                    ST_MakePoint(NEW.longitude::double precision, NEW.latitude::double precision),
                    4326
                )::geography;
            ELSE
                NEW.location_geom := NULL;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_projects_sync_location_geom
        BEFORE INSERT OR UPDATE OF latitude, longitude ON projects
        FOR EACH ROW
        EXECUTE FUNCTION sync_project_location_geom();
        """
    )


def downgrade() -> None:
    """Remove PostGIS trigger, GiST index, and location_geom column without losing project data."""
    op.execute("DROP TRIGGER IF EXISTS trg_projects_sync_location_geom ON projects;")
    op.execute("DROP FUNCTION IF EXISTS sync_project_location_geom();")
    op.execute("DROP INDEX IF EXISTS ix_projects_location_geom;")
    op.execute("ALTER TABLE projects DROP COLUMN IF EXISTS location_geom;")
