"""In-memory fake LightRAG for hermetic tests."""
import asyncio


class FakeLightRAG:
    def __init__(self):
        self.docs = {}  # doc_id -> {"content": str, "chunks": [str]}

    async def initialize_storages(self):
        return None

    async def finalize_storages(self):
        return None

    async def ainsert(self, input, ids=None, file_paths=None, track_id=None, **kw):
        text = input if isinstance(input, str) else (input[0] if input else "")
        did = ids if isinstance(ids, str) else (ids[0] if ids else None)
        if did is None:
            import hashlib
            did = hashlib.md5(text.encode()).hexdigest()
        self.docs[did] = {"content": text, "chunks": [text]}
        return track_id or did

    async def aquery(self, query, param=None):
        # LightRAG.aquery returns a str (answer); mirror the real contract.
        if not self.docs:
            return ""
        return "lightrag answer"

    async def adelete_by_doc_id(self, doc_id, delete_llm_cache=False):
        self.docs.pop(doc_id, None)
        return type("R", (), {"status": "success", "doc_id": doc_id,
                              "message": "ok", "status_code": 200,
                              "file_path": None})()
