"""LRU pool of LightRAG instances, one per account workspace."""
import asyncio
import os
from collections import OrderedDict

from lightrag import LightRAG
from lightrag.llm.ollama import ollama_model_complete, ollama_embed
from lightrag.utils import EmbeddingFunc
from functools import partial


class LightRAGManager:
    def __init__(self, settings, capacity: int = 50):
        self.settings = settings
        self.capacity = capacity
        self._cache: OrderedDict[str, LightRAG] = OrderedDict()
        self._lock = asyncio.Lock()

    async def get(self, workspace: str) -> LightRAG:
        async with self._lock:
            if workspace in self._cache:
                self._cache.move_to_end(workspace)
                return self._cache[workspace]
            if len(self._cache) >= self.capacity:
                _, instance = self._cache.popitem(last=False)
                try:
                    await instance.finalize_storages()
                except Exception:
                    pass
            instance = await self._create(workspace)
            self._cache[workspace] = instance
            return instance

    async def _create(self, workspace: str) -> LightRAG:
        embed_dim = self.settings.EMBED_DIM
        rag = LightRAG(
            working_dir=os.getenv("LIGHTRAG_WORKING_DIR", "/data/lightrag"),
            workspace=workspace,
            llm_model_func=ollama_model_complete,
            llm_model_name=self.settings.OLLAMA_GEN_MODEL,
            llm_model_kwargs={
                "host": self.settings.OLLAMA_URL,
                "options": {"num_ctx": 4096, "num_predict": 4096, "think": False},
                "timeout": 300,
            },
            embedding_func=EmbeddingFunc(
                embedding_dim=embed_dim,
                max_token_size=8192,
                func=partial(
                    ollama_embed.func,
                    embed_model=self.settings.OLLAMA_EMBED_MODEL,
                    host=self.settings.OLLAMA_URL,
                ),
            ),
            graph_storage="PGTableGraphStorage",
            vector_storage="PGVectorStorage",
            doc_status_storage="PGDocStatusStorage",
            kv_storage="PGKVStorage",
        )
        await rag.initialize_storages()
        return rag

    async def close_all(self) -> None:
        async with self._lock:
            for instance in self._cache.values():
                try:
                    await instance.finalize_storages()
                except Exception:
                    pass
            self._cache.clear()
