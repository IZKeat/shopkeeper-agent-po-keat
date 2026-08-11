from app.clients.es_connection import create_es_client
from app.conf.app_config import AppConfig, app_config


class ESClientManager:
    def __init__(self, config: AppConfig):
        self.client = None
        self.config = config

    def init(self):
        self.client = create_es_client(self.config)

    async def close(self):
        await self.client.close()


es_client_manager = ESClientManager(app_config)
