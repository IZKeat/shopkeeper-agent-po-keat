from app.clients.qdrant_connection import create_qdrant_client
from app.conf.app_config import AppConfig, app_config


class QdrantClientManager:
    def __init__(self, config: AppConfig):
        self.client = None
        self.config = config

    def init(self):
        self.client = create_qdrant_client(self.config)

    async def close(self):
        await self.client.close()


qdrant_client_manager = QdrantClientManager(app_config)
