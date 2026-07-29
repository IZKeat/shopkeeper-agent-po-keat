from app.entities.table_info import TableInfo
from app.entities.column_info import ColumnInfo
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMysqlRepository
from app.clients.mysql_client_manager import dw_mysql_client_manager, meta_mysql_client_manager
from app.core.log import logger
from omegaconf import OmegaConf

class MetaKnowledgeService:
    def __init__(self,dw_session_factory,meta_session_factory,column_qdrant_repository,embedding_client):
        self.dw_session_factory = dw_session_factory
        self.meta_session_factory = meta_session_factory
        self.column_qdrant_repository = column_qdrant_repository
        self.embedding_client = embedding_client

    async def _save_tables_to_meta_db(self,meta_config):
        table_info_entities_list = []
        column_info_entities_list = []
        for table in meta_config.tables:
           table_info = TableInfo(id=table.name,role=table.role,name=table.name,description=table.description)
           table_info_entities_list.append(table_info)

           async with self.dw_session_factory() as session:
               repo = DWMySQLRepository(session)
               # per-table query: one call returns ALL columns' types → OUTER loop.
               # (get_column_values is per-column → runs in the INNER loop instead.)
               column_types = await repo.get_column_types(table.name)

               for column in table.columns:
                  examples = await repo.get_column_values(table.name,column.name,10)
                  column_info = ColumnInfo(
                      # id = table_name + column_name: same column name (e.g. "id") exists
                      # across many tables; prefix guarantees global uniqueness for later
                      # vector/full-text indexing lookup.
                      id= f"{table.name}.{column.name}",            
                      name= column.name,          
                      type= column_types[column.name],
                      # type from DW, not YAML: real column type is machine-queryable;
                      # forcing manual config risks drift from the actual warehouse.    
                      role= column.role,
                      # examples from DW: real sample values, same reason as type.          
                      examples= examples,      
                      description= column.description,   
                      alias=OmegaConf.to_container(column.alias),        
                      table_id= table.name,      
                  )
                  column_info_entities_list.append(column_info)

        async with self.meta_session_factory() as session:
            async with session.begin():
                repo = MetaMysqlRepository(session)
                repo.save_table_infos(table_info_entities_list)
                repo.save_column_infos(column_info_entities_list)

        return column_info_entities_list

    async def _save_column_info_to_qdrant(self, column_infos:   list[ColumnInfo]): 
        self.column_qdrant_repository.ensure_collection()
        result = []
        for column in column_infos:
            result.append(
                {"id":column.id + "::name",
                "text":column.name,
                 "payload":{"id":column.id}})
            result.append({
                "id":column.id + "::description",
                "text":column.description,
                "payload":{"id":column.id}})
            for i in column.alias:
                result.append({
                    "id":column.id +"::" + i,
                    "text":i,
                    "payload":{"id":column.id}})
        print(len(result))
        print(result[:3])

        texts = [item["text"] for item in result]
        all_embeddings = []
        batch_size = 10
        for i in range(0,len(texts),batch_size):
            batch = texts[i:i+batch_size]
            batch_embedding = await self.embedding_client.feature_extraction(text=batch)
            all_embeddings.extend(batch_embedding)

        ids = [item["id"] for item in result]
        payloads = [item["payload"] for item in result]
        self.column_qdrant_repository.upsert(ids=ids, embeddings=all_embeddings, payloads=payloads)
    
        print(type(all_embeddings))
        print(len(all_embeddings))     






    async def _save_value_info_to_es(self, meta_config, column_infos):
        pass

    async def _save_metrics_to_meta_db(self, meta_config):
        pass

    async def _save_metrics_to_qdrant(self, metric_infos):
        pass

    async def build(self, config_path):
        meta_config = OmegaConf.load(config_path)

        if meta_config.tables:
            column_infos = await self._save_tables_to_meta_db(meta_config)
            logger.info("Saved table and column info to Meta MySQL")
            await self._save_column_info_to_qdrant(column_infos)
            logger.info("Built vector index for column info")
            await self._save_value_info_to_es(meta_config,column_infos)
            logger.info("Built full-text index for column values")

        if meta_config.metrics:
            metrics_infos = await self._save_metrics_to_meta_db(meta_config)
            logger.info("Saved metric info to Meta MySQL")
            await self._save_metrics_to_qdrant(metrics_infos)
            logger.info("Built vector index for metric info")

            
                                   # ← 编排中枢也在这里
    
        
if __name__ == "__main__":
    import asyncio
    from omegaconf import OmegaConf
    from pathlib import Path
    from app.clients.mysql_client_manager import dw_mysql_client_manager, meta_mysql_client_manager
    from app.repositories.qdrant.column_qdrant_repository import ColumnQdrantRepository
    from app.clients.qdrant_connection import create_qdrant_client
    from app.clients.embedding_client_manager import embedding_client_manager
    from app.conf.app_config import load_config

    config  = load_config()
    client = create_qdrant_client(config)
    column_qdrant_repository = ColumnQdrantRepository(client)
    embedding_client_manager.init()
    embedding_client = embedding_client_manager.client
    yaml_path = Path(__file__).parent.parent / "conf" / "meta_config.yaml"

    dw_mysql_client_manager.init()
    meta_mysql_client_manager.init()

    service = MetaKnowledgeService(
        dw_mysql_client_manager.session_factory,
        meta_mysql_client_manager.session_factory,
        column_qdrant_repository,
        embedding_client,
    )
    asyncio.run(service.build(yaml_path))