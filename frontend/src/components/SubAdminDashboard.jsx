import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../contexts/AuthContext';
import { Button } from './ui/button';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from './ui/table';
import { Badge } from './ui/badge';
import { toast } from 'sonner';
import { Users, Radio, Prohibit, UserCheck } from '@phosphor-icons/react';

const API_URL = process.env.REACT_APP_BACKEND_URL;

export const SubAdminDashboard = () => {
  const { user } = useAuth();
  const [stats, setStats] = useState({ total_users: 0, active_rooms: 0 });
  const [users, setUsers] = useState([]);
  const [rooms, setRooms] = useState([]);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [statsRes, usersRes, roomsRes] = await Promise.all([
        axios.get(`${API_URL}/api/stats`, { withCredentials: true }),
        axios.get(`${API_URL}/api/users`, { withCredentials: true }),
        axios.get(`${API_URL}/api/rooms`, { withCredentials: true }),
      ]);
      setStats(statsRes.data);
      setUsers(usersRes.data);
      setRooms(roomsRes.data);
    } catch (error) {
      toast.error('Failed to fetch data');
    }
  };

  const handleBlockUser = async (userId, currentlyBlocked) => {
    try {
      const endpoint = currentlyBlocked ? 'unblock' : 'block';
      await axios.put(`${API_URL}/api/users/${userId}/${endpoint}`, {}, { withCredentials: true });
      toast.success(`User ${currentlyBlocked ? 'unblocked' : 'blocked'} successfully`);
      fetchData();
    } catch (error) {
      toast.error('Failed to update user status');
    }
  };

  return (
    <div className="min-h-screen bg-[#0A0A0A] p-6" data-testid="sub-admin-dashboard">
      <div className="max-w-7xl mx-auto">
        <div className="mb-8">
          <h1 className="text-4xl sm:text-5xl font-black tracking-tighter uppercase text-white" data-testid="dashboard-title">
            Sub Admin
          </h1>
          <p className="text-[#8A8A8E] mt-2">User monitoring and moderation</p>
        </div>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
          <div className="bg-[#141414] border border-[#2A2A2A] p-6 hover:border-[#007AFF] transition-colors duration-200" data-testid="stat-total-users">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Total Users</span>
              <Users size={24} className="text-[#007AFF]" weight="duotone" />
            </div>
            <div className="text-4xl font-black text-white">{stats.total_users}</div>
          </div>

          <div className="bg-[#141414] border border-[#2A2A2A] p-6 hover:border-[#32D74B] transition-colors duration-200" data-testid="stat-active-rooms">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Active Rooms</span>
              <Radio size={24} className="text-[#32D74B]" weight="duotone" />
            </div>
            <div className="text-4xl font-black text-white">{stats.active_rooms}</div>
          </div>
        </div>

        {/* Active Rooms (Read-only) */}
        <div className="bg-[#141414] border border-[#2A2A2A] p-6 mb-8">
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight uppercase text-white mb-4">Active Rooms</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {rooms.map((room) => (
              <div key={room.id} className="bg-[#1A1A1A] border border-[#2A2A2A] p-4" data-testid={`room-card-${room.id}`}>
                <div className="flex items-start justify-between mb-2">
                  <div>
                    <h3 className="text-lg font-bold text-white">{room.name}</h3>
                    <p className="text-xs text-[#8A8A8E]">Host: {room.host_name}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-2 h-2 rounded-full bg-[#32D74B] pulse-animation"></div>
                    <span className="text-xs font-bold text-[#32D74B] uppercase">Live</span>
                  </div>
                </div>
                <div className="mt-4">
                  <span className="text-sm text-[#8A8A8E]">
                    {room.active_users}/{room.max_users} users
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* User Management (Block/Unblock Only) */}
        <div className="bg-[#141414] border border-[#2A2A2A] p-6">
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight uppercase text-white mb-4">User Management</h2>
          <p className="text-[#8A8A8E] text-sm mb-4">You can block/unblock users but cannot modify coins or permissions</p>
          <div className="border border-[#2A2A2A] overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow className="border-b border-[#2A2A2A] hover:bg-[#1A1A1A]">
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Name</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Email</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Role</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Coins</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Status</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {users.map((usr) => (
                  <TableRow key={usr.id} className="border-b border-[#2A2A2A] hover:bg-[#1A1A1A]">
                    <TableCell className="text-white">{usr.name}</TableCell>
                    <TableCell className="text-[#8A8A8E]">{usr.email}</TableCell>
                    <TableCell>
                      <Badge className="bg-[#007AFF]/20 text-[#007AFF] hover:bg-[#007AFF]/30 rounded-sm">
                        {usr.role}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-white">{usr.coins}</TableCell>
                    <TableCell>
                      <Badge
                        className={`rounded-sm ${
                          usr.is_blocked
                            ? 'bg-[#FF3B30]/20 text-[#FF3B30] hover:bg-[#FF3B30]/30'
                            : 'bg-[#32D74B]/20 text-[#32D74B] hover:bg-[#32D74B]/30'
                        }`}
                      >
                        {usr.is_blocked ? 'Blocked' : 'Active'}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        data-testid={`block-user-${usr.id}`}
                        onClick={() => handleBlockUser(usr.id, usr.is_blocked)}
                        variant={usr.is_blocked ? 'default' : 'destructive'}
                        size="sm"
                        className={`${
                          usr.is_blocked
                            ? 'bg-[#32D74B] hover:bg-[#32D74B]/90 text-white'
                            : 'bg-[#FF3B30] hover:bg-[#FF6259] text-white'
                        }`}
                      >
                        {usr.is_blocked ? (
                          <>
                            <UserCheck size={16} className="mr-1" weight="bold" />
                            Unblock
                          </>
                        ) : (
                          <>
                            <Prohibit size={16} className="mr-1" weight="bold" />
                            Block
                          </>
                        )}
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </div>
      </div>
    </div>
  );
};