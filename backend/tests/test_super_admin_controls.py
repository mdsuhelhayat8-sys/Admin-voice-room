"""
Test Suite for Super Admin Control System - Iteration 3
Tests: Leaderboard admin controls, room permissions, user management, sub-admin management
"""
import pytest
import requests
import os
import uuid

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://admin-voice-rooms.preview.emergentagent.com')

# Test credentials
SUPER_ADMIN = {"email": "admin@gaming.com", "password": "admin123"}
SUB_ADMIN = {"email": "subadmin@gaming.com", "password": "subadmin123"}
TEST_USER = {"email": "user@gaming.com", "password": "user123"}


@pytest.fixture(scope="module")
def admin_session():
    """Get authenticated super admin session"""
    session = requests.Session()
    response = session.post(f"{BASE_URL}/api/auth/login", json=SUPER_ADMIN)
    assert response.status_code == 200, f"Admin login failed: {response.text}"
    return session


@pytest.fixture(scope="module")
def user_session():
    """Get authenticated user session"""
    session = requests.Session()
    response = session.post(f"{BASE_URL}/api/auth/login", json=TEST_USER)
    assert response.status_code == 200, f"User login failed: {response.text}"
    return session


class TestSuperAdminLogin:
    """Test Super Admin authentication"""
    
    def test_super_admin_login_success(self):
        """Super Admin login returns correct role"""
        session = requests.Session()
        response = session.post(f"{BASE_URL}/api/auth/login", json=SUPER_ADMIN)
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "super_admin"
        assert data["email"] == "admin@gaming.com"
        assert data["name"] == "Super Admin"
        assert "can_create_rooms" in data
        
    def test_user_login_success(self):
        """Regular user login returns correct role"""
        session = requests.Session()
        response = session.post(f"{BASE_URL}/api/auth/login", json=TEST_USER)
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "user"
        assert "can_create_rooms" in data


class TestUserManagement:
    """Test user management endpoints"""
    
    def test_get_users_list(self, admin_session):
        """GET /api/users returns list of users (excluding super_admin)"""
        response = admin_session.get(f"{BASE_URL}/api/users")
        assert response.status_code == 200
        users = response.json()
        assert isinstance(users, list)
        # Super admin should not be in the list
        for user in users:
            assert user.get("role") != "super_admin"
            assert "id" in user
            assert "email" in user
            assert "coins" in user
            assert "can_create_rooms" in user
            assert "is_blocked" in user
    
    def test_update_user_coins(self, admin_session):
        """PUT /api/users/{id}/coins updates user coins"""
        # Get a user first
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        users = users_response.json()
        test_user = next((u for u in users if u["role"] == "user"), None)
        assert test_user is not None, "No test user found"
        
        user_id = test_user["id"]
        new_coins = test_user["coins"] + 50
        
        response = admin_session.put(f"{BASE_URL}/api/users/{user_id}/coins?coins={new_coins}")
        assert response.status_code == 200
        assert response.json()["message"] == "Coins updated"
        
        # Verify coins were updated
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        updated_user = next((u for u in users_response.json() if u["id"] == user_id), None)
        assert updated_user["coins"] == new_coins
    
    def test_toggle_room_permission(self, admin_session):
        """PUT /api/users/{id}/room-permission toggles room creation permission"""
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        users = users_response.json()
        test_user = next((u for u in users if u["role"] == "user"), None)
        assert test_user is not None
        
        user_id = test_user["id"]
        current_permission = test_user["can_create_rooms"]
        new_permission = not current_permission
        
        response = admin_session.put(f"{BASE_URL}/api/users/{user_id}/room-permission?can_create={str(new_permission).lower()}")
        assert response.status_code == 200
        
        # Verify permission was toggled
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        updated_user = next((u for u in users_response.json() if u["id"] == user_id), None)
        assert updated_user["can_create_rooms"] == new_permission
        
        # Toggle back
        admin_session.put(f"{BASE_URL}/api/users/{user_id}/room-permission?can_create={str(current_permission).lower()}")
    
    def test_block_unblock_user(self, admin_session):
        """PUT /api/users/{id}/block and /unblock work correctly"""
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        users = users_response.json()
        test_user = next((u for u in users if u["role"] == "user" and not u["is_blocked"]), None)
        assert test_user is not None
        
        user_id = test_user["id"]
        
        # Block user
        response = admin_session.put(f"{BASE_URL}/api/users/{user_id}/block")
        assert response.status_code == 200
        
        # Verify blocked
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        blocked_user = next((u for u in users_response.json() if u["id"] == user_id), None)
        assert blocked_user["is_blocked"] == True
        
        # Unblock user
        response = admin_session.put(f"{BASE_URL}/api/users/{user_id}/unblock")
        assert response.status_code == 200
        
        # Verify unblocked
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        unblocked_user = next((u for u in users_response.json() if u["id"] == user_id), None)
        assert unblocked_user["is_blocked"] == False


