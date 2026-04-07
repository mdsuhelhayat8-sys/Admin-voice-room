from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends, UploadFile, File
from fastapi.responses import FileResponse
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
import shutil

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
    engineio_logger=False
)

app = FastAPI()
api_router = APIRouter(prefix="/api")

JWT_SECRET = os.environ.get('JWT_SECRET')
JWT_ALGORITHM = "HS256"
AGORA_APP_ID = os.environ.get('AGORA_APP_ID', 'demo_app_id')
AGORA_APP_CERTIFICATE = os.environ.get('AGORA_APP_CERTIFICATE', '')

# In-memory state for real-time features
room_participants: Dict[str, Dict] = {}  # {room_id: {user_id: {name, socket_id, joined_at, is_muted}}}
online_users: Dict[str, str] = {}  # {user_id: socket_id}
typing_users: Dict[str, set] = {}  # {chat_id: set of user_ids}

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
    # Remove from online users
    user_id_to_remove = None
    for user_id, socket_id in online_users.items():
        if socket_id == sid:
            user_id_to_remove = user_id
            break
    
    if user_id_to_remove:
        del online_users[user_id_to_remove]
        # Update user status
        await db.users.update_one(
            {"_id": ObjectId(user_id_to_remove)},
            {"$set": {"is_online": False, "last_seen": datetime.now(timezone.utc)}}
        )
        # Notify friends
        await sio.emit('user_offline', {'user_id': user_id_to_remove}, broadcast=True)
    
    # Remove from room participants
    for room_id, participants in list(room_participants.items()):
        for user_id, data in list(participants.items()):
            if data.get('socket_id') == sid:
                del room_participants[room_id][user_id]
                await sio.emit('user_left', {
                    'room_id': room_id,
                    'user_id': user_id,
                    'participants': {uid: {'name': pdata['name'], 'is_muted': pdata['is_muted'], 'is_speaking': pdata.get('is_speaking', False)} for uid, pdata in room_participants[room_id].items()}
                }, room=room_id)
                await db.rooms.update_one(
                    {"_id": ObjectId(room_id)},
                    {"$pull": {"participants": user_id}, "$inc": {"active_users": -1}}
                )
                if not room_participants[room_id]:
                    del room_participants[room_id]

@sio.event
async def user_online(sid, data):
    user_id = data.get('user_id')
    if user_id:
        online_users[user_id] = sid
        await db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"is_online": True, "last_seen": datetime.now(timezone.utc)}}
        )
        await sio.emit('user_online', {'user_id': user_id}, broadcast=True)

@sio.event
async def join_room(sid, data):
    room_id = data.get('room_id')
    user_id = data.get('user_id')
    user_name = data.get('user_name')
    
    if not all([room_id, user_id, user_name]):
        return {'success': False, 'error': 'Missing required fields'}
    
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
    
    return {'success': True}

@sio.event
async def send_room_message(sid, data):
    room_id = data.get('room_id')
    user_id = data.get('user_id')
    user_name = data.get('user_name')
    message = data.get('message')
    
    if not all([room_id, user_id, user_name, message]):
        return {'success': False, 'error': 'Missing fields'}
    
    # Save to database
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
    
    # Broadcast to room
    await sio.emit('room_message', msg_doc, room=room_id)
    return {'success': True, 'message_id': str(result.inserted_id)}

@sio.event
async def send_personal_message(sid, data):
    sender_id = data.get('sender_id')
    receiver_id = data.get('receiver_id')
    message = data.get('message')
    
    if not all([sender_id, receiver_id, message]):
        return {'success': False, 'error': 'Missing fields'}
    
    # Create chat_id (consistent for both users)
    chat_id = '_'.join(sorted([sender_id, receiver_id]))
    
    # Save to database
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
    
    # Send to receiver if online
    if receiver_id in online_users:
        await sio.emit('personal_message', msg_doc, to=online_users[receiver_id])
    
    # Send back to sender
    await sio.emit('personal_message', msg_doc, to=sid)
    
    return {'success': True, 'message_id': str(result.inserted_id)}

@sio.event
async def typing_indicator(sid, data):
    chat_id = data.get('chat_id')
    user_id = data.get('user_id')
    is_typing = data.get('is_typing', True)
    receiver_id = data.get('receiver_id')
    
    if receiver_id and receiver_id in online_users:
        await sio.emit('user_typing', {
            'chat_id': chat_id,
            'user_id': user_id,
            'is_typing': is_typing
        }, to=online_users[receiver_id])

@sio.event
async def mark_message_read(sid, data):
    message_id = data.get('message_id')
    if message_id:
        await db.personal_messages.update_one(
            {"_id": ObjectId(message_id)},
            {"$set": {"is_read": True}}
        )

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
    
    await sio.emit('force_mute', {
        'room_id': room_id,
        'user_id': target_user_id
    }, room=room_id)
    
    if room_id in room_participants and target_user_id in room_participants[room_id]:
        room_participants[room_id][target_user_id]['is_muted'] = True
    return {'success': True}

@sio.event
async def admin_kick_user(sid, data):
    room_id = data.get('room_id')
    target_user_id = data.get('target_user_id')
    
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
    return {'success': True}