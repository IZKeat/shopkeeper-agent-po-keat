from typing import TypedDict

from app.repositories.elasticsearch.value_es_repository import ValueESRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMysqlRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository



from huggingface_hub import AsyncInferenceClient

class DataAgentContext(TypedDict):
    metric_repo:MetricQdrantRepository
    column_repo:ColumnQdrantRepository
    value_repo:ValueESRepository
    embedding_client:AsyncInferenceClient
    meta_mysql_repository: MetaMysqlRepository
    dw_mysql_repository: DWMySQLRepository
    

