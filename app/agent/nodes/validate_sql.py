from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState
from app.core.log import logger
from app.repositories.mysql.dw.dw_mysql_repository import DWMySQLRepository


async def validate_sql(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    step = "Validate SQL"
    writer = runtime.stream_writer
    writer({"type": "progress", "step": step, "status": "running"})

    sql = state["sql"]

    dw_mysql_repository:DWMySQLRepository=runtime.context["dw_mysql_repository"]

    # Unlike other nodes, an EXPLAIN failure here is an expected business branch
    # (bad SQL -> correct_sql), not a system failure, so we never raise - the
    # graph's conditional edge routes on state["error"] instead. We still mark
    # the step as "error" so the frontend visibly flags this step before
    # correct_sql kicks in, rather than silently reporting success.
    try:
        await dw_mysql_repository.validate(sql)
        logger.info("grammer correct")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"error":None}
    except Exception as e:
        logger.info(f"sql grammer error,{e}")
        writer({"type": "progress", "step": step, "status": "error"})
        return {"error":str(e)}


