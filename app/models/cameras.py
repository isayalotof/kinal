"""
Pydantic models for camera management
"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class CameraBase(BaseModel):
    """Base camera model"""
    identifier: str = Field(..., min_length=1, max_length=50, description="Unique camera identifier")
    purpose: str = Field(..., description="Purpose/description of the camera")
    url: Optional[str] = Field(None, description="Camera stream URL")
    install_date: Optional[datetime] = Field(None, description="Installation date")
    is_active: bool = Field(default=True, description="Whether camera is active")

    @field_validator('identifier')
    @classmethod
    def validate_identifier(cls, v: str) -> str:
        """Ensure identifier is alphanumeric with underscores/hyphens"""
        import re
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError("Identifier must be alphanumeric with underscores or hyphens")
        return v


class CameraCreate(CameraBase):
    """Model for creating a new camera"""
    pass


class CameraUpdate(BaseModel):
    """Model for updating camera information"""
    purpose: Optional[str] = None
    url: Optional[str] = None
    is_active: Optional[bool] = None


class Camera(CameraBase):
    """Complete camera model with ID"""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class CameraListResponse(BaseModel):
    """Response model for camera list"""
    cameras: list[Camera]
    total: int
