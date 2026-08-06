import asyncio
from pathlib import Path

from app.clients.mysql_client_manager import dw_mysql_client_manager, meta_mysql_client_manager
from app.clients.embedding_client_manager import embedding_client_manager
from app.clients.qdrant_connection import create_qdrant_client
from app.clients.es_connection import create_es_client
from app.conf.app_config import load_config
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMysqlRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository
from app.repositories.elasticsearch.value_es_repository import ValueESRepository
from app.services.meta_knowledge_service import MetaKnowledgeService


async def build(config_path: Path):
    meta_mysql_client_manager.init()
    dw_mysql_client_manager.init()
    embedding_client_manager.init()

    config = load_config()
    qdrant_client = create_qdrant_client(config)
    es_client = create_es_client(config)

    async with (
        meta_mysql_client_manager.session_factory() as meta_session,
        dw_mysql_client_manager.session_factory() as dw_session,
    ):
        meta_mysql_repository = MetaMysqlRepository(meta_session)
        dw_mysql_repository = DWMySQLRepository(dw_session)
        column_qdrant_repository = ColumnQdrantRepository(qdrant_client)
        metric_qdrant_repository = MetricQdrantRepository(qdrant_client)
        value_es_repository = ValueESRepository(es_client)

        service = MetaKnowledgeService(
            dw_mysql_repository=dw_mysql_repository,
            meta_mysql_repository=meta_mysql_repository,
            column_qdrant_repository=column_qdrant_repository,
            embedding_client=embedding_client_manager.client,
            value_es_repository=value_es_repository,
            metric_qdrant_repository=metric_qdrant_repository,
        )

        await service.build(config_path)

    await es_client.close()


if __name__ == "__main__":
    yaml_path = Path(__file__).parent.parent / "conf" / "meta_config.yaml"
    asyncio.run(build(yaml_path))
