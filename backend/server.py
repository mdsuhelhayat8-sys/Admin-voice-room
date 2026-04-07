from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends, UploadFile, File
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import socketio
import os
import logging
from pathlib import Path
from pydantic import BaseModel, EmailStr
from typing import List, Optional, Dict
import uuid
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt
from agora_token_builder import RtcTokenBuilder
from bson import ObjectId
import shutil

ROOT_DIR = Path(__file__).parent
UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Socket.IO
sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins='*', logger=False, engineio_logger=False)

app = FastAPI()
api_router = APIRouter(prefix="/api")

JWT_SECRET = os.environ.get('JWT_SECRET')
JWT_ALGORITHM = "HS256"
AGORA_APP_ID = os.environ.get('AGORA_APP_ID', 'demo_app_id')
AGORA_APP_CERTIFICATE = os.environ.get('AGORA_APP_CERTIFICATE', '')

# Global settings
GLOBAL_SETTINGS = {
    "max_users_per_room": 15,
    "referral_reward": 100,
    "weekly_rewards": [400, 300, 200],
    "monthly_rewards": [4000, 3000, 2000]
}

# In-memory state
room_participants: Dict[str, Dict] = {}
online_users: Dict[str, str] = {}

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))

def create_access_token(user_id: str, email: str, role: str) -> str:
    return jwt.encode({
        "sub": user_id, "email": email, "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "type": "access"
    }, JWT_SECRET, algorithm=JWT_ALGORITHM)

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
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user["id"] = str(user.pop("_id"))
        user.pop("password_hash", None)
        return user
    except:
        raise HTTPException(status_code=401, detail="Invalid token")

# Helper to track coin activity
async def add_coin_activity(user_id: str, amount: int, activity_type: str, description: str):
    activity_doc = {
        "user_id": user_id,
        "amount": amount,
        "activity_type": activity_type,
        "description": description,
        "timestamp": datetime.now(timezone.utc)
    }
    await db.coin_activities.insert_one(activity_doc)

# Pydantic Models
class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str
    referral_code: Optional[str] = None

class RoomCreateRequest(BaseModel):
    name: str
    is_private: bool = False

class SubAdminCreateRequest(BaseModel):
    email: EmailStr
    password: str
    name: str

class UpdateProfileRequest(BaseModel):
    name: Optional[str] = None
    bio: Optional[str] = None

class AgoraTokenRequest(BaseModel):
    channel_name: str
    user_id: int
    role: int = 1

# ==================== AUTH ENDPOINTS ====================

@api_router.post("/auth/register")
async def register(data: RegisterRequest, response: Response):
    email = data.email.lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(400, "Email already registered")
    
    user_count = await db.users.count_documents({})
    user_id_num = user_count + 1
    referral_code = f"USER{user_id_num:05d}"
    
    user_doc = {
        "user_id": referral_code,
        "email": email,
        "password_hash": hash_password(data.password),
        "name": data.name,
        "role": "user",
        "bio": "",
        "profile_picture": None,
        "coins": 100,
        "can_create_rooms": False,
        "is_blocked": False,
        "is_online": False,
        "referral_code": referral_code,
        "referred_by": None,
        "total_referrals": 0,
        "last_seen": datetime.now(timezone.utc),
        "created_at": datetime.now(timezone.utc)
    }
    
    # Process referral code if provided
    if data.referral_code:
        referrer = await db.users.find_one({"referral_code": data.referral_code.upper()})
        if referrer and str(referrer["_id"]) != email:
            user_doc["referred_by"] = str(referrer["_id"])
            # Give reward to referrer
            reward_amount = GLOBAL_SETTINGS["referral_reward"]
            await db.users.update_one(
                {"_id": referrer["_id"]},
                {"$inc": {"coins": reward_amount, "total_referrals": 1}}
            )
            await add_coin_activity(
                str(referrer["_id"]),
                reward_amount,
                "referral",
                f"Referral bonus from {data.name}"
            )
    
    result = await db.users.insert_one(user_doc)
    user_id = str(result.inserted_id)
    
    # Track initial coins
    await add_coin_activity(user_id, 100, "signup", "Welcome bonus")
    
    token = create_access_token(user_id, email, "user")
    response.set_cookie("access_token", token, httponly=True, samesite="lax", max_age=86400, path="/")
    
    return {
        "id": user_id,
        "user_id": user_doc["user_id"],
        "email": email,
        "name": data.name,
        "role": "user",
        "coins": 100,
        "can_create_rooms": False,
        "referral_code": referral_code
    }

