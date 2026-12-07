from pydantic import BaseModel, ConfigDict, EmailStr, Field

class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    display_name: str = Field(min_length=2, max_length=100)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class VerifyIn(BaseModel):
    token: str

class ProfileUpdate(BaseModel):
    display_name: str = Field(min_length=2, max_length=100)
    username: str | None = Field(default=None, max_length=40)
    bio: str = Field(default="", max_length=300)

class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    body: str = Field(default="", max_length=1200)

class AppCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    short_description: str = Field(default="", max_length=240)
    description: str = ""
    category: str = "Tools"
    platform: str = "Android"
    publisher: str = "AB DEV STUDIO"
    featured: bool = False

class AppUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    short_description: str | None = Field(default=None, max_length=240)
    description: str | None = None
    category: str | None = None
    platform: str | None = None
    featured: bool | None = None
    published: bool | None = None