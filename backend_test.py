#!/usr/bin/env python3

import requests
import sys
import json
from datetime import datetime

class GamingPlatformTester:
    def __init__(self, base_url="https://admin-voice-rooms.preview.emergentagent.com"):
        self.base_url = base_url
        self.session = requests.Session()
        self.tests_run = 0
        self.tests_passed = 0
        self.tokens = {}
        self.user_ids = {}
        self.room_ids = []
        self.sub_admin_ids = []

    def log(self, message, level="INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] {level}: {message}")

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None, cookies=None):
        """Run a single API test"""
        url = f"{self.base_url}/api/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        if headers:
            test_headers.update(headers)

        self.tests_run += 1
        self.log(f"Testing {name}...")
        
        try:
            if method == 'GET':
                response = self.session.get(url, headers=test_headers)
            elif method == 'POST':
                response = self.session.post(url, json=data, headers=test_headers)
            elif method == 'PUT':
                response = self.session.put(url, json=data, headers=test_headers)
            elif method == 'DELETE':
                response = self.session.delete(url, headers=test_headers)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                self.log(f"✅ {name} - Status: {response.status_code}", "PASS")
                try:
                    return True, response.json() if response.content else {}
                except:
                    return True, {}
            else:
                self.log(f"❌ {name} - Expected {expected_status}, got {response.status_code}", "FAIL")
                try:
                    error_detail = response.json()
                    self.log(f"   Error: {error_detail}", "ERROR")
                except:
                    self.log(f"   Response: {response.text[:200]}", "ERROR")
                return False, {}

        except Exception as e:
            self.log(f"❌ {name} - Exception: {str(e)}", "FAIL")
            return False, {}

    def test_authentication(self):
        """Test authentication endpoints"""
        self.log("=== TESTING AUTHENTICATION ===")
        
        # Test login with super admin
        success, response = self.run_test(
            "Super Admin Login",
            "POST",
            "auth/login",
            200,
            data={"email": "admin@gaming.com", "password": "admin123"}
        )
        if success:
            self.user_ids['super_admin'] = response.get('id')
            self.log(f"Super Admin ID: {self.user_ids['super_admin']}")

        # Test login with sub admin
        success, response = self.run_test(
            "Sub Admin Login",
            "POST",
            "auth/login",
            200,
            data={"email": "subadmin@gaming.com", "password": "subadmin123"}
        )
        if success:
            self.user_ids['sub_admin'] = response.get('id')
            self.log(f"Sub Admin ID: {self.user_ids['sub_admin']}")

        # Test login with regular user
        success, response = self.run_test(
            "User Login",
            "POST",
            "auth/login",
            200,
            data={"email": "user@gaming.com", "password": "user123"}
        )
        if success:
            self.user_ids['user'] = response.get('id')
            self.log(f"User ID: {self.user_ids['user']}")

        # Test /auth/me endpoint
        self.run_test(
            "Get Current User",
            "GET",
            "auth/me",
            200
        )

        # Test invalid login
        self.run_test(
            "Invalid Login",
            "POST",
            "auth/login",
            401,
            data={"email": "invalid@test.com", "password": "wrongpass"}
        )

    def test_user_management(self):
        """Test user management endpoints"""
        self.log("=== TESTING USER MANAGEMENT ===")
        
        # Login as super admin first to ensure we have the right permissions
        self.session.post(f"{self.base_url}/api/auth/login", 
                         json={"email": "admin@gaming.com", "password": "admin123"})

        # Get all users
        success, users = self.run_test(
            "Get All Users",
            "GET",
            "users",
            200
        )
        
        if success and users:
            test_user = None
            for user in users:
                if user.get('email') == 'user@gaming.com':
                    test_user = user
                    break
            
            if test_user:
                user_id = test_user['id']
                self.log(f"Using user ID for updates: {user_id}")
                
                # Test block user
                self.run_test(
                    "Block User",
                    "PUT",
                    f"users/{user_id}/block",
                    200
                )
                
                # Test unblock user
                self.run_test(
                    "Unblock User",
                    "PUT",
                    f"users/{user_id}/unblock",
                    200
                )
                
                # Test update coins
                self.run_test(
                    "Update User Coins",
                    "PUT",
                    f"users/{user_id}/coins?coins=500",
                    200
                )
                
                # Test update room permission
                self.run_test(
                    "Update Room Permission",
                    "PUT",
                    f"users/{user_id}/room-permission?can_create=true",
                    200
                )

    def test_sub_admin_management(self):
        """Test sub-admin management endpoints"""
        self.log("=== TESTING SUB-ADMIN MANAGEMENT ===")
        
        # Login as super admin
        self.session.post(f"{self.base_url}/api/auth/login", 
                         json={"email": "admin@gaming.com", "password": "admin123"})

        # Create sub-admin
        success, response = self.run_test(
            "Create Sub-Admin",
            "POST",
            "sub-admins",
            200,
            data={
                "email": f"testsubadmin_{datetime.now().strftime('%H%M%S')}@test.com",
                "password": "testpass123",
                "name": "Test Sub Admin"
            }
        )
        
        if success:
            sub_admin_id = response.get('id')
            self.sub_admin_ids.append(sub_admin_id)
            self.log(f"Created Sub-Admin ID: {sub_admin_id}")

        # Get all sub-admins
        self.run_test(
            "Get All Sub-Admins",
            "GET",
            "sub-admins",
            200
        )

    def test_room_management(self):
        """Test room management endpoints"""
        self.log("=== TESTING ROOM MANAGEMENT ===")
        
        # Login as user with room creation permission
        self.session.post(f"{self.base_url}/api/auth/login", 
                         json={"email": "user@gaming.com", "password": "user123"})

        # Create room
        success, response = self.run_test(
            "Create Room",
            "POST",
            "rooms",
            200,
            data={
                "name": f"Test Room {datetime.now().strftime('%H%M%S')}",
                "is_private": False,
                "max_users": 10
            }
        )
        
        if success:
            room_id = response.get('id')
            self.room_ids.append(room_id)
            self.log(f"Created Room ID: {room_id}")

        # Get all rooms
        success, rooms = self.run_test(
            "Get All Rooms",
            "GET",
            "rooms",
            200
        )

        if success and self.room_ids:
            room_id = self.room_ids[0]
            
            # Test join room
            self.run_test(
                "Join Room",
                "POST",
                f"rooms/{room_id}/join",
                200
            )
            
            # Test leave room
            self.run_test(
                "Leave Room",
                "POST",
                f"rooms/{room_id}/leave",
                200
            )

    def test_voice_controls(self):
        """Test voice room control endpoints"""
        self.log("=== TESTING VOICE CONTROLS ===")
        
        if not self.room_ids:
            self.log("No rooms available for voice control testing", "SKIP")
            return

        room_id = self.room_ids[0]
        
        # Login as room host (user)
        self.session.post(f"{self.base_url}/api/auth/login", 
                         json={"email": "user@gaming.com", "password": "user123"})

        # Test assign co-host (using sub-admin ID if available)
        if self.user_ids.get('sub_admin'):
            self.run_test(
                "Assign Co-Host",
                "PUT",
                f"rooms/{room_id}/assign-cohost?target_user_id={self.user_ids['sub_admin']}",
                200
            )

        # Test mute user
        if self.user_ids.get('sub_admin'):
            self.run_test(
                "Mute User",
                "PUT",
                f"rooms/{room_id}/mute-user?target_user_id={self.user_ids['sub_admin']}&mute=true",
                200
            )

        # Test kick user
        if self.user_ids.get('sub_admin'):
            self.run_test(
                "Kick User",
                "PUT",
                f"rooms/{room_id}/kick-user?target_user_id={self.user_ids['sub_admin']}",
                200
            )

    def test_agora_integration(self):
        """Test Agora token generation"""
        self.log("=== TESTING AGORA INTEGRATION ===")
        
        # Login as user
        self.session.post(f"{self.base_url}/api/auth/login", 
                         json={"email": "user@gaming.com", "password": "user123"})

        # Test Agora token generation (should work if configured, fail gracefully if not)
        success, response = self.run_test(
            "Generate Agora Token",
            "POST",
            "agora/token",
            200,  # Expecting success since Agora appears to be configured
            data={
                "channel_name": "test_channel",
                "user_id": 12345,
                "role": 1
            }
        )
        
        if not success:
            # Try again expecting 503 if Agora is not configured
            self.run_test(
                "Generate Agora Token (Not Configured)",
                "POST",
                "agora/token",
                503,
                data={
                    "channel_name": "test_channel",
                    "user_id": 12345,
                    "role": 1
                }
            )

    def test_stats_endpoint(self):
        """Test stats endpoint"""
        self.log("=== TESTING STATS ENDPOINT ===")
        
        # Login as super admin
        self.session.post(f"{self.base_url}/api/auth/login", 
                         json={"email": "admin@gaming.com", "password": "admin123"})

        self.run_test(
            "Get Platform Stats",
            "GET",
            "stats",
            200
        )

    def test_permission_enforcement(self):
        """Test role-based permission enforcement"""
        self.log("=== TESTING PERMISSION ENFORCEMENT ===")
        
        # Login as regular user
        self.session.post(f"{self.base_url}/api/auth/login", 
                         json={"email": "user@gaming.com", "password": "user123"})

        # Try to access super admin only endpoints (should fail)
        self.run_test(
            "User Access Sub-Admins (Should Fail)",
            "GET",
            "sub-admins",
            403
        )
        
        self.run_test(
            "User Update Coins (Should Fail)",
            "PUT",
            f"users/{self.user_ids.get('user', 'test')}/coins?coins=1000",
            403
        )

        # Login as sub admin
        self.session.post(f"{self.base_url}/api/auth/login", 
                         json={"email": "subadmin@gaming.com", "password": "subadmin123"})

        # Try to access super admin only endpoints (should fail)
        self.run_test(
            "Sub-Admin Create Sub-Admin (Should Fail)",
            "POST",
            "sub-admins",
            403,
            data={"email": "test@test.com", "password": "test", "name": "Test"}
        )

    def cleanup(self):
        """Clean up created resources"""
        self.log("=== CLEANUP ===")
        
        # Login as super admin for cleanup
        self.session.post(f"{self.base_url}/api/auth/login", 
                         json={"email": "admin@gaming.com", "password": "admin123"})

        # Delete created sub-admins
        for sub_admin_id in self.sub_admin_ids:
            self.run_test(
                f"Delete Sub-Admin {sub_admin_id}",
                "DELETE",
                f"sub-admins/{sub_admin_id}",
                200
            )

        # Delete created rooms
        for room_id in self.room_ids:
            self.run_test(
                f"Delete Room {room_id}",
                "DELETE",
                f"rooms/{room_id}",
                200
            )

    def run_all_tests(self):
        """Run all tests"""
        self.log("Starting Gaming Platform API Tests")
        self.log(f"Base URL: {self.base_url}")
        
        try:
            self.test_authentication()
            self.test_user_management()
            self.test_sub_admin_management()
            self.test_room_management()
            self.test_voice_controls()
            self.test_agora_integration()
            self.test_stats_endpoint()
            self.test_permission_enforcement()
            
        finally:
            self.cleanup()
            
        # Print results
        self.log("=== TEST RESULTS ===")
        self.log(f"Tests passed: {self.tests_passed}/{self.tests_run}")
        success_rate = (self.tests_passed / self.tests_run * 100) if self.tests_run > 0 else 0
        self.log(f"Success rate: {success_rate:.1f}%")
        
        return self.tests_passed == self.tests_run

def main():
    tester = GamingPlatformTester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())