# app/repositories/mysql/meta/meta_mysql_repository.py
from sqlalchemy.ext.asyncio import AsyncSession
from app.entities.table_info import TableInfo
from app.entities.column_info import ColumnInfo
from app.repositories.mysql.meta.mappers.table_info_mapper import TableInfoMapper
from app.repositories.mysql.meta.mappers.column_info_mapper import ColumnInfoMapper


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
            