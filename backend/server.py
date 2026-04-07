from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt
from bson import ObjectId

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI()
api_router = APIRouter(prefix="/api")

JWT_SECRET = os.environ.get('JWT_SECRET')
JWT_ALGORITHM = "HS256"

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))

def create_access_token(user_id: str, email: str, role: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "type": "access"
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str

@api_router.post("/auth/login")
async def login(request_data: LoginRequest, response: Response):
    email = request_data.email.lower()
    user = await db.users.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if user.get("is_blocked", False):
        raise HTTPException(status_code=403, detail="Account is blocked")
    
    if not verify_password(request_data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    user_id = str(user["_id"])
    token = create_access_token(user_id, email, user["role"])
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=86400,
        path="/"
    )
    
    return {
        "id": user_id,
        "email": user["email"],
        "name": user["name"],
        "role": user["role"],
        "coins": user.get("coins", 0),
        "can_create_rooms": user.get("can_create_rooms", False)
    }

@api_router.post("/auth/register")
async def register(request_data: RegisterRequest, response: Response):
    email = request_data.email.lower()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    import uuid
    hashed = hash_password(request_data.password)
    user_doc = {
        "email": email,
        "password_hash": hashed,
        "name": request_data.name,
        "role": "user",
        "coins": 100,
        "can_create_rooms": False,
        "is_blocked": False,
        "referral_code": str(uuid.uuid4())[:8],
        "created_at": datetime.now(timezone.utc)
    }
    result = await db.users.insert_one(user_doc)
    
    user_id = str(result.inserted_id)
    token = create_access_token(user_id, email, "user")
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=86400,
        path="/"
    )
    
    return {
        "id": user_id,
        "email": email,
        "name": request_data.name,
        "role": "user",
        "coins": 100,
        "can_create_rooms": False
    }

@api_router.get("/health")
async def health():
    return {"status": "ok"}

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    
    admin_email = "admin@gaming.com"
    admin_password = "admin123"
    existing = await db.users.find_one({"email": admin_email})
    if not existing:
        await db.users.insert_one({
            "email": admin_email,
            "password_hash": hash_password(admin_password),
            "name": "Super Admin",
            "role": "super_admin",
            "coins": 0,
            "can_create_rooms": True,
            "is_blocked": False,
            "created_at": datetime.now(timezone.utc)
        })
    
    for user_data in [
        {"email": "subadmin@gaming.com", "password": "subadmin123", "name": "Sub Admin", "role": "sub_admin"},
        {"email": "user@gaming.com", "password": "user123", "name": "Test User", "role": "user", "can_create": True}
    ]:
        if not await db.users.find_one({"email": user_data["email"]}):
            await db.users.insert_one({
                "email": user_data["email"],
                "password_hash": hash_password(user_data["password"]),
                "name": user_data["name"],
                "role": user_data["role"],
                "coins": 100,
                "can_create_rooms": user_data.get("can_create", False),
                "is_blocked": False,
                "created_at": datetime.now(timezone.utc)
            })

logging.basicConfig(level=logging.INFO)
