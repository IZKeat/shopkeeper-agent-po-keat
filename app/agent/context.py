from typing import TypedDict

from app.repositories.elasticsearch.value_es_repository import ValueESRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository

from langchain_huggingface import HuggingFaceEndpointEmbeddings

class DataAgentContext(TypedDict):
    metric_repo:ColumnQdrantRepository
    column_repo:MetricQdrantRepository
    value_repo:ValueESRepository
    embedding_client:HuggingFaceEndpointEmbeddings

