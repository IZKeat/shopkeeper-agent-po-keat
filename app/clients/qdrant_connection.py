from qdrant_client import QdrantClient
from app.conf.app_config import load_config

def create_qdrant_client(config):
    host =  config.qdrant.host
    port =  config.qdrant.port
    client = QdrantClient(host=host,port=port)
    return client

if __name__ == "__main__":
    config = load_config()
    client = create_qdrant_client(config)
    print(client.get_collections())
    



    
