# Gaming Platform - Product Requirements Document

## Original Problem Statement
Upgrade the gaming platform with advanced role-based admin and room control systems. Features include Super Admin/Sub Admin/Room Admin permissions, Voice Room creation controls (using Agora), real-time chat, User Profiles, Referral System, and Leaderboard System. Super Admin must have full unrestricted control over the entire platform. Everything must be fully functional with backend integration — no fake UI.

## Tech Stack
- **Frontend**: React, TailwindCSS, Shadcn/UI, Phosphor Icons, Socket.io-client, Agora WebRTC SDK
- **Backend**: FastAPI, Python-SocketIO, Motor (MongoDB async), Agora Token Builder, bcrypt, JWT
- **Database**: MongoDB
- **Real-time**: Socket.io + Agora WebRTC

## Architecture
```
/app/backend/server.py  — All API routes (FastAPI + Socket.io)
/app/backend/run.py     — Uvicorn entry point
/app/frontend/src/App.js — React routes + BottomNav
/app/frontend/src/components/ — UI components
/app/frontend/src/contexts/AuthContext.jsx — Auth state management
```

## User Roles
- **Super Admin**: Full unrestricted platform control (bypass all restrictions)
- **Sub Admin**: User management (block/unblock), room moderation
- **User**: Join rooms, earn coins, referrals, profile management

## Completed Features (as of April 7, 2026)

### Core Auth & Roles
- [x] JWT Authentication (login, register, logout)
- [x] Role-based dashboards (Super Admin, Sub Admin, User)
- [x] Super Admin global bypass permissions

### Super Admin Control System (NEW - April 7, 2026)
- [x] Tabbed Admin Dashboard (Users, Rooms, Leaderboard, Sub Admins)
- [x] User Management: inline coin editing, room permission toggle (ON/OFF), block/unblock, delete
- [x] Room Management: Create Room from admin panel, Force Close any room
- [x] Leaderboard Admin Controls: Distribute weekly/monthly rewards, Boost/Demote user rank, Reset leaderboard
- [x] Sub Admin CRUD from admin panel
- [x] Bottom Navigation bar (Home, Leaderboard, Admin[super only], Profile)

### Room System
- [x] Voice Room creation (Agora + Socket.io)
- [x] Room permission system: canCreateRoom field, only Super Admin + permitted users see Create Room
- [x] Room host/co-host system
- [x] Room chat (Socket.io real-time messaging)

### User Features
- [x] User Profile page (view, edit name/bio, avatar upload)
- [x] Profile picture upload (local disk storage)
- [x] Referral System (referral codes, apply on registration, bonus coins)
- [x] Referral Stats widget on Profile page
- [x] Leaderboard System (weekly & monthly, coin activity aggregation)
- [x] Platform stats dashboard (admin)

## P0 - Next Up
- [ ] Real-time Personal Chat (1-to-1 messaging via Socket.io)
- [ ] Room Group Chat UI integration
- [ ] Friend/Connect System (send/accept/reject friend requests)

## P1 - Important
- [ ] Profile Picture upload with cloud/object storage
- [ ] Report/Block users in chat

## P2 - Backlog
- [ ] Co-Host permissions in Voice Rooms (mute/kick by co-host)
- [ ] Auto-reset cron for Weekly/Monthly leaderboards
- [ ] Backend refactoring (split server.py into route files)

## Key API Endpoints
- POST /api/auth/login, /api/auth/register, /api/auth/logout, GET /api/auth/me
- GET /api/users, PUT /api/users/:id/block, PUT /api/users/:id/unblock
- PUT /api/users/:id/coins, PUT /api/users/:id/room-permission
- DELETE /api/users/:id
- POST /api/rooms, GET /api/rooms, DELETE /api/rooms/:id
- GET /api/referrals/my-stats
- GET /api/leaderboard/weekly, GET /api/leaderboard/monthly
- POST /api/leaderboard/distribute-rewards, POST /api/leaderboard/reset
- POST /api/leaderboard/boost-user
- PUT /api/settings/rewards
- GET /api/profile, PUT /api/profile, POST /api/profile/picture
- GET /api/stats
- POST /api/sub-admins, GET /api/sub-admins, DELETE /api/sub-admins/:id

## DB Collections
- `users`: email, password_hash, name, role, coins, referral_code, referred_by, total_referrals, profile_picture, can_create_rooms, is_blocked
- `rooms`: name, channel_name, host_id, co_host_id, is_private, max_users, is_active
- `coin_activities`: user_id, amount, activity_type, description, timestamp
- `room_messages`: room_id, user_id, user_name, message, timestamp
- `personal_messages`: chat_id, sender_id, receiver_id, message, is_read, timestamp

## Test Credentials
See /app/memory/test_credentials.md
