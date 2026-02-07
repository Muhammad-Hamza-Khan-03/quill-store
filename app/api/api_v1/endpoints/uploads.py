from fastapi import APIRouter, UploadFile, File, HTTPException, status, Depends
from app.services.cloudinary_service import cloudinary_service
from app.api.admin_deps import get_current_admin  # Assuming admin dependency exists

router = APIRouter()

@router.post("/image", status_code=status.HTTP_201_CREATED)
async def upload_image(
    file: UploadFile = File(...),
    current_admin: bool = Depends(get_current_admin)
):
    """
    Upload an image to Cloudinary and return the secure URL.
    """
    if not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be an image"
        )
    
    # Read file content
    content = await file.read()
    
    # Upload to Cloudinary
    upload_result = await cloudinary_service.upload_image(content)
    
    if not upload_result:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload image to Cloudinary"
        )
    
    return {
        "image_url": upload_result["url"],
        "public_id": upload_result["public_id"]
    }

@router.delete("/image", status_code=status.HTTP_200_OK)
async def delete_image(
    public_id: str,
    current_admin: bool = Depends(get_current_admin)
):
    """
    Delete an image from Cloudinary using its public_id.
    """
    success = await cloudinary_service.delete_image(public_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to delete image from Cloudinary. Ensure the public_id is correct."
        )
    
    return {"message": "Image deleted successfully"}
