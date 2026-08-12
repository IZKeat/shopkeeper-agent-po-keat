from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.entities.column_info import ColumnInfo
from app.prompt.prompt_loader import load_prompt


async def recall_column(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    step = "Recall Columns"
    writer = runtime.stream_writer
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        keywords = state["keywords"]
        query = state["query"]

        embedding_client = runtime.context["embedding_client"]
        column_qdrant_repository = runtime.context["column_repo"]

        prompt = PromptTemplate(
            template = load_prompt("extend_keywords_for_column_recall"),
            input_variables = ["query"],
        )

        output_parser = JsonOutputParser()
        chain = prompt | llm |output_parser
        result = await chain.ainvoke({"query":query})

        keywords = set(keywords + result)

        column_info_maps:dict[str,ColumnInfo] = {}
        for keyword in keywords:
            embedding = (await embedding_client.feature_extraction(text=keyword))[0].tolist()
            current_column_infos:list[ColumnInfo]=await column_qdrant_repository.search(embedding)
            for column_info in current_column_infos:
                if column_info.id not in column_info_maps:
                    column_info_maps[column_info.id] = column_info

        retrieved_column_infos:list[ColumnInfo]=list(column_info_maps.values())
        logger.info(f"searched column message:{column_info_maps.keys()}")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_column_infos": retrieved_column_infos}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise




