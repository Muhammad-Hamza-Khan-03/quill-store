from fastapi import Header, HTTPException
from app.core.config import settings


async def get_current_admin(x_admin_key: str = Header(None)):
    # Simple placeholder for admin check
    # In a real app, this would verify a JWT token and check for admin role
    if x_admin_key != settings.X_ADMIN_KEY:
        raise HTTPException(
            status_code=403, detail="Not authorized. Admin key required."
        )
    return True
