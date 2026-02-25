from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import settings
from api.chat import router as chat_router
from api.execute import router as execute_router
from api.skills import router as skills_router
from utils.logger import setup_logger

logger = setup_logger("agent_one", debug_mode=settings.debug_mode)

app = FastAPI(title="Document Extractor Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(execute_router)
app.include_router(skills_router)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=False
    )