@api_router.post("/auth/login")
async def login(data: LoginRequest, response: Response):
    user = await db.users.find_one({"email": data.email.lower()})
    if not user or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(401, "Invalid credentials")
    if user.get("is_blocked"):
        raise HTTPException(403, "Account is blocked")
    
    user_id = str(user["_id"])
    token = create_access_token(user_id, user["email"], user["role"])
    response.set_cookie("access_token", token, httponly=True, samesite="lax", max_age=86400, path="/")
    
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"is_online": True}})
    
    return {
        "id": user_id,
        "user_id": user.get("user_id", ""),
        "email": user["email"],
        "name": user["name"],
        "role": user["role"],
        "bio": user.get("bio", ""),
        "profile_picture": user.get("profile_picture"),
        "coins": user.get("coins", 0),
        "can_create_rooms": user.get("can_create_rooms", False),
        "referral_code": user.get("referral_code", ""),
        "total_referrals": user.get("total_referrals", 0)
    }

@api_router.post("/auth/logout")
async def logout(response: Response, current_user: dict = Depends(get_current_user)):
    await db.users.update_one(
        {"_id": ObjectId(current_user["id"])},
        {"$set": {"is_online": False, "last_seen": datetime.now(timezone.utc)}}
    )
    response.delete_cookie("access_token")
    return {"message": "Logged out"}

@api_router.get("/auth/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    return current_user

# ==================== USER MANAGEMENT ====================

@api_router.get("/users")
async def get_users(current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["super_admin", "sub_admin"]:
        raise HTTPException(403, "Insufficient permissions")
    
    users = await db.users.find({}, {"password_hash": 0}).to_list(1000)
    result = []
    for u in users:
        if u.get("role") != "super_admin":
            result.append({
                "id": str(u["_id"]),
                "user_id": u.get("user_id", ""),
                "email": u["email"],
                "name": u["name"],
                "role": u.get("role", "user"),
                "coins": u.get("coins", 0),
                "can_create_rooms": u.get("can_create_rooms", False),
                "is_blocked": u.get("is_blocked", False),
                "is_online": u.get("is_online", False),
                "total_referrals": u.get("total_referrals", 0),
                "created_at": u["created_at"].isoformat()
            })
    return result

@api_router.get("/users/{user_id}/profile")
async def get_user_profile(user_id: str, current_user: dict = Depends(get_current_user)):
    # Super admin can view any profile
    if current_user["role"] != "super_admin" and user_id != current_user["id"]:
        raise HTTPException(403, "Cannot view other profiles")
    
    user = await db.users.find_one({"_id": ObjectId(user_id)}, {"password_hash": 0})
    if not user:
        raise HTTPException(404, "User not found")
    
    return {
        "id": str(user["_id"]),
        "user_id": user.get("user_id", ""),
        "name": user["name"],
        "email": user["email"],
        "bio": user.get("bio", ""),
        "profile_picture": user.get("profile_picture"),
        "coins": user.get("coins", 0),
        "role": user.get("role", "user"),
        "total_referrals": user.get("total_referrals", 0),
        "referral_code": user.get("referral_code", ""),
        "can_create_rooms": user.get("can_create_rooms", False)
    }

@api_router.put("/users/{user_id}/profile")
async def update_user_profile(user_id: str, data: UpdateProfileRequest, current_user: dict = Depends(get_current_user)):
    # Super admin can edit any profile
    if current_user["role"] != "super_admin" and user_id != current_user["id"]:
        raise HTTPException(403, "Cannot edit other profiles")
    
    update_data = {}
    if data.name:
        update_data["name"] = data.name
    if data.bio is not None:
        update_data["bio"] = data.bio
    
    if update_data:
        await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": update_data})
    return {"message": "Profile updated"}

@api_router.put("/users/{user_id}/block")
async def block_user(user_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["super_admin", "sub_admin"]:
        raise HTTPException(403, "Insufficient permissions")
    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"is_blocked": True}})
    return {"message": "User blocked"}

@api_router.put("/users/{user_id}/unblock")
async def unblock_user(user_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["super_admin", "sub_admin"]:
        raise HTTPException(403, "Insufficient permissions")
    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"is_blocked": False}})
    return {"message": "User unblocked"}

