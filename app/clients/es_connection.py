from elasticsearch import AsyncElasticsearch
from app.conf.app_config import load_config

def create_es_client(config):
    host = config.es.host
    port = config.es.port
    url = f"http://{host}:{port}"
    client = AsyncElasticsearch(hosts=url)
    return client

if __name__ == "__main__":
    import asyncio

    async def test():
        config = load_config()
        client = create_es_client(config)
        print(await client.info())

    asyncio.run(test())
 
    

