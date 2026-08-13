from qdrant_client import AsyncQdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
from app.conf.app_config import load_config
from app.entities.column_info import ColumnInfo
import uuid


app_config = load_config()
NAMESPACE = uuid.NAMESPACE_DNS


class ColumnQdrantRepository:
    collection_name = "column_info_collection"

    def __init__(self, client: AsyncQdrantClient):
        self.client = client

    async def ensure_collection(self):
        # Idempotency guard: check-then-create so this build script can rerun
        # without a "collection already exists" error from Qdrant.
        if not await self.client.collection_exists(self.collection_name):
            await self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=app_config.qdrant.embedding_size,
                    distance=Distance.COSINE,  # semantic similarity search → cosine, not L2
                ),
            )

    async def upsert(self, ids, embeddings, payloads, batch_size=10):
        points = []
        for id, vector, payload in zip(ids, embeddings, payloads):
            points.append(PointStruct(
                # Deterministic id via uuid5(SHA-1 hash): same table.column always
                # maps to the same UUID → rerun overwrites instead of piling up
                # duplicates (uuid4 would be random → new point every run).
                # Qdrant rejects raw strings as ids; only int or UUID allowed.
                id=str(uuid.uuid5(NAMESPACE, id)),
                vector=vector,
                # Human-readable table/column kept here: the id is now an opaque
                # UUID, so payload is how we recover "which field is this" on search.
                payload=payload,
            ))

        # Batch sends: one huge request (many 1024-dim vectors) risks size/timeout
        # limits; split into smaller upserts for reliability.
        for i in range(0, len(points), batch_size):
            await self.client.upsert(
                collection_name=self.collection_name,
                points=points[i:i+batch_size],
            )

    async def search(
            self,embedding:list[float],score_threshold:float =0.7,limit:int = 20
    ) -> list[ColumnInfo]:
        result = await self.client.query_points(
            collection_name = self.collection_name,
            query=embedding,
            limit=limit,
            score_threshold=score_threshold,

        )
        # Points only carry the raw payload dict; rebuild ColumnInfo so callers
        # get the same type the rest of the pipeline (state, recall_column) expects.
        return [ColumnInfo(**point.payload) for point in result.points]



if __name__ == "__main__":
    import asyncio

    async def test():
        client = AsyncQdrantClient(host=app_config.qdrant.host, port=app_config.qdrant.port)

        repo = ColumnQdrantRepository(client)
        await repo.ensure_collection()

        ids = ["orders.order_id", "orders.amount", "users.user_name"]
        embeddings = [[0.1] * 1024, [0.2] * 1024, [0.3] * 1024]
        payloads = [
            {"table_name": "orders", "column_name": "order_id"},
            {"table_name": "orders", "column_name": "amount"},
            {"table_name": "users", "column_name": "user_name"},
        ]

        await repo.upsert(ids, embeddings, payloads)

        count = await client.count(repo.collection_name)
        print("upsert done, points count:", count.count)

    asyncio.run(test())

        