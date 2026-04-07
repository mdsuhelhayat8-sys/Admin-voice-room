import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Switch } from './ui/switch';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';
import { Badge } from './ui/badge';
import { toast } from 'sonner';
import { Plus, Radio, Coins, SignOut, Crown, ShieldStar, Users, User, Trophy } from '@phosphor-icons/react';

const API_URL = process.env.REACT_APP_BACKEND_URL;

export const UserDashboard = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [rooms, setRooms] = useState([]);
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [newRoom, setNewRoom] = useState({ name: '', is_private: false, max_users: 10 });

  useEffect(() => {
    fetchRooms();
  }, []);

  const fetchRooms = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/rooms`, { withCredentials: true });
      setRooms(response.data);
    } catch (error) {
      toast.error('Failed to fetch rooms');
    }
  };

  const handleCreateRoom = async () => {
    try {
      const response = await axios.post(`${API_URL}/api/rooms`, newRoom, { withCredentials: true });
      toast.success('Room created successfully!');
      setShowCreateDialog(false);
      setNewRoom({ name: '', is_private: false, max_users: 10 });
      navigate(`/room/${response.data.id}`);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to create room');
    }
  };

  const handleJoinRoom = async (roomId) => {
    navigate(`/room/${roomId}`);
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen bg-[#0A0A0A] p-6" data-testid="user-dashboard">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-4xl sm:text-5xl font-black tracking-tighter uppercase text-white" data-testid="dashboard-title">
              Voice Rooms
            </h1>
            <p className="text-[#8A8A8E] mt-2">Welcome back, {user?.name}</p>
          </div>
          <div className="flex gap-3">
            <Button
              onClick={() => navigate('/leaderboard')}
              variant="outline"
              className="border-2 border-[#FFD60A] text-[#FFD60A] hover:bg-[#FFD60A] hover:text-black"
              data-testid="leaderboard-button"
            >
              <Trophy size={18} className="mr-2" weight="bold" />
              Leaderboard
            </Button>
            <Button
              onClick={() => navigate('/profile')}
              variant="outline"
              className="border-2 border-[#007AFF] text-[#007AFF] hover:bg-[#007AFF] hover:text-white"
              data-testid="profile-button"
            >
              <User size={18} className="mr-2" weight="bold" />
              Profile
            </Button>
            <Button
              data-testid="logout-button"
              onClick={handleLogout}
              variant="outline"
              className="border-[#2A2A2A] text-white hover:bg-[#1A1A1A] hover:text-white"
            >
              <SignOut size={18} className="mr-2" weight="bold" />
              Logout
            </Button>
          </div>
        </div>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
          <div className="bg-gradient-to-br from-[#141414] to-[#1A1A1A] border-2 border-[#007AFF]/30 p-6 hover:border-[#007AFF] transition-all duration-300 slide-up" data-testid="user-coins" style={{ boxShadow: '0 0 30px rgba(0, 122, 255, 0.2)' }}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Your Coins</span>
              <Coins size={32} className="text-[#FFD60A]" weight="duotone" style={{ filter: 'drop-shadow(0 0 10px rgba(255, 214, 10, 0.6))' }} />
            </div>
            <div className="text-5xl font-black text-white neon-text" style={{ textShadow: '0 0 20px rgba(255, 214, 10, 0.6)' }}>{user?.coins || 0}</div>
          </div>

          <div className="bg-gradient-to-br from-[#141414] to-[#1A1A1A] border-2 border-[#32D74B]/30 p-6 hover:border-[#32D74B] transition-all duration-300 slide-up" data-testid="active-rooms-count" style={{ boxShadow: '0 0 30px rgba(50, 215, 75, 0.2)' }}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Active Rooms</span>
              <Radio size={32} className="text-[#32D74B]" weight="duotone" style={{ filter: 'drop-shadow(0 0 10px rgba(50, 215, 75, 0.6))' }} />
            </div>
            <div className="text-5xl font-black text-white" style={{ textShadow: '0 0 20px rgba(50, 215, 75, 0.6)' }}>{rooms.length}</div>
          </div>
        </div>

        {/* Create Room Button */}
        {user?.can_create_rooms && (
          <div className="mb-8">
            <Dialog open={showCreateDialog} onOpenChange={setShowCreateDialog}>
              <DialogTrigger asChild>
                <Button data-testid="create-room-button" className="bg-[#007AFF] hover:bg-[#3395FF] text-white">
                  <Plus size={18} className="mr-2" weight="bold" />
                  Create Voice Room
                </Button>
              </DialogTrigger>
              <DialogContent className="bg-[#141414] border border-[#2A2A2A] text-white">
                <DialogHeader>
                  <DialogTitle className="text-2xl font-bold uppercase">Create Voice Room</DialogTitle>
                </DialogHeader>
                <div className="space-y-4 mt-4">
                  <div>
                    <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Room Name</Label>
                    <Input
                      data-testid="room-name-input"
                      value={newRoom.name}
                      onChange={(e) => setNewRoom({ ...newRoom, name: e.target.value })}
                      className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                      placeholder="Enter room name"
                    />
                  </div>
                  <div>
                    <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Max Users</Label>
                    <Input
                      data-testid="max-users-input"
                      type="number"
                      min="2"
                      max="20"
                      value={newRoom.max_users}
                      onChange={(e) => setNewRoom({ ...newRoom, max_users: parseInt(e.target.value) })}
                      className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                    />
                  </div>
                  <div className="flex items-center justify-between">
                    <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Private Room</Label>
                    <Switch
                      data-testid="private-room-toggle"
                      checked={newRoom.is_private}
                      onCheckedChange={(checked) => setNewRoom({ ...newRoom, is_private: checked })}
                      className="data-[state=checked]:bg-[#007AFF]"
                    />
                  </div>
                  <Button
                    data-testid="confirm-create-room"
                    onClick={handleCreateRoom}
                    className="w-full bg-[#007AFF] hover:bg-[#3395FF] text-white"
                  >
                    Create Room
                  </Button>
                </div>
              </DialogContent>
            </Dialog>
          </div>
        )}

        {!user?.can_create_rooms && (
          <div className="mb-8 bg-[#141414] border border-[#2A2A2A] p-4">
            <p className="text-[#8A8A8E] text-sm">
              <span className="text-[#FFD60A] font-bold">Note:</span> You don't have permission to create rooms. Contact an administrator to request access.
            </p>
          </div>
        )}

        {/* Available Rooms */}
        <div className="bg-[#141414] border border-[#2A2A2A] p-6">
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight uppercase text-white mb-4">Available Rooms</h2>
          {rooms.length === 0 ? (
            <div className="text-center py-12">
              <p className="text-[#8A8A8E]">No active rooms available</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {rooms.map((room) => (
                <div key={room.id} className="bg-gradient-to-br from-[#141414] to-[#1A1A1A] border-2 border-[#2A2A2A] p-4 hover:border-[#007AFF] transition-all duration-300 neon-border slide-up" data-testid={`room-card-${room.id}`} style={{ boxShadow: '0 4px 20px rgba(0, 0, 0, 0.5)' }}>
                  <div className="flex items-start justify-between mb-4">
                    <div className="flex-1">
                      <h3 className="text-xl font-black text-white mb-2 tracking-tight uppercase">{room.name}</h3>
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <Crown size={14} className="text-[#FFD60A]" weight="fill" />
                          <p className="text-xs text-[#8A8A8E]">{room.host_name}</p>
                        </div>
                        {room.co_host_name && (
                          <div className="flex items-center gap-2">
                            <ShieldStar size={14} className="text-[#007AFF]" weight="fill" />
                            <p className="text-xs text-[#8A8A8E]">{room.co_host_name}</p>
                          </div>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 bg-[#32D74B]/10 px-2 py-1 border border-[#32D74B]/30" style={{ boxShadow: '0 0 10px rgba(50, 215, 75, 0.2)' }}>
                      <div className="w-2 h-2 rounded-full bg-[#32D74B] pulse-animation"></div>
                      <span className="text-xs font-bold text-[#32D74B] uppercase">Live</span>
                    </div>
                  </div>
                  <div className="flex items-center justify-between mb-4 pb-4 border-b border-[#2A2A2A]">
                    <div className="flex items-center gap-2">
                      <Users size={16} className="text-[#8A8A8E]" weight="bold" />
                      <span className="text-sm text-white font-bold">
                        {room.active_users}/{room.max_users}
                      </span>
                    </div>
                    {room.is_private && (
                      <Badge className="bg-[#FFD60A]/20 text-[#FFD60A] rounded-sm text-xs border border-[#FFD60A]/30">Private</Badge>
                    )}
                  </div>
                  <Button
                    data-testid={`join-room-${room.id}`}
                    onClick={() => handleJoinRoom(room.id)}
                    className="w-full bg-gradient-to-r from-[#007AFF] to-[#0051D5] hover:from-[#3395FF] hover:to-[#007AFF] text-white font-bold uppercase tracking-wide"
                    style={{ boxShadow: '0 0 20px rgba(0, 122, 255, 0.4)' }}
                  >
                    Join Room
                  </Button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};