import pytest
from fastapi.testclient import TestClient

from app import main, mcp_server
from app.agent import OnboardingAssistant
from app.llm import OfflineModel
from app.seed import seed
from app.store import MemoryStore


@pytest.fixture
def store():
    s = MemoryStore()
    seed(s)
    return s


@pytest.fixture
def assistant(store):
    return OnboardingAssistant(store, OfflineModel())


@pytest.fixture
def client(store):
    from app.config import Settings
    main._state.update(store=store, settings=Settings(), model=OfflineModel())
    mcp_server.bind(store, OfflineModel(), Settings())
    return TestClient(main.app)
