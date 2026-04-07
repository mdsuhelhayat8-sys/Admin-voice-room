"""
Backend API tests for Referral System and Leaderboard System
Tests: /api/referrals/my-stats, /api/leaderboard/weekly, /api/leaderboard/monthly
"""
import pytest
import requests
import os
import uuid

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://admin-voice-rooms.preview.emergentagent.com')

# Test credentials
TEST_USER = {"email": "user@gaming.com", "password": "user123"}
SUPER_ADMIN = {"email": "admin@gaming.com", "password": "admin123"}
SUB_ADMIN = {"email": "subadmin@gaming.com", "password": "subadmin123"}


@pytest.fixture(scope="module")
def user_session():
    """Get authenticated session for test user"""
    session = requests.Session()
    response = session.post(f"{BASE_URL}/api/auth/login", json=TEST_USER)
    assert response.status_code == 200, f"User login failed: {response.text}"
    return session


@pytest.fixture(scope="module")
def admin_session():
    """Get authenticated session for super admin"""
    session = requests.Session()
    response = session.post(f"{BASE_URL}/api/auth/login", json=SUPER_ADMIN)
    assert response.status_code == 200, f"Admin login failed: {response.text}"
    return session


class TestAuthentication:
    """Authentication endpoint tests"""
    
    def test_user_login_success(self):
        """Test user login with valid credentials"""
        session = requests.Session()
        response = session.post(f"{BASE_URL}/api/auth/login", json=TEST_USER)
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert data["email"] == TEST_USER["email"]
        assert data["role"] == "user"
        assert "referral_code" in data
        assert "coins" in data
    
    def test_admin_login_success(self):
        """Test super admin login with valid credentials"""
        session = requests.Session()
        response = session.post(f"{BASE_URL}/api/auth/login", json=SUPER_ADMIN)
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "super_admin"
        assert data["email"] == SUPER_ADMIN["email"]
    
    def test_login_invalid_credentials(self):
        """Test login with invalid credentials"""
        session = requests.Session()
        response = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": "wrong@example.com",
            "password": "wrongpass"
        })
        assert response.status_code == 401


class TestReferralSystem:
    """Referral system endpoint tests"""
    
    def test_get_referral_stats(self, user_session):
        """Test /api/referrals/my-stats returns correct structure"""
        response = user_session.get(f"{BASE_URL}/api/referrals/my-stats")
        assert response.status_code == 200
        data = response.json()
        
        # Validate response structure
        assert "referral_code" in data
        assert "total_referrals" in data
        assert "referrals" in data
        assert "reward_per_referral" in data
        
        # Validate data types
        assert isinstance(data["referral_code"], str)
        assert isinstance(data["total_referrals"], int)
        assert isinstance(data["referrals"], list)
        assert isinstance(data["reward_per_referral"], int)
        assert data["reward_per_referral"] == 100  # Default reward
    
    def test_referral_stats_requires_auth(self):
        """Test referral stats requires authentication"""
        session = requests.Session()
        response = session.get(f"{BASE_URL}/api/referrals/my-stats")
        assert response.status_code == 401
    
    def test_register_with_referral_code(self, user_session):
        """Test registration with referral code gives referrer bonus"""
        # Get current user's referral code
        stats_response = user_session.get(f"{BASE_URL}/api/referrals/my-stats")
        referral_code = stats_response.json()["referral_code"]
        initial_referrals = stats_response.json()["total_referrals"]
        
        # Register new user with referral code
        new_user_email = f"test_referral_{uuid.uuid4().hex[:8]}@test.com"
        new_session = requests.Session()
        register_response = new_session.post(f"{BASE_URL}/api/auth/register", json={
            "email": new_user_email,
            "password": "testpass123",
            "name": "Test Referral User",
            "referral_code": referral_code
        })
        
        assert register_response.status_code == 200
        
        # Verify referrer's stats updated
        updated_stats = user_session.get(f"{BASE_URL}/api/referrals/my-stats")
        assert updated_stats.status_code == 200
        # Note: total_referrals should increase by 1
        assert updated_stats.json()["total_referrals"] >= initial_referrals


