"""Hermetic tests for the LightRAG integration: injection into chat/external
paths, manager LRU eviction, and worker insert + cosine fallback."""
import asyncio

from fastapi.testclient import TestClient

from app.main import create_app
from app.ollama import FakeOllama
from app.sessions import SessionStore
from conftest import authz, login
from fake_lightrag import FakeLightRAG


class _StringFake(FakeLightRAG):
    """Real LightRAG.aquery returns str; base fake returns list-of-dicts."""

    async def aquery(self, query, param=None):
        return "lightrag answer"


class _FakeManager:
    def __init__(self, inst=None):
        self.inst = inst or _StringFake()
        self.workspaces = []

    async def get(self, workspace):
        self.workspaces.append(workspace)
        return self.inst


def _app_with_lightrag(store, mgr, ollama=None):
    app = create_app(store=store, sessions=SessionStore(":memory:"),
                     ollama=ollama or FakeOllama(), lightrag_manager=mgr)
    app.state.ctx["settings"].LIGHTRAG_ENABLED = True
    return app


def test_chat_uses_injected_lightrag(store):
    mgr = _FakeManager()
    ollama = FakeOllama()
    with TestClient(_app_with_lightrag(store["s"], mgr, ollama)) as c:
        tok = login(c, "staff", "staffpass")
        r = c.post("/api/chat", headers=authz(tok),
                   json={"account_id": store["a"]["id"],
                         "question": "what is the refund policy?"})
        assert r.status_code == 200, r.text
        assert r.json()["answer"] == "lightrag answer"
        assert "generate" not in ollama.calls  # no cosine fallback
        assert mgr.workspaces == [store["a"]["id"]]


def test_external_uses_injected_lightrag(store):
    mgr = _FakeManager()
    with TestClient(_app_with_lightrag(store["s"], mgr)) as c:
        admin = login(c, "admin", "adminpass")
        r = c.post(f"/api/accounts/{store['a']['id']}/credentials",
                   headers=authz(admin))
        assert r.status_code == 200, r.text
        cred = r.json()
        h = {"X-API-Key": cred["key_id"], "X-API-Secret": cred["secret"]}
        r = c.post("/ext/faq", headers=h,
                   json={"question": "what is the refund policy?"})
        assert r.status_code == 200, r.text
        assert r.json()["answer"] == "lightrag answer"
        assert mgr.workspaces == [store["a"]["id"]]


def test_lightrag_disabled_falls_back_to_generate(store):
    mgr = _FakeManager()
    ollama = FakeOllama()
    app = create_app(store=store["s"], sessions=SessionStore(":memory:"),
                     ollama=ollama, lightrag_manager=mgr)
    app.state.ctx["settings"].LIGHTRAG_ENABLED = False
    with TestClient(app) as c:
        tok = login(c, "staff", "staffpass")
        r = c.post("/api/chat", headers=authz(tok),
                   json={"account_id": store["a"]["id"],
                         "question": "what is the refund policy?"})
        assert r.status_code == 200, r.text
        assert "generate" in ollama.calls
        assert mgr.workspaces == []


def test_manager_lru_eviction_finalizes():
    import types
    from app.lightrag_manager import LightRAGManager

    finalized = []

    class _Inst:
        def __init__(self, name):
            self.name = name

        async def finalize_storages(self):
            finalized.append(self.name)

    mgr = LightRAGManager(types.SimpleNamespace(), capacity=2)
    made = {}

    async def fake_create(ws):
        inst = _Inst(ws)
        made[ws] = inst
        return inst

    mgr._create = fake_create
    asyncio.run(mgr.get("a"))
    asyncio.run(mgr.get("b"))
    asyncio.run(mgr.get("c"))  # over capacity: evicts "a"
    assert finalized == ["a"]
    assert set(mgr._cache) == {"b", "c"}


def test_manager_mru_touch_survives_eviction():
    import types
    from app.lightrag_manager import LightRAGManager

    finalized = []

    class _Inst:
        def __init__(self, name):
            self.name = name

        async def finalize_storages(self):
            finalized.append(self.name)

    mgr = LightRAGManager(types.SimpleNamespace(), capacity=2)

    async def fake_create(ws):
        return _Inst(ws)

    mgr._create = fake_create
    asyncio.run(mgr.get("a"))
    asyncio.run(mgr.get("b"))
    asyncio.run(mgr.get("a"))  # touch "a": "b" is now LRU
    asyncio.run(mgr.get("c"))
    assert finalized == ["b"]
    assert set(mgr._cache) == {"a", "c"}


def _load_worker():
    import importlib.util
    spec = importlib.util.spec_from_file_location("worker", "worker/worker.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_worker_inserts_lightrag_and_chunks(store, tmp_path):
    worker = _load_worker()
    doc = store["s"].create_document("ok.txt", store["a"]["id"], False, "u")
    did = doc["document"]["id"]
    (tmp_path / did).write_bytes(b"acme refund policy text here")
    worker.UPLOAD_DIR = str(tmp_path)
    fake = FakeLightRAG()
    assert worker.run_once(store["s"], FakeOllama(), _FakeManager(fake)) is True
    assert did in fake.docs  # lightrag got the insert
    assert [c for c in store["s"].chunks if c["document_id"] == did]
    assert store["s"].documents[did]["status"] == "ready"


def test_worker_lightrag_failure_still_populates_chunks(store, tmp_path):
    worker = _load_worker()
    doc = store["s"].create_document("ok.txt", store["a"]["id"], False, "u")
    did = doc["document"]["id"]
    (tmp_path / did).write_bytes(b"acme refund policy text here")
    worker.UPLOAD_DIR = str(tmp_path)

    class _Boom(FakeLightRAG):
        async def ainsert(self, *a, **k):
            raise RuntimeError("lightrag down")

    assert worker.run_once(store["s"], FakeOllama(), _FakeManager(_Boom())) is True
    assert [c for c in store["s"].chunks if c["document_id"] == did]
    assert store["s"].documents[did]["status"] == "ready"
