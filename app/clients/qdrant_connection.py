from qdrant_client import AsyncQdrantClient
from app.conf.app_config import load_config

def create_qdrant_client(config):
    host =  config.qdrant.host
    port =  config.qdrant.port
    client = AsyncQdrantClient(host=host,port=port)
    return client

if __name__ == "__main__":
    import asyncio

    async def test():
        config = load_config()
        client = create_qdrant_client(config)
        print(await client.get_collections())

    asyncio.run(test())
    



    