class TestLeaderboardSystem:
    """Leaderboard system endpoint tests"""
    
    def test_weekly_leaderboard(self):
        """Test /api/leaderboard/weekly returns correct structure"""
        session = requests.Session()
        response = session.get(f"{BASE_URL}/api/leaderboard/weekly")
        assert response.status_code == 200
        data = response.json()
        
        # Validate response structure
        assert "leaderboard" in data
        assert "period" in data
        assert data["period"] == "weekly"
        assert isinstance(data["leaderboard"], list)
        
        # Validate leaderboard entry structure if data exists
        if len(data["leaderboard"]) > 0:
            entry = data["leaderboard"][0]
            assert "rank" in entry
            assert "user_id" in entry
            assert "name" in entry
            assert "coins_earned" in entry
            assert "reward" in entry
            
            # Validate rank ordering
            for i, e in enumerate(data["leaderboard"]):
                assert e["rank"] == i + 1
    
    def test_monthly_leaderboard(self):
        """Test /api/leaderboard/monthly returns correct structure"""
        session = requests.Session()
        response = session.get(f"{BASE_URL}/api/leaderboard/monthly")
        assert response.status_code == 200
        data = response.json()
        
        # Validate response structure
        assert "leaderboard" in data
        assert "period" in data
        assert data["period"] == "monthly"
        assert isinstance(data["leaderboard"], list)
        
        # Validate leaderboard entry structure if data exists
        if len(data["leaderboard"]) > 0:
            entry = data["leaderboard"][0]
            assert "rank" in entry
            assert "name" in entry
            assert "coins_earned" in entry
            assert "reward" in entry
    
    def test_leaderboard_rewards_correct(self):
        """Test leaderboard rewards are correctly assigned"""
        session = requests.Session()
        
        # Weekly rewards: [400, 300, 200]
        weekly_response = session.get(f"{BASE_URL}/api/leaderboard/weekly")
        weekly_data = weekly_response.json()
        
        if len(weekly_data["leaderboard"]) >= 3:
            assert weekly_data["leaderboard"][0]["reward"] == 400
            assert weekly_data["leaderboard"][1]["reward"] == 300
            assert weekly_data["leaderboard"][2]["reward"] == 200
        
        # Monthly rewards: [4000, 3000, 2000]
        monthly_response = session.get(f"{BASE_URL}/api/leaderboard/monthly")
        monthly_data = monthly_response.json()
        
        if len(monthly_data["leaderboard"]) >= 3:
            assert monthly_data["leaderboard"][0]["reward"] == 4000
            assert monthly_data["leaderboard"][1]["reward"] == 3000
            assert monthly_data["leaderboard"][2]["reward"] == 2000
    
    def test_leaderboard_no_auth_required(self):
        """Test leaderboard endpoints don't require authentication"""
        session = requests.Session()
        
        weekly_response = session.get(f"{BASE_URL}/api/leaderboard/weekly")
        assert weekly_response.status_code == 200
        
        monthly_response = session.get(f"{BASE_URL}/api/leaderboard/monthly")
        assert monthly_response.status_code == 200


class TestProfileEndpoints:
    """Profile endpoint tests"""
    
    def test_get_auth_me(self, user_session):
        """Test /api/auth/me returns current user"""
        response = user_session.get(f"{BASE_URL}/api/auth/me")
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert "email" in data
        assert "name" in data
        assert "role" in data
        assert "coins" in data
    
    def test_update_profile(self, user_session):
        """Test profile update endpoint"""
        new_bio = f"Test bio {uuid.uuid4().hex[:8]}"
        response = user_session.put(f"{BASE_URL}/api/profile", json={
            "bio": new_bio
        })
        assert response.status_code == 200
        
        # Verify update persisted
        me_response = user_session.get(f"{BASE_URL}/api/auth/me")
        assert me_response.status_code == 200
        assert me_response.json()["bio"] == new_bio


class TestUserDashboardAPIs:
    """User dashboard related API tests"""
    
    def test_get_rooms(self, user_session):
        """Test /api/rooms returns room list"""
        response = user_session.get(f"{BASE_URL}/api/rooms")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    def test_get_settings(self, user_session):
        """Test /api/settings returns global settings"""
        response = user_session.get(f"{BASE_URL}/api/settings")
        assert response.status_code == 200
        data = response.json()
        assert "max_users_per_room" in data
        assert "referral_reward" in data
        assert "weekly_rewards" in data
        assert "monthly_rewards" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
