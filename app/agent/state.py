from typing import TypedDict
from app.entities.column_info import ColumnInfo
from app.entities.metric_info import MetricInfo
from app.entities.value_info import ValueInfo



class DataAgentState(TypedDict):
    query: str  # Original user question; entry data read by every downstream node
    error: str  # Set when a node fails; drives conditional edges (correct vs execute), not just a crash log
    keywords:list[str]
    retrived_value_infos:list[ValueInfo]
    retrived_column_infos:list[ColumnInfo]
    retrived_metric_infos:list[MetricInfo]

