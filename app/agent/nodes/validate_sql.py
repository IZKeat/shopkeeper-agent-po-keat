from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState
from app.core.log import logger
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository


async def validate_sql(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    writer("validating sql")

    sql = state["sql"]

    dw_mysql_repository:DWMySQLRepository=runtime.context["dw_mysql_repository"]

    try:
        await dw_mysql_repository.validate(sql)
        logger.info("grammer correct")
        return {"error":None}
    except Exception as e:
        logger.info(f"sql grammer error,{e}")
        return {"error":str(e)}


