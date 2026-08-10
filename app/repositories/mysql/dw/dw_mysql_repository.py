from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class DWMySQLRepository:
    """Responsible for querying the actual table structure and sample field values of the data warehouse"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_column_types(self, table_name: str) -> dict[str, str]:
        sql = f"show columns from {table_name}"
        result = await self.session.execute(text(sql))
        return {row.Field:row.Type for row in result.fetchall()}

    async def get_column_values(self, table_name: str, column_name: str, limit: int | None = None):
        limit_clause = f"limit {limit}" if limit is not None else ""
        sql = f"select distinct {column_name} from {table_name} {limit_clause}"
        result = await self.session.execute(text(sql))
        return result.scalars().fetchall()

    async def get_db_info(self):
        """Read the dialect and version of the current data warehouse database, for use in SQL generation prompts"""

        sql = "select version()"
        result = await self.session.execute(text(sql))
        version = result.scalar()

        # dialect comes from the database dialect currently bound to the SQLAlchemy session, e.g. mysql
        dialect = self.session.bind.dialect.name
        return {"dialect": dialect, "version": version}

    async def validate(self,sql:str):
        sql = f"explain {sql}"
        await self.session.execute(text(sql))

    async def run(self,sql:str):
        result = await self.session.execute(text(sql))
        return [dict(row) for row in result.mappings().fetchall()]




if __name__ == "__main__":
    import asyncio
    from app.clients.mysql_client_manager import dw_mysql_client_manager

    dw_mysql_client_manager.init()

    async def test():
        async with dw_mysql_client_manager.session_factory() as session:
            repo = DWMySQLRepository(session)
            types = await repo.get_column_types("fact_order")
            print("types:", types)
            values = await repo.get_column_values("dim_region", "region_name", 10)
            print("values:", values)
            all_values = await repo.get_column_values("dim_region", "region_name")
            print("all_values count:", len(all_values))
            print("all_values:", all_values)

    asyncio.run(test())

    

        
