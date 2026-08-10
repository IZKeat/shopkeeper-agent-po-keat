from fastapi import FastAPI
from app.api.routers.query_router import query_router

app =FastAPI()
app.include_router(query_router)


if __name__ == "__main__":
    main()
