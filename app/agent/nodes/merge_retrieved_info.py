from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.state import (
    ColumnInfoState,
    DataAgentState,
    MetricInfoState,
    TableInfoState,
)
from app.core.log import logger
from app.entities.column_info import ColumnInfo
from app.entities.metric_info import MetricInfo
from app.entities.table_info import TableInfo
from app.entities.value_info import ValueInfo

async def merge_retrieved_info(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    writer("Merging retrieved info")

    retrieved_column_infos:list[ColumnInfo]=state["retrieved_column_infos"]
    retrieved_value_infos:list[ValueInfo]=state["retrieved_value_infos"]
    retrieved_metric_infos:list[MetricInfo]=state["retrieved_metric_infos"]

    meta_mysql_repository = runtime.context["meta_mysql_repository"]


    retrieved_column_infos_map:dict[str,ColumnInfo]={
        retrieved_column_info.id : retrieved_column_infos
        for retrieved_column_info in retrieved_column_infos
    }

    for retrieved_metric_info in retrieved_metric_infos:
        for relevant_column in retrieved_metric_info.relevant_columns:
            if relevant_column not in retrieved_column_infos_map:
                column_info:ColumnInfo=await meta_mysql_repository.get_column_info_by_id(relevant_column)

            retrieved_column_infos_map[relevant_column]=column_info


    for retrieved_value_info in retrieved_value_infos:
        value = retrieved_value_info.value
        column_id = retrieved_value_info.column_id
        if column_id not in retrieved_column_infos_map:
            column_info:ColumnInfo=await meta_mysql_repository.get_column_info_by_id(column_id)
        retrieved_column_infos_map[column_id]=column_info
        if value not in retrieved_column_infos_map[column_id].examples:
            retrieved_column_infos_map[column_id].examples.append(value)

    table_to_column_map:dict[str,list[ColumnInfo]]={}
    for column_info in retrieved_column_infos_map.values():
        table_id = column_info.table_id
        if table_id not in table_to_column_map:
            table_to_column_map[table_id]=[]
        table_to_column_map[table_id].append(column_info)


    # Backfill each table's primary/foreign key columns even if recall missed them —
    # a bare foreign key like region_id has no query-relevant semantics, so vector
    # search rarely surfaces it, yet the SQL generator needs it to build JOINs.
    for table_id in table_to_column_map.keys():
        # TODO: get_key_columns_by_table_id is not yet implemented on
        # MetaMysqlRepository (app/repositories/mysql/meta/meta_mysql_repository.py).
        key_columns:list[ColumnInfo]=await meta_mysql_repository.get_key_columns_by_table_id(table_id)
        # FIXME: ColumnInfo.id is typed str (see ColumnInfo entity), so this should be list[str].
        ids:list[int]=[column_info.id for column_info in table_to_column_map[table_id]]
        for key_column in key_columns:
            if key_column.id not in ids:
                table_to_column_map[table_id].append(key_column)

    # Convert the raw ColumnInfo/TableInfo entities into the leaner ColumnInfoState/
    # TableInfoState shape so downstream filtering and SQL-generation nodes work
    # against a stable structure instead of the DB-backed entities.
    table_infos:list[TableInfoState]=[]
    for table_id,column_infos in table_to_column_map.items():
        # FIXME: get_table_info_by_id is not implemented on MetaMysqlRepository (only
        # save_* methods exist there) — this call will raise AttributeError at runtime.
        # Also mistyped: the return value is a TableInfo entity, not a TableInfoState.
        table_info:TableInfoState=await meta_mysql_repository.get_table_info_by_id(table_id)
        columns:ColumnInfoState=[
            ColumnInfoState(
                name=column_info.name,
                type=column_info.type,
                role=column_info.role,
                examples=column_info.examples,
                description=column_info.description,
                alias=column_info.alias,
            )
            for column_info in column_infos
        ]
        # FIXME: missing commas between these kwargs — this is a SyntaxError as written.
        table_info_state = TableInfoState(
            name=table_info.name
            role=table_info.role
            description=table_info.description
            columns=columns
        )
        # FIXME: appends table_info (the raw entity fetched above), not table_info_state
        # built just above — the merged state is discarded, and table_info won't support
        # the ['name'] subscript access used in the log line below.
        table_infos.append(table_info)

    metric_infos:list[MetricInfoState]=[
        MetricInfoState(
            name=retrieved_metric_info.name,
            description=retrieved_metric_info.description,
            relevant_columns=retrieved_metric_info.relevant_columns,
            alias=retrieved_metric_info.alias,
        )for retrieved_metric_info in retrieved_metric_infos
    ]

    logger.info(f"merged table_infos message: {[table_info['name'] for table_info in table_infos]}")
    logger.info(f"merged metric_infos message: {[retrieved_metric_info['name'] for retrieved_metric_info in retrieved_metric_infos]}")
    return {"table_infos":table_infos,"metric_infos":metric_infos}


    

    

        



    