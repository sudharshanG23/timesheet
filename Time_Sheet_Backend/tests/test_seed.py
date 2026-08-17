"""Regression tests for the minimal idempotent bootstrap seed."""
from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import Organization, User
from seed import seed


def _build_seed_session_factory(test_dir: Path):
    db_path = test_dir / "seed-regression.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return engine, session_factory


def _make_test_dir() -> Path:
    return Path(tempfile.mkdtemp(prefix=f"lightidea-seed-{uuid.uuid4()}-"))


def test_seed_is_idempotent_on_rerun():
    test_dir = _make_test_dir()
    engine, session_factory = _build_seed_session_factory(test_dir)

    try:
        first_run = seed(db_session_factory=session_factory, db_engine=engine, repair_schema=False)
        second_run = seed(db_session_factory=session_factory, db_engine=engine, repair_schema=False)

        assert any(count > 0 for count in first_run.added_counts.values())
        assert second_run.counts_before == first_run.counts_after
        assert second_run.counts_after == first_run.counts_after
        assert all(count == 0 for count in second_run.added_counts.values())
        assert first_run.counts_after["organizations"] == 1
        assert first_run.counts_after["roles"] == 3
        assert first_run.counts_after["departments"] == 1
        assert first_run.counts_after["users"] == 1

        for label in first_run.counts_after:
            if label in {"organizations", "roles", "departments", "users"}:
                continue
            assert first_run.counts_after[label] == 0, label
    finally:
        engine.dispose()
        shutil.rmtree(test_dir, ignore_errors=True)


def test_seed_rerun_reapplies_managed_baseline_updates():
    test_dir = _make_test_dir()
    engine, session_factory = _build_seed_session_factory(test_dir)

    try:
        seed(db_session_factory=session_factory, db_engine=engine, repair_schema=False)

        db = session_factory()
        try:
            org = db.query(Organization).filter(Organization.slug == "lightidea").one()
            admin = db.query(User).filter(User.email == "admin@lightidea.com").one()

            org.timezone = "UTC"
            admin.designation = "Custom Admin Title"
            db.commit()
        finally:
            db.close()

        rerun = seed(db_session_factory=session_factory, db_engine=engine, repair_schema=False)

        db = session_factory()
        try:
            org = db.query(Organization).filter(Organization.slug == "lightidea").one()
            admin = db.query(User).filter(User.email == "admin@lightidea.com").one()

            assert org.timezone == "Asia/Kolkata"
            assert admin.designation == "Organization Admin"
            assert rerun.added_counts["organizations"] == 0
            assert rerun.added_counts["users"] == 0
        finally:
            db.close()
    finally:
        engine.dispose()
        shutil.rmtree(test_dir, ignore_errors=True)