class TestLeaderboardAdminControls:
    """Test leaderboard admin control endpoints"""
    
    def test_get_weekly_leaderboard(self, admin_session):
        """GET /api/leaderboard/weekly returns leaderboard data"""
        response = admin_session.get(f"{BASE_URL}/api/leaderboard/weekly")
        assert response.status_code == 200
        data = response.json()
        assert "leaderboard" in data
        assert data["period"] == "weekly"
        assert isinstance(data["leaderboard"], list)
    
    def test_get_monthly_leaderboard(self, admin_session):
        """GET /api/leaderboard/monthly returns leaderboard data"""
        response = admin_session.get(f"{BASE_URL}/api/leaderboard/monthly")
        assert response.status_code == 200
        data = response.json()
        assert "leaderboard" in data
        assert data["period"] == "monthly"
    
    def test_boost_user_leaderboard(self, admin_session):
        """POST /api/leaderboard/boost-user adds coins to user"""
        # Get a user to boost
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        users = users_response.json()
        test_user = next((u for u in users if u["role"] == "user"), None)
        assert test_user is not None
        
        user_id = test_user["id"]
        boost_amount = 50
        
        response = admin_session.post(
            f"{BASE_URL}/api/leaderboard/boost-user",
            json={"user_id": user_id, "coins": boost_amount, "reason": "Test boost from pytest"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == f"User boosted by {boost_amount} coins"
        assert data["user_id"] == user_id
    
    def test_boost_user_negative_coins(self, admin_session):
        """POST /api/leaderboard/boost-user with negative coins demotes user"""
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        users = users_response.json()
        test_user = next((u for u in users if u["role"] == "user"), None)
        
        response = admin_session.post(
            f"{BASE_URL}/api/leaderboard/boost-user",
            json={"user_id": test_user["id"], "coins": -25, "reason": "Test demote"}
        )
        assert response.status_code == 200
    
    def test_distribute_weekly_rewards(self, admin_session):
        """POST /api/leaderboard/distribute-rewards?period=weekly distributes rewards"""
        response = admin_session.post(f"{BASE_URL}/api/leaderboard/distribute-rewards?period=weekly")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert data["period"] == "weekly"
    
    def test_distribute_monthly_rewards(self, admin_session):
        """POST /api/leaderboard/distribute-rewards?period=monthly distributes rewards"""
        response = admin_session.post(f"{BASE_URL}/api/leaderboard/distribute-rewards?period=monthly")
        assert response.status_code == 200
        data = response.json()
        assert data["period"] == "monthly"
    
    def test_reset_weekly_leaderboard(self, admin_session):
        """POST /api/leaderboard/reset?period=weekly resets leaderboard"""
        response = admin_session.post(f"{BASE_URL}/api/leaderboard/reset?period=weekly")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert data["period"] == "weekly"
        assert "Deleted" in data["message"]


class TestRoomManagement:
    """Test room management from admin panel"""
    
    def test_admin_create_room(self, admin_session):
        """POST /api/rooms - Super admin can create rooms"""
        room_name = f"Admin Test Room {uuid.uuid4().hex[:6]}"
        response = admin_session.post(
            f"{BASE_URL}/api/rooms",
            json={"name": room_name, "is_private": False}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == room_name
        assert "id" in data
        assert "channel_name" in data
        
        # Cleanup - delete the room
        room_id = data["id"]
        admin_session.delete(f"{BASE_URL}/api/rooms/{room_id}")
    
    def test_get_rooms_list(self, admin_session):
        """GET /api/rooms returns list of active rooms"""
        response = admin_session.get(f"{BASE_URL}/api/rooms")
        assert response.status_code == 200
        rooms = response.json()
        assert isinstance(rooms, list)
        for room in rooms:
            assert "id" in room
            assert "name" in room
            assert "host_name" in room
            assert "active_users" in room
    
    def test_admin_delete_room(self, admin_session):
        """DELETE /api/rooms/{id} - Super admin can delete any room"""
        # Create a room first
        room_name = f"Delete Test Room {uuid.uuid4().hex[:6]}"
        create_response = admin_session.post(
            f"{BASE_URL}/api/rooms",
            json={"name": room_name, "is_private": False}
        )
        room_id = create_response.json()["id"]
        
        # Delete the room
        response = admin_session.delete(f"{BASE_URL}/api/rooms/{room_id}")
        assert response.status_code == 200
        assert response.json()["message"] == "Room closed"


class TestSubAdminManagement:
    """Test sub-admin management endpoints"""
    
    def test_get_sub_admins_list(self, admin_session):
        """GET /api/sub-admins returns list of sub-admins"""
        response = admin_session.get(f"{BASE_URL}/api/sub-admins")
        assert response.status_code == 200
        admins = response.json()
        assert isinstance(admins, list)
        for admin in admins:
            assert "id" in admin
            assert "email" in admin
            assert "name" in admin
    
    def test_create_and_delete_sub_admin(self, admin_session):
        """POST /api/sub-admins creates sub-admin, DELETE removes it"""
        unique_email = f"test_subadmin_{uuid.uuid4().hex[:8]}@test.com"
        
        # Create sub-admin
        create_response = admin_session.post(
            f"{BASE_URL}/api/sub-admins",
            json={"email": unique_email, "password": "testpass123", "name": "Test Sub Admin"}
        )
        assert create_response.status_code == 200
        data = create_response.json()
        assert data["email"] == unique_email
        admin_id = data["id"]
        
        # Verify in list
        list_response = admin_session.get(f"{BASE_URL}/api/sub-admins")
        admins = list_response.json()
        assert any(a["id"] == admin_id for a in admins)
        
        # Delete sub-admin
        delete_response = admin_session.delete(f"{BASE_URL}/api/sub-admins/{admin_id}")
        assert delete_response.status_code == 200
        
        # Verify removed from list
        list_response = admin_session.get(f"{BASE_URL}/api/sub-admins")
        admins = list_response.json()
        assert not any(a["id"] == admin_id for a in admins)


class TestPermissionEnforcement:
    """Test that non-admin users cannot access admin endpoints"""
    
    def test_user_cannot_access_users_list(self, user_session):
        """Regular user cannot access /api/users"""
        response = user_session.get(f"{BASE_URL}/api/users")
        assert response.status_code == 403
    
    def test_user_cannot_boost_leaderboard(self, user_session):
        """Regular user cannot boost leaderboard"""
        response = user_session.post(
            f"{BASE_URL}/api/leaderboard/boost-user",
            json={"user_id": "test", "coins": 100, "reason": "test"}
        )
        assert response.status_code == 403
    
    def test_user_cannot_reset_leaderboard(self, user_session):
        """Regular user cannot reset leaderboard"""
        response = user_session.post(f"{BASE_URL}/api/leaderboard/reset?period=weekly")
        assert response.status_code == 403
    
    def test_user_cannot_distribute_rewards(self, user_session):
        """Regular user cannot distribute rewards"""
        response = user_session.post(f"{BASE_URL}/api/leaderboard/distribute-rewards?period=weekly")
        assert response.status_code == 403


class TestUserRoomPermission:
    """Test room creation permission for users"""
    
    def test_user_with_permission_can_create_room(self, admin_session):
        """User with can_create_rooms=true can create rooms"""
        # First ensure user has permission
        users_response = admin_session.get(f"{BASE_URL}/api/users")
        test_user = next((u for u in users_response.json() if u["email"] == "user@gaming.com"), None)
        
        if not test_user["can_create_rooms"]:
            admin_session.put(f"{BASE_URL}/api/users/{test_user['id']}/room-permission?can_create=true")
        
        # Login as user and try to create room
        user_session = requests.Session()
        user_session.post(f"{BASE_URL}/api/auth/login", json=TEST_USER)
        
        room_name = f"User Test Room {uuid.uuid4().hex[:6]}"
        response = user_session.post(
            f"{BASE_URL}/api/rooms",
            json={"name": room_name, "is_private": False}
        )
        assert response.status_code == 200
        
        # Cleanup
        room_id = response.json()["id"]
        admin_session.delete(f"{BASE_URL}/api/rooms/{room_id}")


class TestStats:
    """Test stats endpoint"""
    
    def test_get_platform_stats(self, admin_session):
        """GET /api/stats returns platform statistics"""
        response = admin_session.get(f"{BASE_URL}/api/stats")
        assert response.status_code == 200
        data = response.json()
        assert "total_users" in data
        assert "active_rooms" in data
        assert "total_coins_distributed" in data
        assert isinstance(data["total_users"], int)
        assert isinstance(data["active_rooms"], int)
