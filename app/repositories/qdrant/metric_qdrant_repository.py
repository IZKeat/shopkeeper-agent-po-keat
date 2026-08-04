from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
from app.conf.app_config import load_config
import uuid

app_config = load_config()
NAMESPACE = uuid.NAMESPACE_DNS


class MetricQdrantRepository:                          # ← 改类名
    collection_name = "metric_info_collection"         # ← 改 collection 名

    def __init__(self, client: QdrantClient):
        self.client = client

    def ensure_collection(self):
        if not self.client.collection_exists(self.collection_name):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=app_config.qdrant.embedding_size,
                    distance=Distance.COSINE,
                ),
            )

    def upsert(self, ids, embeddings, payloads, batch_size=10):
        points = []
        for id, vector, payload in zip(ids, embeddings, payloads):
            points.append(PointStruct(
                id=str(uuid.uuid5(NAMESPACE, id)),
                vector=vector,
                payload=payload,
            ))

        for i in range(0, len(points), batch_size):
            self.client.upsert(
                collection_name=self.collection_name,
                points=points[i:i+batch_size],
            )