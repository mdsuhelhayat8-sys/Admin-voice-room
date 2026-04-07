from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import socketio
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Dict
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

# Create Socket.IO server with CORS
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins='*',
    logger=True,
    engineio_logger=True
)

app = FastAPI()
api_router = APIRouter(prefix="/api")

JWT_SECRET = os.environ.get('JWT_SECRET')
JWT_ALGORITHM = "HS256"
AGORA_APP_ID = os.environ.get('AGORA_APP_ID', 'demo_app_id')
AGORA_APP_CERTIFICATE = os.environ.get('AGORA_APP_CERTIFICATE', '')

# In-memory room state for real-time tracking
room_participants: Dict[str, Dict] = {}  # {room_id: {user_id: {name, socket_id, joined_at, is_muted}}}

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
        user["_id"] = str(user["_id"])
        user.pop("password_hash", None)
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# Socket.IO event handlers
@sio.event
async def connect(sid, environ):
    logging.info(f"Client connected: {sid}")
    await sio.emit('connected', {'sid': sid}, to=sid)

@sio.event
async def disconnect(sid):
    logging.info(f"Client disconnected: {sid}")
    # Remove user from all rooms they were in
    for room_id, participants in list(room_participants.items()):
        for user_id, data in list(participants.items()):
            if data.get('socket_id') == sid:
                del room_participants[room_id][user_id]
                await sio.emit('user_left', {
                    'room_id': room_id,
                    'user_id': user_id,
                    'participants': list(room_participants[room_id].keys())
                }, room=room_id)
                # Update DB
                await db.rooms.update_one(
                    {"_id": ObjectId(room_id)},
                    {"$pull": {"participants": user_id}, "$inc": {"active_users": -1}}
                )
                if not room_participants[room_id]:
                    del room_participants[room_id]

@sio.event
async def join_room(sid, data):
    room_id = data.get('room_id')
    user_id = data.get('user_id')
    user_name = data.get('user_name')
    
    if not all([room_id, user_id, user_name]):
        return {'success': False, 'error': 'Missing required fields'}
    
    # Initialize room if not exists
    if room_id not in room_participants:
        room_participants[room_id] = {}
    
    # Add user to room
    room_participants[room_id][user_id] = {
        'name': user_name,
        'socket_id': sid,
        'joined_at': datetime.now(timezone.utc).isoformat(),
        'is_muted': False,
        'is_speaking': False
    }
    
    # Join Socket.IO room
    await sio.enter_room(sid, room_id)
    
    # Notify all participants
    participants_data = {
        uid: {
            'name': pdata['name'],
            'is_muted': pdata['is_muted'],
            'is_speaking': pdata.get('is_speaking', False)
        } for uid, pdata in room_participants[room_id].items()
    }
    
    await sio.emit('user_joined', {
        'room_id': room_id,
        'user_id': user_id,
        'user_name': user_name,
        'participants': participants_data
    }, room=room_id)
    
    logging.info(f"User {user_name} ({user_id}) joined room {room_id}")
    return {'success': True, 'participants': participants_data}

@sio.event
async def leave_room(sid, data):
    room_id = data.get('room_id')
    user_id = data.get('user_id')
    
    if room_id in room_participants and user_id in room_participants[room_id]:
        del room_participants[room_id][user_id]
        await sio.leave_room(sid, room_id)
        
        participants_data = {
            uid: {
                'name': pdata['name'],
                'is_muted': pdata['is_muted'],
                'is_speaking': pdata.get('is_speaking', False)
            } for uid, pdata in room_participants[room_id].items()
        }
        
        await sio.emit('user_left', {
            'room_id': room_id,
            'user_id': user_id,
            'participants': participants_data
        }, room=room_id)
        
        if not room_participants[room_id]:
            del room_participants[room_id]
        
        logging.info(f"User {user_id} left room {room_id}")
    
    return {'success': True}

@sio.event
async def toggle_mute(sid, data):
    room_id = data.get('room_id')
    user_id = data.get('user_id')
    is_muted = data.get('is_muted')
    
    if room_id in room_participants and user_id in room_participants[room_id]:
        room_participants[room_id][user_id]['is_muted'] = is_muted
        
        await sio.emit('user_mute_toggled', {
            'room_id': room_id,
            'user_id': user_id,
            'is_muted': is_muted
        }, room=room_id)
        
        logging.info(f"User {user_id} {'muted' if is_muted else 'unmuted'} in room {room_id}")
    
    return {'success': True}

@sio.event
async def user_speaking(sid, data):
    room_id = data.get('room_id')
    user_id = data.get('user_id')
    is_speaking = data.get('is_speaking', True)
    
    if room_id in room_participants and user_id in room_participants[room_id]:
        room_participants[room_id][user_id]['is_speaking'] = is_speaking
        
        await sio.emit('user_speaking_changed', {
            'room_id': room_id,
            'user_id': user_id,
            'is_speaking': is_speaking
        }, room=room_id)