@api_router.put("/users/{user_id}/coins")
async def update_coins(user_id: str, coins: int, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can modify coins")
    
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    old_coins = user.get("coins", 0)
    diff = coins - old_coins
    
    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"coins": coins}})
    
    if diff != 0:
        await add_coin_activity(
            user_id,
            diff,
            "admin_adjustment",
            f"Coins adjusted by admin: {diff:+d}"
        )
    
    return {"message": "Coins updated"}

@api_router.put("/users/{user_id}/room-permission")
async def update_room_permission(user_id: str, can_create: bool, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can modify room permissions")
    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"can_create_rooms": can_create}})
    return {"message": "Room permission updated"}

@api_router.delete("/users/{user_id}")
async def delete_user(user_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can delete users")
    
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if user and user.get("role") == "super_admin":
        raise HTTPException(403, "Cannot delete super admin")
    
    await db.users.delete_one({"_id": ObjectId(user_id)})
    return {"message": "User deleted"}

# ==================== SUB-ADMIN MANAGEMENT ====================

@api_router.post("/sub-admins")
async def create_sub_admin(data: SubAdminCreateRequest, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can create sub-admins")
    
    if await db.users.find_one({"email": data.email.lower()}):
        raise HTTPException(400, "Email already exists")
    
    user_doc = {
        "user_id": f"ADMIN{uuid.uuid4().hex[:6].upper()}",
        "email": data.email.lower(),
        "password_hash": hash_password(data.password),
        "name": data.name,
        "role": "sub_admin",
        "bio": "",
        "profile_picture": None,
        "coins": 0,
        "can_create_rooms": False,
        "is_blocked": False,
        "referral_code": f"ADMIN{uuid.uuid4().hex[:6].upper()}",
        "total_referrals": 0,
        "created_at": datetime.now(timezone.utc)
    }
    result = await db.users.insert_one(user_doc)
    return {"id": str(result.inserted_id), "email": data.email, "name": data.name}

@api_router.get("/sub-admins")
async def get_sub_admins(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can view sub-admins")
    admins = await db.users.find({"role": "sub_admin"}).to_list(100)
    return [{"id": str(a["_id"]), "email": a["email"], "name": a["name"], "created_at": a["created_at"].isoformat()} for a in admins]

@api_router.delete("/sub-admins/{admin_id}")
async def delete_sub_admin(admin_id: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can delete sub-admins")
    await db.users.delete_one({"_id": ObjectId(admin_id), "role": "sub_admin"})
    return {"message": "Sub-admin deleted"}

# ==================== ROOM SYSTEM ====================

@api_router.get("/settings")
async def get_settings(current_user: dict = Depends(get_current_user)):
    return GLOBAL_SETTINGS

@api_router.put("/settings")
async def update_settings(settings: dict, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can update settings")
    GLOBAL_SETTINGS.update(settings)
    return {"message": "Settings updated", "settings": GLOBAL_SETTINGS}

@api_router.post("/rooms")
async def create_room(data: RoomCreateRequest, current_user: dict = Depends(get_current_user)):
    # CRITICAL FIX: Super admin can ALWAYS create rooms
    if current_user["role"] != "super_admin" and not current_user.get("can_create_rooms"):
        raise HTTPException(403, "You don't have permission to create rooms")
    
    channel_name = f"room_{uuid.uuid4().hex[:12]}"
    room_doc = {
        "name": data.name,
        "channel_name": channel_name,
        "host_id": current_user["id"],
        "host_name": current_user["name"],
        "co_host_id": None,
        "co_host_name": None,
        "is_private": data.is_private,
        "max_users": GLOBAL_SETTINGS["max_users_per_room"],
        "active_users": 0,
        "participants": [],
        "is_active": True,
        "created_at": datetime.now(timezone.utc)
    }
    result = await db.rooms.insert_one(room_doc)
    
    return {
        "id": str(result.inserted_id),
        "name": data.name,
        "channel_name": channel_name,
        "host_id": current_user["id"],
        "host_name": current_user["name"],
        "max_users": room_doc["max_users"]
    }

@api_router.get("/rooms")
async def get_rooms(current_user: dict = Depends(get_current_user)):
    rooms = await db.rooms.find({"is_active": True}).to_list(100)
    result = []
    for room in rooms:
        room_id = str(room["_id"])
        active_count = len(room_participants.get(room_id, {}))
        result.append({
            "id": room_id,
            "name": room["name"],
            "channel_name": room["channel_name"],
            "host_id": room["host_id"],
            "host_name": room["host_name"],
            "co_host_id": room.get("co_host_id"),
            "co_host_name": room.get("co_host_name"),
            "is_private": room["is_private"],
            "max_users": room["max_users"],
            "active_users": active_count,
            "is_active": True,
            "created_at": room["created_at"].isoformat()
        })
    return result

@api_router.delete("/rooms/{room_id}")
async def delete_room(room_id: str, current_user: dict = Depends(get_current_user)):
    room = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not room:
        raise HTTPException(404, "Room not found")
    
    # Super admin can ALWAYS delete any room
    if current_user["role"] != "super_admin" and room["host_id"] != current_user["id"]:
        raise HTTPException(403, "Only host or super admin can delete room")
    
    await db.rooms.update_one({"_id": ObjectId(room_id)}, {"$set": {"is_active": False}})
    await sio.emit('room_closed', {'room_id': room_id}, room=room_id)
    
    if room_id in room_participants:
        del room_participants[room_id]
    
    return {"message": "Room closed"}

@api_router.put("/rooms/{room_id}/assign-cohost")
async def assign_cohost(room_id: str, target_user_id: str, current_user: dict = Depends(get_current_user)):
    room = await db.rooms.find_one({"_id": ObjectId(room_id)})
    
    # Super admin can assign co-host to any room
    if current_user["role"] != "super_admin" and room["host_id"] != current_user["id"]:
        raise HTTPException(403, "Only host or super admin can assign co-host")
    
    target = await db.users.find_one({"_id": ObjectId(target_user_id)})
    if not target:
        raise HTTPException(404, "User not found")
    
    await db.rooms.update_one(
        {"_id": ObjectId(room_id)},
        {"$set": {"co_host_id": target_user_id, "co_host_name": target["name"]}}
    )
    await sio.emit('cohost_assigned', {'room_id': room_id, 'user_id': target_user_id, 'user_name': target["name"]}, room=room_id)
    return {"message": "Co-host assigned"}

@api_router.get("/rooms/{room_id}/messages")
async def get_room_messages(room_id: str, limit: int = 50):
    messages = await db.room_messages.find({"room_id": room_id}).sort("timestamp", -1).limit(limit).to_list(limit)
    return [{
        "id": str(m["_id"]),
        "user_id": m["user_id"],
        "user_name": m["user_name"],
        "message": m["message"],
        "timestamp": m["timestamp"].isoformat()
    } for m in reversed(messages)]

# ==================== REFERRAL SYSTEM ====================

@api_router.get("/referrals/my-stats")
async def get_my_referral_stats(current_user: dict = Depends(get_current_user)):
    total_referrals = current_user.get("total_referrals", 0)
    
    # Get referred users list
    referred_users = await db.users.find(
        {"referred_by": current_user["id"]},
        {"name": 1, "created_at": 1}
    ).to_list(100)
    
    referrals_list = [{
        "name": u["name"],
        "joined_at": u["created_at"].isoformat()
    } for u in referred_users]
    
    return {
        "referral_code": current_user.get("referral_code", ""),
        "total_referrals": total_referrals,
        "referrals": referrals_list,
        "reward_per_referral": GLOBAL_SETTINGS["referral_reward"]
    }

# ==================== LEADERBOARD SYSTEM ====================

@api_router.get("/leaderboard/weekly")
async def get_weekly_leaderboard():
    # Get coin activities from last 7 days
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    
    pipeline = [
        {"$match": {"timestamp": {"$gte": week_ago}}},
        {"$group": {
            "_id": "$user_id",
            "total_coins": {"$sum": "$amount"}
        }},
        {"$sort": {"total_coins": -1}},
        {"$limit": 10}
    ]
    
    results = await db.coin_activities.aggregate(pipeline).to_list(10)
    
    leaderboard = []
    for idx, result in enumerate(results, 1):
        user = await db.users.find_one({"_id": ObjectId(result["_id"])}, {"name": 1, "profile_picture": 1})
        if user:
            reward = 0
            if idx <= len(GLOBAL_SETTINGS["weekly_rewards"]):
                reward = GLOBAL_SETTINGS["weekly_rewards"][idx - 1]
            
            leaderboard.append({
                "rank": idx,
                "user_id": result["_id"],
                "name": user["name"],
                "profile_picture": user.get("profile_picture"),
                "coins_earned": result["total_coins"],
                "reward": reward
            })
    
    return {"leaderboard": leaderboard, "period": "weekly"}

@api_router.get("/leaderboard/monthly")
async def get_monthly_leaderboard():
    # Get coin activities from last 30 days
    month_ago = datetime.now(timezone.utc) - timedelta(days=30)
    
    pipeline = [
        {"$match": {"timestamp": {"$gte": month_ago}}},
        {"$group": {
            "_id": "$user_id",
            "total_coins": {"$sum": "$amount"}
        }},
        {"$sort": {"total_coins": -1}},
        {"$limit": 10}
    ]
    
    results = await db.coin_activities.aggregate(pipeline).to_list(10)
    
    leaderboard = []
    for idx, result in enumerate(results, 1):
        user = await db.users.find_one({"_id": ObjectId(result["_id"])}, {"name": 1, "profile_picture": 1})
        if user:
            reward = 0
            if idx <= len(GLOBAL_SETTINGS["monthly_rewards"]):
                reward = GLOBAL_SETTINGS["monthly_rewards"][idx - 1]
            
            leaderboard.append({
                "rank": idx,
                "user_id": result["_id"],
                "name": user["name"],
                "profile_picture": user.get("profile_picture"),
                "coins_earned": result["total_coins"],
                "reward": reward
            })
    
    return {"leaderboard": leaderboard, "period": "monthly"}

@api_router.post("/leaderboard/distribute-rewards")
async def distribute_leaderboard_rewards(period: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can distribute rewards")
    
    if period == "weekly":
        leaderboard_data = await get_weekly_leaderboard()
        rewards = GLOBAL_SETTINGS["weekly_rewards"]
    elif period == "monthly":
        leaderboard_data = await get_monthly_leaderboard()
        rewards = GLOBAL_SETTINGS["monthly_rewards"]
    else:
        raise HTTPException(400, "Invalid period")
    
    distributed = 0
    for entry in leaderboard_data["leaderboard"]:
        if entry["reward"] > 0:
            await db.users.update_one(
                {"_id": ObjectId(entry["user_id"])},
                {"$inc": {"coins": entry["reward"]}}
            )
            await add_coin_activity(
                entry["user_id"],
                entry["reward"],
                "leaderboard",
                f"{period.capitalize()} leaderboard rank {entry['rank']} reward"
            )
            distributed += 1
    
    return {"message": f"Rewards distributed to {distributed} users", "period": period}

class BoostUserRequest(BaseModel):
    user_id: str
    coins: int
    reason: str = "Admin coin adjustment"

@api_router.post("/leaderboard/reset")
async def reset_leaderboard(period: str, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can reset leaderboard")
    
    if period == "weekly":
        cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    elif period == "monthly":
        cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    elif period == "all":
        cutoff = datetime(2000, 1, 1, tzinfo=timezone.utc)
    else:
        raise HTTPException(400, "Invalid period. Use: weekly, monthly, or all")
    
    result = await db.coin_activities.delete_many({"timestamp": {"$gte": cutoff}})
    return {"message": f"Leaderboard reset. Deleted {result.deleted_count} activity records.", "period": period}

@api_router.post("/leaderboard/boost-user")
async def boost_user_leaderboard(data: BoostUserRequest, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can boost users")
    
    user = await db.users.find_one({"_id": ObjectId(data.user_id)})
    if not user:
        raise HTTPException(404, "User not found")
    
    await db.users.update_one(
        {"_id": ObjectId(data.user_id)},
        {"$inc": {"coins": data.coins}}
    )
    
    await add_coin_activity(
        data.user_id,
        data.coins,
        "admin_boost",
        data.reason
    )
    
    return {"message": f"User boosted by {data.coins} coins", "user_id": data.user_id}

@api_router.put("/settings/rewards")
async def update_reward_settings(weekly_rewards: list = None, monthly_rewards: list = None, referral_reward: int = None, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(403, "Only super admin can update reward settings")
    
    if weekly_rewards is not None:
        GLOBAL_SETTINGS["weekly_rewards"] = weekly_rewards
    if monthly_rewards is not None:
        GLOBAL_SETTINGS["monthly_rewards"] = monthly_rewards
    if referral_reward is not None:
        GLOBAL_SETTINGS["referral_reward"] = referral_reward
    
    return {"message": "Reward settings updated", "settings": GLOBAL_SETTINGS}

# ==================== AGORA TOKEN ====================

@api_router.post("/agora/token")
async def generate_token(data: AgoraTokenRequest, current_user: dict = Depends(get_current_user)):
    if not AGORA_APP_CERTIFICATE:
        raise HTTPException(503, "Agora not configured")
    
    expiration = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
    token = RtcTokenBuilder.buildTokenWithUid(
        AGORA_APP_ID, AGORA_APP_CERTIFICATE,
        data.channel_name, data.user_id, data.role, expiration
    )
    return {
        "token": token,
        "channel_name": data.channel_name,
        "app_id": AGORA_APP_ID,
        "user_id": data.user_id,
        "expires_in": 3600
    }

# ==================== PROFILE ====================

@api_router.put("/profile")
async def update_profile(data: UpdateProfileRequest, current_user: dict = Depends(get_current_user)):
    update_data = {}
    if data.name:
        update_data["name"] = data.name
    if data.bio is not None:
        update_data["bio"] = data.bio
    if update_data:
        await db.users.update_one({"_id": ObjectId(current_user["id"])}, {"$set": update_data})
    return {"message": "Profile updated"}

@api_router.post("/profile/picture")
async def upload_profile_picture(file: UploadFile = File(...), current_user: dict = Depends(get_current_user)):
    file_ext = file.filename.split(".")[-1]
    filename = f"{current_user['id']}.{file_ext}"
    file_path = UPLOAD_DIR / filename
    
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    await db.users.update_one(
        {"_id": ObjectId(current_user["id"])},
        {"$set": {"profile_picture": f"/uploads/{filename}"}}
    )
    return {"message": "Profile picture uploaded", "url": f"/uploads/{filename}"}

@api_router.get("/uploads/{filename}")
async def get_upload(filename: str):
    file_path = UPLOAD_DIR / filename
    if not file_path.exists():
        raise HTTPException(404, "File not found")
    return FileResponse(file_path)

# ==================== CHAT ====================

@api_router.get("/chats")
async def get_chats(current_user: dict = Depends(get_current_user)):
    chats = await db.personal_messages.aggregate([
        {"$match": {"$or": [{"sender_id": current_user["id"]}, {"receiver_id": current_user["id"]}]}},
        {"$sort": {"timestamp": -1}},
        {"$group": {
            "_id": "$chat_id",
            "last_message": {"$first": "$message"},
            "last_timestamp": {"$first": "$timestamp"},
            "sender_id": {"$first": "$sender_id"},
            "receiver_id": {"$first": "$receiver_id"},
            "unread": {
                "$sum": {
                    "$cond": [
                        {"$and": [{"$eq": ["$receiver_id", current_user["id"]]}, {"$eq": ["$is_read", False]}]},
                        1, 0
                    ]
                }
            }
        }}
    ]).to_list(100)
    
    result = []
    for chat in chats:
        other_id = chat["receiver_id"] if chat["sender_id"] == current_user["id"] else chat["sender_id"]
        user = await db.users.find_one({"_id": ObjectId(other_id)}, {"name": 1, "profile_picture": 1, "is_online": 1})
        if user:
            result.append({
                "chat_id": chat["_id"],
                "user_id": other_id,
                "user_name": user["name"],
                "profile_picture": user.get("profile_picture"),
                "is_online": user.get("is_online", False),
                "last_message": chat["last_message"],
                "last_timestamp": chat["last_timestamp"].isoformat(),
                "unread_count": chat.get("unread", 0)
            })
    return sorted(result, key=lambda x: x["last_timestamp"], reverse=True)

@api_router.get("/chats/{chat_id}/messages")
async def get_chat_messages(chat_id: str, limit: int = 50, current_user: dict = Depends(get_current_user)):
    messages = await db.personal_messages.find({"chat_id": chat_id}).sort("timestamp", -1).limit(limit).to_list(limit)
    await db.personal_messages.update_many(
        {"chat_id": chat_id, "receiver_id": current_user["id"], "is_read": False},
        {"$set": {"is_read": True}}
    )
    return [{
        "id": str(m["_id"]),
        "sender_id": m["sender_id"],
        "receiver_id": m["receiver_id"],
        "message": m["message"],
        "is_read": m.get("is_read", False),
        "timestamp": m["timestamp"].isoformat()
    } for m in reversed(messages)]

# ==================== STATS ====================

@api_router.get("/stats")
async def get_stats(current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["super_admin", "sub_admin"]:
        raise HTTPException(403, "Insufficient permissions")
    
    total_users = await db.users.count_documents({"role": "user"})
    active_rooms = await db.rooms.count_documents({"is_active": True})
    total_coins_agg = await db.users.aggregate([{"$group": {"_id": None, "total": {"$sum": "$coins"}}}]).to_list(1)
    
    return {
        "total_users": total_users,
        "active_rooms": active_rooms,
        "total_coins_distributed": total_coins_agg[0]["total"] if total_coins_agg else 0
    }

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== SOCKET.IO EVENTS ====================

@sio.event
async def connect(sid, environ):
    logging.info(f"Client connected: {sid}")

@sio.event
async def disconnect(sid):
    for uid, socket_id in list(online_users.items()):
        if socket_id == sid:
            del online_users[uid]
            await db.users.update_one({"_id": ObjectId(uid)}, {"$set": {"is_online": False, "last_seen": datetime.now(timezone.utc)}})
            await sio.emit('user_offline', {'user_id': uid}, broadcast=True)
            break
    
    for room_id, participants in list(room_participants.items()):
        for user_id, data in list(participants.items()):
            if data.get('socket_id') == sid:
                del room_participants[room_id][user_id]
                await sio.emit('user_left', {'room_id': room_id, 'user_id': user_id}, room=room_id)
                if not room_participants[room_id]:
                    del room_participants[room_id]

@sio.event
async def user_online(sid, data):
    user_id = data.get('user_id')
    if user_id:
        online_users[user_id] = sid
        await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"is_online": True}})
        await sio.emit('user_online', {'user_id': user_id}, broadcast=True)

@sio.event
async def join_room(sid, data):
    room_id, user_id, user_name = data.get('room_id'), data.get('user_id'), data.get('user_name')
    if not all([room_id, user_id, user_name]):
        return {'success': False}
    
    if room_id not in room_participants:
        room_participants[room_id] = {}
    
    room_participants[room_id][user_id] = {
        'name': user_name,
        'socket_id': sid,
        'joined_at': datetime.now(timezone.utc).isoformat(),
        'is_muted': False,
        'is_speaking': False
    }
    
    await sio.enter_room(sid, room_id)
    participants_data = {uid: {'name': p['name'], 'is_muted': p['is_muted'], 'is_speaking': p.get('is_speaking', False)} for uid, p in room_participants[room_id].items()}
    await sio.emit('user_joined', {'room_id': room_id, 'user_id': user_id, 'user_name': user_name, 'participants': participants_data}, room=room_id)
    return {'success': True, 'participants': participants_data}

@sio.event
async def leave_room(sid, data):
    room_id, user_id = data.get('room_id'), data.get('user_id')
    if room_id in room_participants and user_id in room_participants[room_id]:
        del room_participants[room_id][user_id]
        await sio.leave_room(sid, room_id)
        await sio.emit('user_left', {'room_id': room_id, 'user_id': user_id}, room=room_id)
        if not room_participants[room_id]:
            del room_participants[room_id]
    return {'success': True}

@sio.event
async def send_room_message(sid, data):
    room_id, user_id, user_name, message = data.get('room_id'), data.get('user_id'), data.get('user_name'), data.get('message')
    if not all([room_id, user_id, message]):
        return {'success': False}
    
    msg_doc = {
        "room_id": room_id,
        "user_id": user_id,
        "user_name": user_name,
        "message": message,
        "timestamp": datetime.now(timezone.utc)
    }
    result = await db.room_messages.insert_one(msg_doc)
    msg_doc["_id"] = str(result.inserted_id)
    msg_doc["timestamp"] = msg_doc["timestamp"].isoformat()
    
    await sio.emit('room_message', msg_doc, room=room_id)
    return {'success': True}

@sio.event
async def send_personal_message(sid, data):
    sender_id, receiver_id, message = data.get('sender_id'), data.get('receiver_id'), data.get('message')
    if not all([sender_id, receiver_id, message]):
        return {'success': False}
    
    chat_id = '_'.join(sorted([sender_id, receiver_id]))
    msg_doc = {
        "chat_id": chat_id,
        "sender_id": sender_id,
        "receiver_id": receiver_id,
        "message": message,
        "is_read": False,
        "timestamp": datetime.now(timezone.utc)
    }
    result = await db.personal_messages.insert_one(msg_doc)
    msg_doc["_id"] = str(result.inserted_id)
    msg_doc["timestamp"] = msg_doc["timestamp"].isoformat()
    
    if receiver_id in online_users:
        await sio.emit('personal_message', msg_doc, to=online_users[receiver_id])
    await sio.emit('personal_message', msg_doc, to=sid)
    return {'success': True}

@sio.event
async def toggle_mute(sid, data):
    room_id, user_id, is_muted = data.get('room_id'), data.get('user_id'), data.get('is_muted')
    if room_id in room_participants and user_id in room_participants[room_id]:
        room_participants[room_id][user_id]['is_muted'] = is_muted
        await sio.emit('user_mute_toggled', {'room_id': room_id, 'user_id': user_id, 'is_muted': is_muted}, room=room_id)
    return {'success': True}

@sio.event
async def user_speaking(sid, data):
    room_id, user_id, is_speaking = data.get('room_id'), data.get('user_id'), data.get('is_speaking', True)
    if room_id in room_participants and user_id in room_participants[room_id]:
        room_participants[room_id][user_id]['is_speaking'] = is_speaking
        await sio.emit('user_speaking_changed', {'room_id': room_id, 'user_id': user_id, 'is_speaking': is_speaking}, room=room_id)

@sio.event
async def admin_mute_user(sid, data):
    room_id, target_user_id = data.get('room_id'), data.get('target_user_id')
    await sio.emit('force_mute', {'room_id': room_id, 'user_id': target_user_id}, room=room_id)
    if room_id in room_participants and target_user_id in room_participants[room_id]:
        room_participants[room_id][target_user_id]['is_muted'] = True
    return {'success': True}

@sio.event
async def admin_kick_user(sid, data):
    room_id, target_user_id = data.get('room_id'), data.get('target_user_id')
    await sio.emit('force_kick', {'room_id': room_id, 'user_id': target_user_id}, room=room_id)
    if room_id in room_participants and target_user_id in room_participants[room_id]:
        del room_participants[room_id][target_user_id]
    await sio.emit('user_kicked', {'room_id': room_id, 'user_id': target_user_id}, room=room_id)
    return {'success': True}

socket_app = socketio.ASGIApp(sio, other_asgi_app=app)

logging.basicConfig(level=logging.INFO)

@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    await db.users.create_index("referral_code", unique=True)
    await db.rooms.create_index("channel_name")
    await db.coin_activities.create_index([("user_id", 1), ("timestamp", -1)])
    
    admin_email = "admin@gaming.com"
    admin_password = "admin123"
    existing = await db.users.find_one({"email": admin_email})
    if not existing:
        await db.users.insert_one({
            "user_id": "SUPERADMIN",
            "email": admin_email,
            "password_hash": hash_password(admin_password),
            "name": "Super Admin",
            "role": "super_admin",
            "bio": "Platform Administrator",
            "profile_picture": None,
            "coins": 0,
            "can_create_rooms": True,
            "is_blocked": False,
            "is_online": False,
            "referral_code": "SUPERADMIN",
            "total_referrals": 0,
            "created_at": datetime.now(timezone.utc)
        })
        logging.info("Super admin created")
    
    test_users = [
        {"email": "subadmin@gaming.com", "password": "subadmin123", "name": "Sub Admin", "role": "sub_admin", "can_create": False},
        {"email": "user@gaming.com", "password": "user123", "name": "Test User", "role": "user", "can_create": True}
    ]
    
    for idx, tu in enumerate(test_users):
        if not await db.users.find_one({"email": tu["email"]}):
            user_id_str = f"USER{idx+1:05d}"
            await db.users.insert_one({
                "user_id": user_id_str,
                "email": tu["email"],
                "password_hash": hash_password(tu["password"]),
                "name": tu["name"],
                "role": tu["role"],
                "bio": "",
                "profile_picture": None,
                "coins": 500,
                "can_create_rooms": tu["can_create"],
                "is_blocked": False,
                "is_online": False,
                "referral_code": user_id_str,
                "total_referrals": 0,
                "created_at": datetime.now(timezone.utc)
            })
