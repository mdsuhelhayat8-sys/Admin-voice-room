# Social features endpoints
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from pydantic import BaseModel, EmailStr
from typing import List, Optional
from datetime import datetime, timezone
from bson import ObjectId
import os
import shutil

social_router = APIRouter(prefix="/social")

class UpdateProfileRequest(BaseModel):
    name: Optional[str] = None
    bio: Optional[str] = None
    
class FriendRequestAction(BaseModel):
    action: str  # 'accept' or 'reject'

class BlockUserRequest(BaseModel):
    blocked_user_id: str

class ReportUserRequest(BaseModel):
    reported_user_id: str
    reason: str

# Profile endpoints
async def update_profile_endpoint(request_data: UpdateProfileRequest, current_user: dict, db):
    update_data = {}
    if request_data.name:
        update_data["name"] = request_data.name
    if request_data.bio is not None:
        update_data["bio"] = request_data.bio
    
    if update_data:
        await db.users.update_one(
            {"_id": ObjectId(current_user["id"])},
            {"$set": update_data}
        )
    return {"message": "Profile updated successfully"}

# Friend system endpoints
async def send_friend_request_endpoint(receiver_id: str, current_user: dict, db):
    if receiver_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot send friend request to yourself")
    
    # Check if already friends
    existing = await db.friendships.find_one({
        "$or": [
            {"user_id": current_user["id"], "friend_id": receiver_id, "status": "accepted"},
            {"user_id": receiver_id, "friend_id": current_user["id"], "status": "accepted"}
        ]
    })
    if existing:
        raise HTTPException(status_code=400, detail="Already friends")
    
    # Check for pending request
    pending = await db.friendships.find_one({
        "$or": [
            {"user_id": current_user["id"], "friend_id": receiver_id, "status": "pending"},
            {"user_id": receiver_id, "friend_id": current_user["id"], "status": "pending"}
        ]
    })
    if pending:
        raise HTTPException(status_code=400, detail="Friend request already sent")
    
    friend_request = {
        "user_id": current_user["id"],
        "friend_id": receiver_id,
        "status": "pending",
        "created_at": datetime.now(timezone.utc)
    }
    await db.friendships.insert_one(friend_request)
    return {"message": "Friend request sent"}

async def get_friend_requests_endpoint(current_user: dict, db):
    requests = await db.friendships.find({
        "friend_id": current_user["id"],
        "status": "pending"
    }).to_list(100)
    
    result = []
    for req in requests:
        user = await db.users.find_one({"_id": ObjectId(req["user_id"])}, {"name": 1, "profile_picture": 1, "bio": 1})
        if user:
            result.append({
                "request_id": str(req["_id"]),
                "user_id": req["user_id"],
                "user_name": user["name"],
                "profile_picture": user.get("profile_picture"),
                "bio": user.get("bio", ""),
                "created_at": req["created_at"].isoformat()
            })
    return result

async def respond_friend_request_endpoint(request_id: str, action_data: FriendRequestAction, current_user: dict, db):
    friend_req = await db.friendships.find_one({"_id": ObjectId(request_id), "friend_id": current_user["id"]})
    if not friend_req:
        raise HTTPException(status_code=404, detail="Friend request not found")
    
    if action_data.action == "accept":
        await db.friendships.update_one(
            {"_id": ObjectId(request_id)},
            {"$set": {"status": "accepted", "accepted_at": datetime.now(timezone.utc)}}
        )
        return {"message": "Friend request accepted"}
    elif action_data.action == "reject":
        await db.friendships.delete_one({"_id": ObjectId(request_id)})
        return {"message": "Friend request rejected"}
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

async def get_friends_endpoint(current_user: dict, db):
    friendships = await db.friendships.find({
        "$or": [
            {"user_id": current_user["id"], "status": "accepted"},
            {"friend_id": current_user["id"], "status": "accepted"}
        ]
    }).to_list(1000)
    
    friend_ids = []
    for f in friendships:
        friend_id = f["friend_id"] if f["user_id"] == current_user["id"] else f["user_id"]
        friend_ids.append(ObjectId(friend_id))
    
    friends = await db.users.find(
        {"_id": {"$in": friend_ids}},
        {"name": 1, "profile_picture": 1, "bio": 1, "is_online": 1, "last_seen": 1}
    ).to_list(1000)
    
    result = []
    for friend in friends:
        result.append({
            "id": str(friend["_id"]),
            "name": friend["name"],
            "profile_picture": friend.get("profile_picture"),
            "bio": friend.get("bio", ""),
            "is_online": friend.get("is_online", False),
            "last_seen": friend.get("last_seen", datetime.now(timezone.utc)).isoformat()
        })
    return result

