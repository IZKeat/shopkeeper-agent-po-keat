import asyncio
from typing import Optional

from huggingface_hub import AsyncInferenceClient

from app.conf.app_config import EmbeddingConfig, app_config


class EmbeddingClientManager:
    def __init__(self,config:EmbeddingConfig):
        self.client = None
        self.config = config

    def _get_url(self):
        url  = f"http://{self.config.host}:{self.config.port}"
        return url

    def init(self):
        self.client = AsyncInferenceClient(base_url=self._get_url())

embedding_client_manager = EmbeddingClientManager(app_config.embedding)

if __name__ == "__main__":
    embedding_client_manager.init()
    client = embedding_client_manager.client

    async def test_embedding():
        result = await client.feature_extraction("what is embedding")
        print(result)

    asyncio.run(test_embedding())









    
