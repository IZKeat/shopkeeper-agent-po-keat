from qdrant_client import AsyncQdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
from app.conf.app_config import load_config
import uuid
from app.entities.metric_info import MetricInfo

app_config = load_config()
NAMESPACE = uuid.NAMESPACE_DNS


class MetricQdrantRepository:
    collection_name = "metric_info_collection"

    def __init__(self, client: AsyncQdrantClient):
        self.client = client

    async def ensure_collection(self):
        if not await self.client.collection_exists(self.collection_name):
            await self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=app_config.qdrant.embedding_size,
                    distance=Distance.COSINE,
                ),
            )

    async def upsert(self, ids, embeddings, payloads, batch_size=10):
        points = []
        for id, vector, payload in zip(ids, embeddings, payloads):
            points.append(PointStruct(
                id=str(uuid.uuid5(NAMESPACE, id)),
                vector=vector,
                payload=payload,
            ))

        for i in range(0, len(points), batch_size):
            await self.client.upsert(
                collection_name=self.collection_name,
                points=points[i:i+batch_size],
            )

    async def search(
            self,embedding:list[float],score_threshold:float =0.6,limit:int=20,
    ) ->list[MetricInfo]:
        result = await self.client.query_points(
            collection_name = self.collection_name,
            query = embedding,
            limit = limit,
            score_threshold = score_threshold,
        )

        return [MetricInfo(**point.payload) for point in result.points]
