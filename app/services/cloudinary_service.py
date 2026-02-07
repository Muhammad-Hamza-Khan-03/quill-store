import cloudinary
import cloudinary.uploader
from app.core.config import settings

class CloudinaryService:
    def __init__(self):
        cloudinary.config(
            cloud_name=settings.CLOUDINARY_CLOUD_NAME,
            api_key=settings.CLOUDINARY_API_KEY,
            api_secret=settings.CLOUDINARY_API_SECRET,
            secure=True
        )

    async def upload_image(self, file, folder=None):
        try:
            # Prepare upload parameters
            upload_params = {
                "folder": folder or settings.CLOUDINARY_FOLDER,
                "resource_type": "image"
            }
            
            # Use upload preset if configured
            if settings.CLOUDINARY_UPLOAD_PRESET:
                upload_params["upload_preset"] = settings.CLOUDINARY_UPLOAD_PRESET

            # For bytes-like objects or files
            result = cloudinary.uploader.upload(
                file,
                **upload_params
            )
            return {
                "url": result.get("secure_url"),
                "public_id": result.get("public_id")
            }
        except Exception as e:
            import traceback
            print(f"Cloudinary upload error: {e}")
            traceback.print_exc()
            return None

    async def delete_image(self, public_id: str):
        try:
            result = cloudinary.uploader.destroy(public_id)
            return result.get("result") == "ok"
        except Exception as e:
            print(f"Cloudinary delete error: {e}")
            return False

cloudinary_service = CloudinaryService()
