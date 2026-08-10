from datetime import date

from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState, DateInfoState, DBInfoState
from app.core.log import logger


async def add_extra_context(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """Fill in the date and database environment information needed for SQL generation"""

    dw_mysql_repository = runtime.context["dw_mysql_repository"]

    # Current date information helps the model handle relative time expressions like "today, this month, this quarter, last N days"
    today = date.today()
    date_str = today.strftime("%Y-%m-%d")
    weekday = today.strftime("%A")
    quarter = f"Q{(today.month - 1) // 3 + 1}"
    date_info = DateInfoState(date=date_str, weekday=weekday, quarter=quarter)

    # Database dialect and version affect SQL details such as function names, date arithmetic, and limit syntax
    db = await dw_mysql_repository.get_db_info()
    db_info = DBInfoState(**db)
    logger.info(f"Database info: {db_info}")
    logger.info(f"Date info: {date_info}")
    return {"date_info": date_info, "db_info": db_info}
