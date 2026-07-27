from app.entities.table_info import TableInfo
from app.entities.column_info import ColumnInfo
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMysqlRepository
from app.clients.mysql_client_manager import dw_mysql_client_manager, meta_mysql_client_manager
from omegaconf import OmegaConf

class MetaKnowledgeService:
    def __init__(self,dw_session_factory,meta_session_factory):
        self.dw_session_factory = dw_session_factory
        self.meta_session_factory = meta_session_factory

    async def _save_tables_to_meta_db(self,tables):
        table_info_entities_list = []
        column_info_entities_list = []
        for table in tables:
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
        
if __name__ == "__main__":
    import asyncio
    from omegaconf import OmegaConf
    from pathlib import Path
    from app.clients.mysql_client_manager import dw_mysql_client_manager, meta_mysql_client_manager

    yaml_path = Path(__file__).parent.parent / "conf" / "meta_config.yaml"
    config = OmegaConf.load(yaml_path)
    tables = config.tables

    dw_mysql_client_manager.init()
    meta_mysql_client_manager.init()

    service = MetaKnowledgeService(
        dw_mysql_client_manager.session_factory,
        meta_mysql_client_manager.session_factory,
    )
    asyncio.run(service._save_tables_to_meta_db(tables))