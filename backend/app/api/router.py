from fastapi import APIRouter

from app.api.endpoints import auth, llm, score, vectordb

api_router = APIRouter()

# Include sub-routers for different API endpoints
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(llm.router, prefix="/llm", tags=["LLM Services"])
api_router.include_router(score.router, prefix="/score", tags=["Score"])
api_router.include_router(vectordb.router, prefix="/vectordb", tags=["Vector Database"])
