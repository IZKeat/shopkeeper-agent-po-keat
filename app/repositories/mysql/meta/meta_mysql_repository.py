# app/repositories/mysql/meta/meta_mysql_repository.py
from sqlalchemy.ext.asyncio import AsyncSession
from app.entities.table_info import TableInfo
from app.entities.column_info import ColumnInfo
from app.repositories.mysql.meta.mappers.table_info_mapper import TableInfoMapper
from app.repositories.mysql.meta.mappers.column_info_mapper import ColumnInfoMapper
from app.entities.metric_info import MetricInfo
from app.repositories.mysql.meta.mappers.metric_info_mapper import MetricInfoMapper
from app.entities.column_metric import ColumnMetric
from app.repositories.mysql.meta.mappers.column_metric_mapper import ColumnMetricMapper

class MetaMysqlRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    def save_table_infos(self, table_infos: list[TableInfo]):
        models = []
        for table_info in table_infos:
            model = TableInfoMapper.to_model(table_info)
            models.append(model)
        self.session.add_all(models)


    def save_column_infos(self, column_infos: list[ColumnInfo]):
        models = []
        for column_info in column_infos:
            model = ColumnInfoMapper.to_model(column_info)
            models.append(model)
        self.session.add_all(models)


    def save_metric_infos(self, metric_infos: list[MetricInfo]):
        models = []
        for metric_info in metric_infos:
            model = MetricInfoMapper.to_model(metric_info)
            models.append(model)
        self.session.add_all(models)

    def save_column_metrics(self,column_metrics: list[ColumnMetric]):
        models = []
        for column_metric in column_metrics:
            model = ColumnMetricMapper.to_model(column_metric)
            models.append(model)
        self.session.add_all(models)

    

     
            