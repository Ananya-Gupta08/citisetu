from uuid import UUID

from fastapi import APIRouter, Request

router = APIRouter(prefix="/dev/uploads", tags=["dev-uploads"])


@router.post("/{upload_id}")
async def upload_dev_asset(upload_id: UUID, request: Request):
    await request.body()
    return {"uploadId": str(upload_id), "status": "stored"}


@router.put("/{upload_id}")
async def upload_dev_asset_put(upload_id: UUID, request: Request):
    await request.body()
    return {"uploadId": str(upload_id), "status": "stored"}