@sio.event
async def admin_mute_user(sid, data):
    room_id = data.get('room_id')
    target_user_id = data.get('target_user_id')
    admin_user_id = data.get('admin_user_id')
    
    await sio.emit('force_mute', {
        'room_id': room_id,
        'user_id': target_user_id
    }, room=room_id)
    
    if room_id in room_participants and target_user_id in room_participants[room_id]:
        room_participants[room_id][target_user_id]['is_muted'] = True
    
    logging.info(f"Admin {admin_user_id} muted user {target_user_id} in room {room_id}")
    return {'success': True}

@sio.event
async def admin_kick_user(sid, data):
    room_id = data.get('room_id')
    target_user_id = data.get('target_user_id')
    admin_user_id = data.get('admin_user_id')
    
    await sio.emit('force_kick', {
        'room_id': room_id,
        'user_id': target_user_id
    }, room=room_id)
    
    if room_id in room_participants and target_user_id in room_participants[room_id]:
        del room_participants[room_id][target_user_id]
    
    participants_data = {
        uid: {
            'name': pdata['name'],
            'is_muted': pdata['is_muted'],
            'is_speaking': pdata.get('is_speaking', False)
        } for uid, pdata in room_participants.get(room_id, {}).items()
    }
    
    await sio.emit('user_kicked', {
        'room_id': room_id,
        'user_id': target_user_id,
        'participants': participants_data
    }, room=room_id)
    
    logging.info(f"Admin {admin_user_id} kicked user {target_user_id} from room {room_id}")
    return {'success': True}

# Pydantic models
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    name: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class RoomCreateRequest(BaseModel):
    name: str
    is_private: bool = False
    max_users: int = 20

class AgoraTokenRequest(BaseModel):
    channel_name: str
    user_id: int
    role: int = 1

class SubAdminCreateRequest(BaseModel):
    email: EmailStr
    password: str
    name: str

# Auth endpoints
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

# User management
@api_router.get("/users")
async def get_users(current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["super_admin", "sub_admin"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    users = await db.users.find({}, {"_id": 1, "email": 1, "name": 1, "role": 1, "coins": 1, "can_create_rooms": 1, "is_blocked": 1, "created_at": 1}).to_list(1000)
    
    result = []
    for user in users:
        if user.get("role") != "super_admin":
            result.append({
                "id": str(user["_id"]),
                "email": user["email"],
                "name": user["name"],
                "role": user.get("role", "user"),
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
async def update_coins(user_id: str, coins: int, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admin can modify coins")
    
    result = await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"coins": coins}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "Coins updated successfully"}

@api_router.put("/users/{user_id}/room-permission")
async def update_room_permission(user_id: str, can_create: bool, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "super_admin":
        raise HTTPException(status_code=403, detail="Only super admin can modify room permissions")
    
    result = await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"can_create_rooms": can_create}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "Room permission updated successfully"}

# Sub-admin management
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

# Room management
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
        "active_users": 0,
        "participants": [],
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
    rooms = await db.rooms.find({"is_active": True}).to_list(100)
    
    result = []
    for room in rooms:
        room_id = str(room["_id"])
        # Get real-time participant count from in-memory state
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

@api_router.get("/rooms/{room_id}/participants")
async def get_room_participants(room_id: str, current_user: dict = Depends(get_current_user)):
    room = await db.rooms.find_one({"_id": ObjectId(room_id), "is_active": True})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    # Return real-time participants from in-memory state
    participants = room_participants.get(room_id, {})
    return {
        "room_id": room_id,
        "participants": {
            uid: {
                'name': data['name'],
                'is_muted': data['is_muted'],
                'is_speaking': data.get('is_speaking', False),
                'joined_at': data['joined_at']
            } for uid, data in participants.items()
        }
    }

@api_router.delete("/rooms/{room_id}")
async def delete_room(room_id: str, current_user: dict = Depends(get_current_user)):
    room = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    if current_user["role"] != "super_admin" and room["host_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Only host or super admin can delete room")
    
    await db.rooms.update_one({"_id": ObjectId(room_id)}, {"$set": {"is_active": False}})
    
    # Notify all participants via Socket.IO
    await sio.emit('room_closed', {'room_id': room_id}, room=room_id)
    
    # Clear in-memory state
    if room_id in room_participants:
        del room_participants[room_id]
    
    return {"message": "Room closed successfully"}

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
    
    # Notify via Socket.IO
    await sio.emit('cohost_assigned', {
        'room_id': room_id,
        'user_id': target_user_id,
        'user_name': target_user["name"]
    }, room=room_id)
    
    return {"message": "Co-host assigned successfully"}

# Agora token generation
@api_router.post("/agora/token")
async def generate_agora_token(request_data: AgoraTokenRequest, current_user: dict = Depends(get_current_user)):
    if not AGORA_APP_ID or not AGORA_APP_CERTIFICATE:
        raise HTTPException(status_code=503, detail="Agora not configured. Using demo mode.")
    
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
            "app_id": AGORA_APP_ID,
            "expires_in": expiration_seconds
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Token generation failed: {str(e)}")

# Stats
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
    allow_origins=[os.environ.get('FRONTEND_URL', 'http://localhost:3000'), '*'],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Socket.IO
socket_app = socketio.ASGIApp(sio, other_asgi_app=app)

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
