from langgraph.runtime import Runtime
from app.core.log import logger
import jieba.analyse


from app.agent.context import DataAgentContext
from app.agent.state import DataAgentState

async def extract_keywords(state:DataAgentState, runtime:Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    writer("Extracting Keywords")

    allow_pos = (
    "n",    # noun: product, order, sales
    "nr",   # person name
    "ns",   # place name: North China, Beijing
    "nt",   # organization name: store, brand, channel
    "nz",   # other proper noun: SKU, GMV, AOV
    "v",    # verb: count, compare, query
    "vn",   # gerund: sales, transaction, refund
    "a",    # adjective: new, valid, active
    "an",   # adj-noun: available, valid, abnormal
    "eng",  # english: GMV, SKU, ROI
    "i",    # idiom
    "l",    # common fixed phrase, e.g. " total sales"
)
    query = state["query"] #from class DataAgentState get query
    keywords = jieba.analyse.extract_tags(query, allowPOS=allow_pos) #through jieba get keywords,only allow "allow_pos" type of words will be taken.
    keywords = list(set(keywords + [query])) 
    logger.info(f" get keywords : {keywords}")
    return {"keywords":keywords}


  


