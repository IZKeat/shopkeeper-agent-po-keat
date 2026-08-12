from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.entities.metric_info import MetricInfo
from app.prompt.prompt_loader import load_prompt
from app.core.log import logger

async def recall_metric(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    step = "Recall Metrics"
    writer = runtime.stream_writer
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        query = state["query"]
        keywords = state["keywords"]
        embedding_client = runtime.context["embedding_client"]
        metric_repo = runtime.context["metric_repo"]

        prompt = PromptTemplate(
            template = load_prompt("extend_keywords_for_metric_recall"),
            input_variables = ["query"],
        )

        output_parser = JsonOutputParser()
        chain = prompt | llm | output_parser
        result = await chain.ainvoke({"query":query})
        keywords = set(keywords + result)

        metric_info_maps:dict[str,MetricInfo]={}
        for keyword in keywords:
            embedding = (await embedding_client.feature_extraction(text=keyword))[0].tolist()
            current_metric_infos:list[MetricInfo]=await metric_repo.search(embedding)
            for metric_info in current_metric_infos:
                if metric_info.id not in metric_info_maps:
                    metric_info_maps[metric_info.id] = metric_info

        retrieved_metric_infos:list[MetricInfo] = list(metric_info_maps.values())

        logger.info(f"recalled metric info: {list(metric_info_maps.keys())}")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"retrieved_metric_infos":retrieved_metric_infos}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise
                

    