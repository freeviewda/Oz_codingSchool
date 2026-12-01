from fastapi import APIRouter

router = APIRouter(prefix="/practice", tags=["Practice"])

@router.get("/hello")
async def hello():
    return {"message": "hello"}