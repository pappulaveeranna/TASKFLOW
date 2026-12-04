from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool


@pytest.fixture(autouse=True)
def isolate_application_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[None, None, None]:
    from app import main

    engine: Engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    monkeypatch.setattr(main, "engine", engine)
    yield
    engine.dispose()