# Chat endpoints
async def get_personal_chats_endpoint(current_user: dict, db):
    # Get all chats where user is involved
    chats = await db.personal_messages.aggregate([
        {"$match": {"$or": [{"sender_id": current_user["id"]}, {"receiver_id": current_user["id"]}]}},
        {"$sort": {"timestamp": -1}},
        {"$group": {
            "_id": "$chat_id",
            "last_message": {"$first": "$message"},
            "last_timestamp": {"$first": "$timestamp"},
            "sender_id": {"$first": "$sender_id"},
            "receiver_id": {"$first": "$receiver_id"},
            "unread_count": {
                "$sum": {
                    "$cond": [
                        {"$and": [{"$eq": ["$receiver_id", current_user["id"]]}, {"$eq": ["$is_read", False]}]},
                        1,
                        0
                    ]
                }
            }
        }}
    ]).to_list(100)
    
    result = []
    for chat in chats:
        other_user_id = chat["receiver_id"] if chat["sender_id"] == current_user["id"] else chat["sender_id"]
        user = await db.users.find_one({"_id": ObjectId(other_user_id)}, {"name": 1, "profile_picture": 1, "is_online": 1})
        if user:
            result.append({
                "chat_id": chat["_id"],
                "user_id": other_user_id,
                "user_name": user["name"],
                "profile_picture": user.get("profile_picture"),
                "is_online": user.get("is_online", False),
                "last_message": chat["last_message"],
                "last_timestamp": chat["last_timestamp"].isoformat(),
                "unread_count": chat.get("unread_count", 0)
            })
    return sorted(result, key=lambda x: x["last_timestamp"], reverse=True)

async def get_chat_messages_endpoint(chat_id: str, limit: int, current_user: dict, db):
    messages = await db.personal_messages.find(
        {"chat_id": chat_id}
    ).sort("timestamp", -1).limit(limit).to_list(limit)
    
    # Mark as read
    await db.personal_messages.update_many(
        {"chat_id": chat_id, "receiver_id": current_user["id"], "is_read": False},
        {"$set": {"is_read": True}}
    )
    
    result = []
    for msg in reversed(messages):
        result.append({
            "id": str(msg["_id"]),
            "sender_id": msg["sender_id"],
            "receiver_id": msg["receiver_id"],
            "message": msg["message"],
            "is_read": msg.get("is_read", False),
            "timestamp": msg["timestamp"].isoformat()
        })
    return result

async def get_room_messages_endpoint(room_id: str, limit: int, db):
    messages = await db.room_messages.find(
        {"room_id": room_id}
    ).sort("timestamp", -1).limit(limit).to_list(limit)
    
    result = []
    for msg in reversed(messages):
        result.append({
            "id": str(msg["_id"]),
            "user_id": msg["user_id"],
            "user_name": msg["user_name"],
            "message": msg["message"],
            "timestamp": msg["timestamp"].isoformat()
        })
    return result

# Block/Report endpoints
async def block_user_endpoint(request_data: BlockUserRequest, current_user: dict, db):
    if request_data.blocked_user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot block yourself")
    
    block_doc = {
        "user_id": current_user["id"],
        "blocked_user_id": request_data.blocked_user_id,
        "created_at": datetime.now(timezone.utc)
    }
    await db.blocks.insert_one(block_doc)
    
    # Remove friendship if exists
    await db.friendships.delete_many({
        "$or": [
            {"user_id": current_user["id"], "friend_id": request_data.blocked_user_id},
            {"user_id": request_data.blocked_user_id, "friend_id": current_user["id"]}
        ]
    })
    return {"message": "User blocked successfully"}

async def get_blocked_users_endpoint(current_user: dict, db):
    blocks = await db.blocks.find({"user_id": current_user["id"]}).to_list(100)
    
    blocked_ids = [ObjectId(b["blocked_user_id"]) for b in blocks]
    users = await db.users.find(
        {"_id": {"$in": blocked_ids}},
        {"name": 1, "profile_picture": 1}
    ).to_list(100)
    
    result = []
    for user in users:
        result.append({
            "id": str(user["_id"]),
            "name": user["name"],
            "profile_picture": user.get("profile_picture")
        })
    return result

async def unblock_user_endpoint(user_id: str, current_user: dict, db):
    await db.blocks.delete_one({"user_id": current_user["id"], "blocked_user_id": user_id})
    return {"message": "User unblocked successfully"}

async def report_user_endpoint(request_data: ReportUserRequest, current_user: dict, db):
    report_doc = {
        "reporter_id": current_user["id"],
        "reported_user_id": request_data.reported_user_id,
        "reason": request_data.reason,
        "created_at": datetime.now(timezone.utc),
        "status": "pending"
    }
    await db.reports.insert_one(report_doc)
    return {"message": "User reported successfully"}
