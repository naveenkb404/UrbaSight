from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import HTTPException
from sqlalchemy import Numeric

import app.models  # noqa: F401
from app.core import database
from app.core.database import Base, get_db


def test_sqlalchemy_metadata_contains_projects_table():
    """Verify foundational Project model is registered on Base.metadata."""
    assert "projects" in Base.metadata.tables
    projects_table = Base.metadata.tables["projects"]

    expected_columns = {
        "id",
        "project_code",
        "project_name",
        "description",
        "project_category",
        "project_location",
        "latitude",
        "longitude",
        "district",
        "state",
        "city",
        "local_area",
        "pincode",
        "sanctioned_amount",
        "expenditure_amount",
        "start_date",
        "expected_completion_date",
        "reported_progress",
        "project_status",
        "created_at",
        "updated_at",
    }
    assert expected_columns.issubset(set(projects_table.columns.keys()))
    assert isinstance(projects_table.columns["sanctioned_amount"].type, Numeric)
    assert isinstance(projects_table.columns["expenditure_amount"].type, Numeric)


def test_get_db_raises_503_when_unconfigured():
    """Verify get_db raises 503 Service Unavailable when SessionLocal is None."""
    with patch.object(database, "SessionLocal", None):
        gen = get_db()
        with pytest.raises(HTTPException) as exc_info:
            next(gen)
        assert exc_info.value.status_code == 503


def test_get_db_closes_session_on_exit():
    """Verify get_db yields a session and always closes it."""
    mock_session = MagicMock()
    mock_factory = MagicMock(return_value=mock_session)

    with patch.object(database, "SessionLocal", mock_factory):
        gen = get_db()
        session = next(gen)
        assert session is mock_session
        with pytest.raises(StopIteration):
            next(gen)
        mock_session.close.assert_called_once()


def test_alembic_configuration_and_initial_revision():
    """Verify Alembic config loads and includes the initial projects migration."""
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_ini = backend_dir / "alembic.ini"
    assert alembic_ini.exists()

    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0001_initial_projects" in revisions
