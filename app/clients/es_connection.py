from elasticsearch import Elasticsearch
from app.conf.app_config import load_config

def create_es_client(config):
    host = config.es.host
    port = config.es.port
    url = f"http://{host}:{port}"
    client = Elasticsearch(hosts=url)
    return client

if __name__ == "__main__":
    config = load_config() 
    client = create_es_client(config)
    print(client.info())
 
    

