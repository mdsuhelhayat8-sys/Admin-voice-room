from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt
from agora_token_builder import RtcTokenBuilder
import base64
import httpx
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
AGORA_APP_ID = os.environ.get('AGORA_APP_ID', '')
AGORA_APP_CERTIFICATE = os.environ.get('AGORA_APP_CERTIFICATE', '')
AGORA_CUSTOMER_KEY = os.environ.get('AGORA_CUSTOMER_KEY', '')
AGORA_CUSTOMER_SECRET = os.environ.get('AGORA_CUSTOMER_SECRET', '')

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))

def create_access_token(user_id: str, email: str, role: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "type": "access"
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user["id"] = str(user["_id"])
        user.pop("_id", None)
        user.pop("password_hash", None)
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    email: str
    name: str
    role: str
    coins: int = 0
    can_create_rooms: bool = False
    is_blocked: bool = False
    referral_code: Optional[str] = None
    created_at: str

class RoomCreateRequest(BaseModel):
    name: str
    is_private: bool = False
    max_users: int = 20

class RoomResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    channel_name: str
    host_id: str
    host_name: str
    co_host_id: Optional[str] = None
    co_host_name: Optional[str] = None
    is_private: bool
    max_users: int
    active_users: int
    is_active: bool
    created_at: str

class AgoraTokenRequest(BaseModel):
    channel_name: str
    user_id: int
    role: int = 1

class SubAdminCreateRequest(BaseModel):
    email: EmailStr
    password: str
    name: str

@api_router.post("/auth/register")
async def register(request_data: RegisterRequest, response: Response):
    email = request_data.email.lower()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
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

@api_router.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie("access_token")
    return {"message": "Logged out successfully"}

@api_router.get("/auth/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    return current_user

@api_router.get("/users")
async def get_users(current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["super_admin", "sub_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    users = await db.users.find({"role": {"$nin": ["super_admin"]}}, {"_id": 1, "email": 1, "name": 1, "role": 1, "coins": 1, "can_create_rooms": 1, "is_blocked": 1, "created_at": 1}).to_list(1000)
    
    result = []
    for user in users:
        result.append({
            "id": str(user["_id"]),
            "email": user["email"],
            "name": user["name"],
            "role": user["role"],
            "coins": user.get("coins", 0),
            "can_create_rooms": user.get("can_create_rooms", False),
            "is_blocked": user.get("is_blocked", False),
            "created_at": user["created_at"].isoformat()
        })
    return result

@api_router.put("/users/{user_id}/block")
async def block_user(user_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["super_admin", "sub_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    result = await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"is_blocked": True}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "User blocked successfully"}

@api_router.put("/users/{user_id}/unblock")
async def unblock_user(user_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["super_admin", "sub_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    result = await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"is_blocked": False}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "User unblocked successfully"}

@api_router.put("/users/{user_id}/coins")
async def update_coins(user_id: str, request: Request, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admin can modify coins")
    
    try:
        coins = int(request.query_params.get("coins", "0"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid coins value")
    
    logger.info(f"Updating coins for user_id: {user_id}, coins: {coins}")
    
    try:
        object_id = ObjectId(user_id)
        logger.info(f"Converted to ObjectId: {object_id}")
    except Exception as e:
        logger.error(f"Invalid ObjectId: {e}")
        raise HTTPException(status_code=400, detail="Invalid user ID")
    
    result = await db.users.update_one(
        {"_id": object_id},
        {"$set": {"coins": coins}}
    )
    logger.info(f"Update result: matched={result.matched_count}, modified={result.modified_count}")
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "Coins updated successfully"}

@api_router.put("/users/{user_id}/room-permission")
async def update_room_permission(user_id: str, request: Request, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admin can modify room permissions")
    
    can_create = request.query_params.get("can_create", "false").lower() == "true"
    
    logger.info(f"Updating room permission for user_id: {user_id}, can_create: {can_create}")
    
    try:
        object_id = ObjectId(user_id)
        logger.info(f"Converted to ObjectId: {object_id}")
    except Exception as e:
        logger.error(f"Invalid ObjectId: {e}")
        raise HTTPException(status_code=400, detail="Invalid user ID")
    
    result = await db.users.update_one(
        {"_id": object_id},
        {"$set": {"can_create_rooms": can_create}}
    )
    logger.info(f"Update result: matched={result.matched_count}, modified={result.modified_count}")
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "Room permission updated successfully"}

@api_router.post("/sub-admins")
async def create_sub_admin(request_data: SubAdminCreateRequest, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admin can create sub-admins")
    
    email = request_data.email.lower()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    hashed = hash_password(request_data.password)
    user_doc = {
        "email": email,
        "password_hash": hashed,
        "name": request_data.name,
        "role": "sub_admin",
        "coins": 0,
        "can_create_rooms": False,
        "is_blocked": False,
        "created_at": datetime.now(timezone.utc)
    }
    result = await db.users.insert_one(user_doc)
    return {
        "id": str(result.inserted_id),
        "email": email,
        "name": request_data.name,
        "role": "sub_admin"
    }

@api_router.get("/sub-admins")
async def get_sub_admins(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admin can view sub-admins")
    
    admins = await db.users.find({"role": "sub_admin"}, {"_id": 1, "email": 1, "name": 1, "created_at": 1}).to_list(100)
    return [{"id": str(a["_id"]), "email": a["email"], "name": a["name"], "created_at": a["created_at"].isoformat()} for a in admins]

@api_router.delete("/sub-admins/{admin_id}")
async def delete_sub_admin(admin_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admin can delete sub-admins")
    
    result = await db.users.delete_one({"_id": ObjectId(admin_id), "role": "sub_admin"})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Sub-admin not found")
    return {"message": "Sub-admin deleted successfully"}

@api_router.post("/rooms")
async def create_room(request_data: RoomCreateRequest, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin" and not current_user.get("can_create_rooms", False):
        raise HTTPException(status_code=403, detail="You don't have permission to create rooms")
    
    channel_name = f"room_{uuid.uuid4().hex[:12]}"
    room_doc = {
        "name": request_data.name,
        "channel_name": channel_name,
        "host_id": current_user["id"],
        "host_name": current_user["name"],
        "co_host_id": None,
        "co_host_name": None,
        "is_private": request_data.is_private,
        "max_users": min(request_data.max_users, 20),
        "active_users": 1,
        "participants": [current_user["id"]],
        "muted_users": [],
        "is_active": True,
        "created_at": datetime.now(timezone.utc)
    }
    result = await db.rooms.insert_one(room_doc)
    
    return {
        "id": str(result.inserted_id),
        "name": request_data.name,
        "channel_name": channel_name,
        "host_id": current_user["id"],
        "host_name": current_user["name"],
        "is_private": request_data.is_private,
        "max_users": room_doc["max_users"]
    }

@api_router.get("/rooms")
async def get_rooms(current_user: dict = Depends(get_current_user)):
    rooms = await db.rooms.find({"is_active": True}, {"_id": 1, "name": 1, "channel_name": 1, "host_id": 1, "host_name": 1, "co_host_id": 1, "co_host_name": 1, "is_private": 1, "max_users": 1, "active_users": 1, "created_at": 1}).to_list(100)
    
    result = []
    for room in rooms:
        result.append({
            "id": str(room["_id"]),
            "name": room["name"],
            "channel_name": room["channel_name"],
            "host_id": room["host_id"],
            "host_name": room["host_name"],
            "co_host_id": room.get("co_host_id"),
            "co_host_name": room.get("co_host_name"),
            "is_private": room["is_private"],
            "max_users": room["max_users"],
            "active_users": room.get("active_users", 0),
            "is_active": True,
            "created_at": room["created_at"].isoformat()
        })
    return result

@api_router.delete("/rooms/{room_id}")
async def delete_room(room_id: str, current_user: dict = Depends(get_current_user)):
    room = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    if current_user["role"] != "super_admin" and room["host_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Only host or super admin can delete room")
    
    await db.rooms.update_one({"_id": ObjectId(room_id)}, {"$set": {"is_active": False}})
    return {"message": "Room closed successfully"}

@api_router.post("/rooms/{room_id}/join")
async def join_room(room_id: str, current_user: dict = Depends(get_current_user)):
    room = await db.rooms.find_one({"_id": ObjectId(room_id), "is_active": True})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    if current_user["id"] not in room["participants"]:
        if len(room["participants"]) >= room["max_users"]:
            raise HTTPException(status_code=400, detail="Room is full")
        
        await db.rooms.update_one(
            {"_id": ObjectId(room_id)},
            {"$push": {"participants": current_user["id"]}, "$inc": {"active_users": 1}}
        )
    
    return {"message": "Joined room successfully", "channel_name": room["channel_name"]}

@api_router.post("/rooms/{room_id}/leave")
async def leave_room(room_id: str, current_user: dict = Depends(get_current_user)):
    await db.rooms.update_one(
        {"_id": ObjectId(room_id)},
        {"$pull": {"participants": current_user["id"]}, "$inc": {"active_users": -1}}
    )
    return {"message": "Left room successfully"}

@api_router.put("/rooms/{room_id}/mute-user")
async def mute_user(room_id: str, target_user_id: str, mute: bool, current_user: dict = Depends(get_current_user)):
    room = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    if room["host_id"] != current_user["id"] and room.get("co_host_id") != current_user["id"]:
        raise HTTPException(status_code=403, detail="Only host or co-host can mute users")
    
    if mute:
        await db.rooms.update_one({"_id": ObjectId(room_id)}, {"$addToSet": {"muted_users": target_user_id}})
    else:
        await db.rooms.update_one({"_id": ObjectId(room_id)}, {"$pull": {"muted_users": target_user_id}})
    
    return {"message": f"User {'muted' if mute else 'unmuted'} successfully"}

@api_router.put("/rooms/{room_id}/kick-user")
async def kick_user(room_id: str, target_user_id: str, current_user: dict = Depends(get_current_user)):
    room = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    if room["host_id"] != current_user["id"] and room.get("co_host_id") != current_user["id"]:
        raise HTTPException(status_code=403, detail="Only host or co-host can kick users")
    
    await db.rooms.update_one(
        {"_id": ObjectId(room_id)},
        {"$pull": {"participants": target_user_id, "muted_users": target_user_id}, "$inc": {"active_users": -1}}
    )
    return {"message": "User kicked successfully"}

@api_router.put("/rooms/{room_id}/assign-cohost")
async def assign_cohost(room_id: str, target_user_id: str, current_user: dict = Depends(get_current_user)):
    room = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    if room["host_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Only host can assign co-host")
    
    target_user = await db.users.find_one({"_id": ObjectId(target_user_id)}, {"name": 1})
    if not target_user:
        raise HTTPException(status_code=404, detail="Target user not found")
    
    await db.rooms.update_one(
        {"_id": ObjectId(room_id)},
        {"$set": {"co_host_id": target_user_id, "co_host_name": target_user["name"]}}
    )
    return {"message": "Co-host assigned successfully"}

@api_router.post("/agora/token")
async def generate_agora_token(request_data: AgoraTokenRequest, current_user: dict = Depends(get_current_user)):
    if not AGORA_APP_ID or not AGORA_APP_CERTIFICATE:
        raise HTTPException(status_code=503, detail="Agora not configured")
    
    expiration_seconds = 3600
    privilege_expired_ts = int((datetime.now(timezone.utc) + timedelta(seconds=expiration_seconds)).timestamp())
    
    try:
        token = RtcTokenBuilder.buildTokenWithUid(
            appId=AGORA_APP_ID,
            appCertificate=AGORA_APP_CERTIFICATE,
            channelName=request_data.channel_name,
            uid=request_data.user_id,
            role=request_data.role,
            privilegeExpiredTs=privilege_expired_ts
        )
        return {
            "token": token,
            "channel_name": request_data.channel_name,
            "user_id": request_data.user_id,
            "expires_in": expiration_seconds
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Token generation failed: {str(e)}")

@api_router.get("/stats")
async def get_stats(current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["super_admin", "sub_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    total_users = await db.users.count_documents({"role": "user"})
    active_rooms = await db.rooms.count_documents({"is_active": True})
    total_coins = await db.users.aggregate([{"$group": {"_id": None, "total": {"$sum": "$coins"}}}]).to_list(1)
    
    return {
        "total_users": total_users,
        "active_rooms": active_rooms,
        "total_coins_distributed": total_coins[0]["total"] if total_coins else 0
    }

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=[os.environ.get('FRONTEND_URL', 'http://localhost:3000')],
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    await db.rooms.create_index("channel_name")
    
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@gaming.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
    existing = await db.users.find_one({"email": admin_email})
    if existing is None:
        hashed = hash_password(admin_password)
        await db.users.insert_one({
            "email": admin_email,
            "password_hash": hashed,
            "name": "Super Admin",
            "role": "super_admin",
            "coins": 0,
            "can_create_rooms": True,
            "is_blocked": False,
            "created_at": datetime.now(timezone.utc)
        })
        logger.info(f"Super admin created: {admin_email}")
    elif not verify_password(admin_password, existing["password_hash"]):
        await db.users.update_one({"email": admin_email}, {"$set": {"password_hash": hash_password(admin_password)}})
        logger.info("Super admin password updated")
    
    test_users = [
        {"email": "subadmin@gaming.com", "password": "subadmin123", "name": "Sub Admin", "role": "sub_admin", "can_create_rooms": False},
        {"email": "user@gaming.com", "password": "user123", "name": "Test User", "role": "user", "can_create_rooms": True}
    ]
    
    for test_user in test_users:
        existing_test = await db.users.find_one({"email": test_user["email"]})
        if not existing_test:
            await db.users.insert_one({
                "email": test_user["email"],
                "password_hash": hash_password(test_user["password"]),
                "name": test_user["name"],
                "role": test_user["role"],
                "coins": 100,
                "can_create_rooms": test_user["can_create_rooms"],
                "is_blocked": False,
                "created_at": datetime.now(timezone.utc)
            })
            logger.info(f"Test user created: {test_user['email']}")

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()