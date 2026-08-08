from typing import TypedDict
from app.entities.column_info import ColumnInfo
from app.entities.metric_info import MetricInfo
from app.entities.value_info import ValueInfo



class DataAgentState(TypedDict):
    query: str  # Original user question; entry data read by every downstream node
    error: str  # Set when a node fails; drives conditional edges (correct vs execute), not just a crash log
    keywords:list[str]
    retrieved_value_infos:list[ValueInfo]
    retrieved_column_infos:list[ColumnInfo]
    retrieved_metric_infos:list[MetricInfo]    
    table_infos: list[TableInfoState]  
    metric_infos: list[MetricInfoState]

class MetricInfoState(TypedDict):
    name: str
    description: str
    relevant_columns: list[str]
    alias: list[str]


class ColumnInfoState(TypedDict):
    name: str
    type: str
    role: str
    examples: list
    description: str
    alias: list[str]


class TableInfoState(TypedDict):
    name: str
    role: str
    description: str
    columns: list[ColumnInfoState]


