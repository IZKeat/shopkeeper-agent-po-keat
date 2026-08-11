import json

from huggingface_hub import AsyncInferenceClient

from app.agent.context import DataAgentContext
from app.agent.graph import graph
from app.agent.state import DataAgentState
from app.repositories.elasticsearch.value_es_repository import ValueESRepository
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMysqlRepository
from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository


class QueryService:
    def __init__(
        self,
        meta_mysql_repository: MetaMysqlRepository,
        embedding_client: AsyncInferenceClient,
        dw_mysql_repository: DWMySQLRepository,
        column_qdrant_repository: ColumnQdrantRepository,
        metric_qdrant_repository: MetricQdrantRepository,
        value_es_repository: ValueESRepository,
    ):
        # The MySQL repositories handle metadata completion and real data-warehouse reads respectively
        self.meta_mysql_repository = meta_mysql_repository
        self.dw_mysql_repository = dw_mysql_repository

        # Vector search, embedding, and full-text search capabilities needed by the recall pipeline are injected by the dependency layer
        self.embedding_client = embedding_client
        self.column_qdrant_repository = column_qdrant_repository
        self.metric_qdrant_repository = metric_qdrant_repository
        self.value_es_repository = value_es_repository

    async def query(self, query: str):
        # State only holds business data that graph nodes read/write/merge; external tool objects don't go into State
        state = DataAgentState(query=query)

        # Context holds the external dependencies this graph run needs to reuse; nodes read them via runtime.context
        context = DataAgentContext(
            column_repo=self.column_qdrant_repository,
            embedding_client=self.embedding_client,
            metric_repo=self.metric_qdrant_repository,
            value_repo=self.value_es_repository,
            meta_mysql_repository=self.meta_mysql_repository,
            dw_mysql_repository=self.dw_mysql_repository,
        )

        try:
            # stream_mode="custom" corresponds to the progress messages nodes write out via writer(...)
            async for chunk in graph.astream(
                input=state,
                context=context,
                stream_mode="custom",
            ):
                # SSE requires each message to start with "data:" and end with two newlines;
                # dumps (not dump) is used because we need the JSON as a string, not written to a file
                yield f"data: {json.dumps(chunk,ensure_ascii=False,default=str)}\n\n"

        except Exception as e:
            # Once streaming has started, the HTTP status code can no longer change,
            # so the exception is wrapped in the same {"type": ...} shape as normal chunks
            # and sent as an SSE message instead, letting the frontend handle it uniformly
            error = {"type":"error","message":str(e)}
            yield f"data: {json.dumps(error,ensure_ascii=False,default=str)}\n\n"

            
        


       