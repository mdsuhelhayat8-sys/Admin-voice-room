import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

async def fix_users():
    mongo_url = os.environ['MONGO_URL']
    client = AsyncIOMotorClient(mongo_url)
    db = client[os.environ['DB_NAME']]
    
    # Update users without referral_code
    users = await db.users.find({"referral_code": {"$exists": False}}).to_list(1000)
    for idx, user in enumerate(users):
        if user.get("role") == "super_admin":
            ref_code = "SUPERADMIN"
        elif user.get("role") == "sub_admin":
            ref_code = f"ADMIN{str(user['_id'])[:6].upper()}"
        else:
            ref_code = f"USER{idx+1:05d}"
        
        await db.users.update_one(
            {"_id": user["_id"]},
            {"$set": {"referral_code": ref_code, "total_referrals": 0, "referred_by": None}}
        )
        print(f"Updated {user.get('email')} with code {ref_code}")
    
    # Also update null referral codes
    null_users = await db.users.find({"referral_code": None}).to_list(1000)
    for idx, user in enumerate(null_users):
        ref_code = f"USER{idx+1000:05d}"
        await db.users.update_one(
            {"_id": user["_id"]},
            {"$set": {"referral_code": ref_code, "total_referrals": 0}}
        )
        print(f"Fixed null code for {user.get('email')} with {ref_code}")
    
    print("✅ All users fixed!")
    client.close()

asyncio.run(fix_users())
