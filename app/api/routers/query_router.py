import asyncio

from fastapi import APIRouter
from starlette.responses import StreamingResponse

from app.api.schema.query_schema import QuerySchema

query_router = APIRouter()

async def fake_streamer(query:QuerySchema):
    for i in range(10):
        await asyncio.sleep(0.5)
        yield f"data: step{i}:\n\n"

@query_router.post("/api/query")
async def query_handler(query:QuerySchema):
     return StreamingResponse(fake_streamer(query),media_type="text/event-stream")