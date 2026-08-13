from langgraph.runtime import Runtime
from app.core.log import logger
import spacy


from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState

nlp = spacy.load("en_core_web_sm")


def _strip_leading_determiners(span):
    # noun_chunks keep leading articles ("the total sales amount"); strip them
    # so the embedded text matches schema phrasing ("total sales amount") more closely.
    start = 0
    while start < len(span) and span[start].pos_ == "DET":
        start += 1
    return span[start:].text


async def extract_keywords(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    step = "Extract Keywords"
    writer = runtime.stream_writer
    writer({"type": "progress", "step": step, "status": "running"})

    try:
        query = state["query"]
        doc = nlp(query)

        keywords = set()
        # entities keep multi-word proper nouns intact, e.g. "North China" instead of "North" + "China"
        for ent in doc.ents:
            keywords.add(ent.text)
        # noun chunks keep noun phrases intact, e.g. "total sales amount" instead of
        # atomizing into "total"/"sales"/"amount" separately (each of which recalls noisy,
        # unrelated columns on its own since a bare word carries too little context)
        for chunk in doc.noun_chunks:
            text = _strip_leading_determiners(chunk)
            if text:
                keywords.add(text)

        keywords = list(keywords | {query})
        logger.info(f" get keywords : {keywords}")
        writer({"type": "progress", "step": step, "status": "success"})
        return {"keywords": keywords}
    except Exception as e:
        logger.error(f"{step} failed: {e}")
        writer({"type": "progress", "step": step, "status": "error"})
        raise
