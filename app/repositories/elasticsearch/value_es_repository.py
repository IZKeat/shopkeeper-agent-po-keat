from elasticsearch import Elasticsearch
from elasticsearch import helpers


class ValueESRepository:
    index_name = "value_info_index"

    def __init__(self, client: Elasticsearch):
        self.client = client

    def ensure_index(self):
        if not self.client.indices.exists(index=self.index_name):
            self.client.indices.create(
                index=self.index_name,
                body= {
                    "mappings":{
                        "properties":{
                            "value":{
                                "type":"text",
                                "analyzer":"ik_max_word",
                                "search_analyzer":"ik_smart"
                                },
                            "id":{"type":"keyword"},
                            "table_name":{"type":"keyword"}
                        }
                
                    }

                }
            )

    
    def bulk_save(self, value_infos: list[dict]):
        actions = [{
            "_index":self.index_name,
            "_source":value_info}
            for value_info in value_infos
        ]
        helpers.bulk(self.client, actions)

if __name__ == "__main__":
    from app.clients.es_connection import create_es_client
    from app.conf.app_config import load_config

    config = load_config()
    client = create_es_client(config)
    repo = ValueESRepository(client)
    repo.ensure_index()
    print(client.indices.get(index=ValueESRepository.index_name))