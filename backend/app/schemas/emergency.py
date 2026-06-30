from pydantic import BaseModel


class EmergencyContactItem(BaseModel):
    displayName: str
    phoneNumber: str
    emergencyType: str | None = None
    description: str | None = None

