from app.entities.table_info import TableInfo
from app.entities.column_info import ColumnInfo
from app.entities.value_info import ValueInfo
from app.core.log import logger
from omegaconf import OmegaConf
from app.conf.meta_config import MetaConfig
from app.entities.metric_info import MetricInfo
from app.entities.column_metric import ColumnMetric
from dataclasses import asdict


class MetaKnowledgeService:
    def __init__(self,dw_mysql_repository,meta_mysql_repository,column_qdrant_repository,embedding_client,value_es_repository,metric_qdrant_repository):
        self.dw_mysql_repository = dw_mysql_repository
        self.meta_mysql_repository = meta_mysql_repository
        self.column_qdrant_repository = column_qdrant_repository
        self.embedding_client = embedding_client
        self.value_es_repository = value_es_repository
        self.metric_qdrant_repository = metric_qdrant_repository
    

    async def _save_tables_to_meta_db(self,meta_config):
        table_info_entities_list = []
        column_info_entities_list = []
        for table in meta_config.tables:
           table_info = TableInfo(id=table.name,role=table.role,name=table.name,description=table.description)
           table_info_entities_list.append(table_info)

           # per-table query: one call returns ALL columns' types → OUTER loop.
           # (get_column_values is per-column → runs in the INNER loop instead.)
           column_types = await self.dw_mysql_repository.get_column_types(table.name)

           for column in table.columns:
              examples = await self.dw_mysql_repository.get_column_values(table.name,column.name,10)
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
                  alias=column.alias,
                  table_id= table.name,
              )
              column_info_entities_list.append(column_info)

        async with self.meta_mysql_repository.session.begin():
            await self.meta_mysql_repository.save_table_infos(table_info_entities_list)
            await self.meta_mysql_repository.save_column_infos(column_info_entities_list)

        return column_info_entities_list

    async def _save_column_info_to_qdrant(self, column_infos:   list[ColumnInfo]):
        await self.column_qdrant_repository.ensure_collection()
        result = []
        for column in column_infos:
            result.append(
                {"id":column.id + "::name",
                "text":column.name,
                 "payload":asdict(column)})
            result.append({
                "id":column.id + "::description",
                "text":column.description,
                "payload":asdict(column)})
            for i in column.alias:
                result.append({
                    "id":column.id +"::" + i,
                    "text":i,
                    "payload":asdict(column)})

        texts = [item["text"] for item in result]
        all_embeddings = []
        batch_size = 10
        for i in range(0,len(texts),batch_size):
            batch = texts[i:i+batch_size]
            batch_embedding = await self.embedding_client.feature_extraction(text=batch)
            all_embeddings.extend(batch_embedding)

        ids = [item["id"] for item in result]
        payloads = [item["payload"] for item in result]
        await self.column_qdrant_repository.upsert(ids=ids, embeddings=all_embeddings, payloads=payloads)






    async def _save_value_info_to_es(self, meta_config: MetaConfig, column_infos: list[ColumnInfo]):
        await self.value_es_repository.ensure_index()

        column2sync: dict[str, bool] = {}
        for table in meta_config.tables:
            for column in table.columns:
                column2sync[f"{table.name}.{column.name}"] = column.sync

        value_infos: list[ValueInfo] = []
        for column_info in column_infos:
            sync = column2sync[column_info.id]
            if sync:
                current_column_values = await self.dw_mysql_repository.get_column_values(
                    column_info.table_id, column_info.name, 100000
                )
                current_values_infos = [
                    ValueInfo(
                        id=f"{column_info.id}.{current_column_value}",
                        value=current_column_value,
                        column_id=column_info.id,
                    )
                    for current_column_value in current_column_values
                ]
                value_infos.extend(current_values_infos)

        await self.value_es_repository.index(value_infos)


    async def _save_metrics_to_meta_db(self, meta_config):
        metric_info_entities_list = []
        column_metric_entity_list = []
        for metric in meta_config.metrics:
            metric_info = MetricInfo(
            id=metric.name,
             name=metric.name,
             description=metric.description,
             relevant_columns=metric.relevant_columns,
             alias=metric.alias)
            for column in metric.relevant_columns:
                column_metric_info = ColumnMetric(column_id=column,metric_id=metric.name)
                column_metric_entity_list.append(column_metric_info)

            metric_info_entities_list.append(metric_info)

        async with self.meta_mysql_repository.session.begin():
            await self.meta_mysql_repository.save_metric_infos(metric_info_entities_list)
            await self.meta_mysql_repository.save_column_metrics(column_metric_entity_list)

        return metric_info_entities_list
    



    async def _save_metrics_to_qdrant(self, metric_infos):
        await self.metric_qdrant_repository.ensure_collection()
        result = []
        for metric in metric_infos:
            result.append(
                {"id":metric.id + "::name",
                "text":metric.name,
                "payload": asdict(metric)})
            result.append(
                {"id":metric.id +"::description",
                 "text":metric.description,
                 "payload":asdict(metric)})
            for alias in metric.alias:
                result.append({
                    "id":metric.id +"::" + alias,
                    "text":alias,
                    "payload":asdict(metric)
                })

        

        texts = [item["text"] for item in result]
        all_embeddings = []
        batch_size = 10
        for i in range(0,len(texts),batch_size):
            batch = texts[i:i+batch_size]
            batch_embedding = await self.embedding_client.feature_extraction(text=batch)
            all_embeddings.extend(batch_embedding)

        ids = [item["id"] for item in result]
        payloads = [item["payload"] for item in result]
        await self.metric_qdrant_repository.upsert(ids=ids, embeddings=all_embeddings, payloads=payloads)
       
    



    

        

    async def build(self, config_path):
        context = OmegaConf.load(config_path)
        schema = OmegaConf.structured(MetaConfig)
        meta_config: MetaConfig = OmegaConf.to_object(OmegaConf.merge(schema, context))

        if meta_config.tables:
            column_infos = await self._save_tables_to_meta_db(meta_config)
            logger.info("Saved table and column info to Meta MySQL")
            await self._save_column_info_to_qdrant(column_infos)
            logger.info("Built vector index for column info")
            await self._save_value_info_to_es(meta_config, column_infos)
            logger.info("Built full-text index for column values")

        if meta_config.metrics:
            metrics_infos = await self._save_metrics_to_meta_db(meta_config)
            logger.info("Saved metric info to Meta MySQL")
            await self._save_metrics_to_qdrant(metrics_infos)
            logger.info("Built vector index for metric info")