from dataclasses import asdict

from elasticsearch import AsyncElasticsearch
from elasticsearch.helpers import async_bulk
from app.entities.value_info import ValueInfo


class ValueESRepository:
    index_name = "value_info_index"
    index_mappings = {
        # Disable dynamic mapping, so writes can't silently create uncontrolled fields
        "dynamic": False,
        "properties": {
            "id": {"type": "keyword"},
            "value": {
                "type": "text",
                "analyzer": "ik_max_word",
                "search_analyzer": "ik_smart"
            },
            "column_id": {"type": "keyword"}
        }
    }

    def __init__(self, client: AsyncElasticsearch):
        self.client = client

    async def ensure_index(self):
        if not await self.client.indices.exists(index=self.index_name):
            await self.client.indices.create(
                index=self.index_name, mappings=self.index_mappings
            )


    async def index(self, value_infos: list[ValueInfo]):
        if not value_infos:
            return

        actions = [{
            "_id":value_info.id,
            "_index":self.index_name,
            "_source":asdict(value_info)}
            for value_info in value_infos
        ]
        await async_bulk(self.client, actions)

    async def search(
            self,keywords:str,score_threshold:float=0.6,limit:int=20
    ) ->list[ValueInfo]:
        resp = await self.client.search(
            index=self.index_name,
            query={
                # match_phrase requires terms in order and adjacent, unlike match's
                # default OR-per-term semantics — otherwise "North China" fans out to
                # every "China"-containing region (South/East/Central/...) since they
                # all share the "China" token once tokenized.
                "match_phrase":{
                    "value":keywords
                }
            },
            size=limit,
            min_score=score_threshold,
        )

        return [ValueInfo(**hit["_source"]) for hit in resp["hits"]["hits"]]

if __name__ == "__main__":
    import asyncio
    from app.clients.es_connection import create_es_client
    from app.conf.app_config import load_config

    async def test():
        config = load_config()
        client = create_es_client(config)
        repo = ValueESRepository(client)
        await repo.ensure_index()
        print(await client.indices.get(index=ValueESRepository.index_name))

    asyncio.run(test())
