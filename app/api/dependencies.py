from typing import Annotated

from fastapi import Depends
from huggingface_hub import AsyncInferenceClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.embedding_client_manager import embedding_client_manager
from app.clients.es_client_manager import es_client_manager
from app.clients.mysql_client_manager import (
    dw_mysql_client_manager,
    meta_mysql_client_manager,
)
from app.clients.qdrant_client_manager import qdrant_client_manager
from app.repositories.elasticsearch.value_es_repository import ValueESRepository
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMysqlRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository
from app.services.query_service import QueryService


async def get_meta_session():
    """Create a per-request session against the metadata database"""

    # Cleanup after yield is handled by the async with block; FastAPI resumes
    # this generator once the request finishes to run the exit logic
    async with meta_mysql_client_manager.session_factory() as meta_session:
        yield meta_session


async def get_dw_session():
    """Create a per-request session against the data warehouse database"""

    async with dw_mysql_client_manager.session_factory() as dw_session:
        yield dw_session


async def get_meta_mysql_repository(
    session: Annotated[AsyncSession, Depends(get_meta_session)],
) -> MetaMysqlRepository:
    """Build the metadata repository on top of the request-scoped session"""

    return MetaMysqlRepository(session)


async def get_dw_mysql_repository(
    session: Annotated[AsyncSession, Depends(get_dw_session)],
) -> DWMySQLRepository:
    """Build the data warehouse repository on top of the request-scoped session"""

    return DWMySQLRepository(session)


async def get_column_qdrant_repository() -> ColumnQdrantRepository:
    """Build the column vector-search repository"""

    return ColumnQdrantRepository(qdrant_client_manager.client)


async def get_metric_qdrant_repository() -> MetricQdrantRepository:
    """Build the metric vector-search repository"""

    return MetricQdrantRepository(qdrant_client_manager.client)


async def get_value_es_repository() -> ValueESRepository:
    """Build the column-value full-text search repository"""

    return ValueESRepository(es_client_manager.client)


async def get_embedding_client() -> AsyncInferenceClient:
    """Return the embedding client initialized during app startup"""

    return embedding_client_manager.client


async def get_query_service(
    meta_mysql_repository: Annotated[
        MetaMysqlRepository, Depends(get_meta_mysql_repository)
    ],
    embedding_client: Annotated[AsyncInferenceClient, Depends(get_embedding_client)],
    dw_mysql_repository: Annotated[DWMySQLRepository, Depends(get_dw_mysql_repository)],
    column_qdrant_repository: Annotated[
        ColumnQdrantRepository, Depends(get_column_qdrant_repository)
    ],
    metric_qdrant_repository: Annotated[
        MetricQdrantRepository, Depends(get_metric_qdrant_repository)
    ],
    value_es_repository: Annotated[ValueESRepository, Depends(get_value_es_repository)],
) -> QueryService:
    """Assemble the business service needed to serve one query"""

    # QueryService only receives already-constructed dependencies; it doesn't
    # care where any of them actually came from
    return QueryService(
        meta_mysql_repository=meta_mysql_repository,
        embedding_client=embedding_client,
        dw_mysql_repository=dw_mysql_repository,
        column_qdrant_repository=column_qdrant_repository,
        metric_qdrant_repository=metric_qdrant_repository,
        value_es_repository=value_es_repository,
    )
