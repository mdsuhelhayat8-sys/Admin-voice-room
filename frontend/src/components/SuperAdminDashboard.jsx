import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../contexts/AuthContext';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Switch } from './ui/switch';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from './ui/table';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';
import { Badge } from './ui/badge';
import { toast } from 'sonner';
import { Users, Radio, Coins, UserPlus, Prohibit, UserCheck, Crown, ShieldStar } from '@phosphor-icons/react';

const API_URL = process.env.REACT_APP_BACKEND_URL;

export const SuperAdminDashboard = () => {
  const { user } = useAuth();
  const [stats, setStats] = useState({ total_users: 0, active_rooms: 0, total_coins_distributed: 0 });
  const [users, setUsers] = useState([]);
  const [subAdmins, setSubAdmins] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [showSubAdminDialog, setShowSubAdminDialog] = useState(false);
  const [newSubAdmin, setNewSubAdmin] = useState({ email: '', password: '', name: '' });

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [statsRes, usersRes, subAdminsRes, roomsRes] = await Promise.all([
        axios.get(`${API_URL}/api/stats`, { withCredentials: true }),
        axios.get(`${API_URL}/api/users`, { withCredentials: true }),
        axios.get(`${API_URL}/api/sub-admins`, { withCredentials: true }),
        axios.get(`${API_URL}/api/rooms`, { withCredentials: true }),
      ]);
      setStats(statsRes.data);
      setUsers(usersRes.data);
      setSubAdmins(subAdminsRes.data);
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

  const handleToggleRoomPermission = async (userId, currentPermission) => {
    try {
      await axios.put(
        `${API_URL}/api/users/${userId}/room-permission?can_create=${!currentPermission}`,
        {},
        { withCredentials: true }
      );
      toast.success('Room permission updated');
      fetchData();
    } catch (error) {
      toast.error('Failed to update room permission');
    }
  };

  const handleUpdateCoins = async (userId, newCoins) => {
    try {
      await axios.put(`${API_URL}/api/users/${userId}/coins?coins=${newCoins}`, {}, { withCredentials: true });
      toast.success('Coins updated successfully');
      fetchData();
    } catch (error) {
      toast.error('Failed to update coins');
    }
  };

  const handleCreateSubAdmin = async () => {
    try {
      await axios.post(`${API_URL}/api/sub-admins`, newSubAdmin, { withCredentials: true });
      toast.success('Sub-admin created successfully');
      setShowSubAdminDialog(false);
      setNewSubAdmin({ email: '', password: '', name: '' });
      fetchData();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to create sub-admin');
    }
  };

  const handleDeleteSubAdmin = async (adminId) => {
    try {
      await axios.delete(`${API_URL}/api/sub-admins/${adminId}`, { withCredentials: true });
      toast.success('Sub-admin deleted successfully');
      fetchData();
    } catch (error) {
      toast.error('Failed to delete sub-admin');
    }
  };

  const handleForceCloseRoom = async (roomId) => {
    try {
      await axios.delete(`${API_URL}/api/rooms/${roomId}`, { withCredentials: true });
      toast.success('Room closed successfully');
      fetchData();
    } catch (error) {
      toast.error('Failed to close room');
    }
  };

  return (
    <div className="min-h-screen bg-[#0A0A0A] p-6" data-testid="super-admin-dashboard">
      <div className="max-w-7xl mx-auto">
        <div className="mb-8">
          <h1 className="text-4xl sm:text-5xl font-black tracking-tighter uppercase text-white" data-testid="dashboard-title">
            Super Admin
          </h1>
          <p className="text-[#8A8A8E] mt-2">Full platform control center</p>
        </div>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
          <div className="bg-gradient-to-br from-[#141414] to-[#1A1A1A] border-2 border-[#007AFF]/30 p-6 hover:border-[#007AFF] transition-all duration-300 slide-up" data-testid="stat-total-users" style={{ boxShadow: '0 0 30px rgba(0, 122, 255, 0.2)' }}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Total Users</span>
              <Users size={32} className="text-[#007AFF]" weight="duotone" style={{ filter: 'drop-shadow(0 0 10px rgba(0, 122, 255, 0.6))' }} />
            </div>
            <div className="text-5xl font-black text-white" style={{ textShadow: '0 0 20px rgba(0, 122, 255, 0.6)' }}>{stats.total_users}</div>
          </div>

          <div className="bg-gradient-to-br from-[#141414] to-[#1A1A1A] border-2 border-[#32D74B]/30 p-6 hover:border-[#32D74B] transition-all duration-300 slide-up" data-testid="stat-active-rooms" style={{ boxShadow: '0 0 30px rgba(50, 215, 75, 0.2)' }}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Active Rooms</span>
              <Radio size={32} className="text-[#32D74B]" weight="duotone" style={{ filter: 'drop-shadow(0 0 10px rgba(50, 215, 75, 0.6))' }} />
            </div>
            <div className="text-5xl font-black text-white" style={{ textShadow: '0 0 20px rgba(50, 215, 75, 0.6)' }}>{stats.active_rooms}</div>
          </div>

          <div className="bg-gradient-to-br from-[#141414] to-[#1A1A1A] border-2 border-[#FFD60A]/30 p-6 hover:border-[#FFD60A] transition-all duration-300 slide-up" data-testid="stat-total-coins" style={{ boxShadow: '0 0 30px rgba(255, 214, 10, 0.2)' }}>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Total Coins</span>
              <Coins size={32} className="text-[#FFD60A]" weight="duotone" style={{ filter: 'drop-shadow(0 0 10px rgba(255, 214, 10, 0.6))' }} />
            </div>
            <div className="text-5xl font-black text-white" style={{ textShadow: '0 0 20px rgba(255, 214, 10, 0.6)' }}>{stats.total_coins_distributed}</div>
          </div>
        </div>

        {/* Sub Admins Section */}
        <div className="bg-[#141414] border border-[#2A2A2A] p-6 mb-8">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight uppercase text-white">Sub Admins</h2>
            <Dialog open={showSubAdminDialog} onOpenChange={setShowSubAdminDialog}>
              <DialogTrigger asChild>
                <Button data-testid="create-subadmin-button" className="bg-[#007AFF] hover:bg-[#3395FF] text-white">
                  <UserPlus size={18} className="mr-2" weight="bold" />
                  Add Sub Admin
                </Button>
              </DialogTrigger>
              <DialogContent className="bg-[#141414] border border-[#2A2A2A] text-white">
                <DialogHeader>
                  <DialogTitle className="text-2xl font-bold uppercase">Create Sub Admin</DialogTitle>
                </DialogHeader>
                <div className="space-y-4 mt-4">
                  <div>
                    <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Name</Label>
                    <Input
                      data-testid="subadmin-name-input"
                      value={newSubAdmin.name}
                      onChange={(e) => setNewSubAdmin({ ...newSubAdmin, name: e.target.value })}
                      className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                    />
                  </div>
                  <div>
                    <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Email</Label>
                    <Input
                      data-testid="subadmin-email-input"
                      type="email"
                      value={newSubAdmin.email}
                      onChange={(e) => setNewSubAdmin({ ...newSubAdmin, email: e.target.value })}
                      className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                    />
                  </div>
                  <div>
                    <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Password</Label>
                    <Input
                      data-testid="subadmin-password-input"
                      type="password"
                      value={newSubAdmin.password}
                      onChange={(e) => setNewSubAdmin({ ...newSubAdmin, password: e.target.value })}
                      className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                    />
                  </div>
                  <Button
                    data-testid="confirm-create-subadmin"
                    onClick={handleCreateSubAdmin}
                    className="w-full bg-[#007AFF] hover:bg-[#3395FF] text-white"
                  >
                    Create Sub Admin
                  </Button>
                </div>
              </DialogContent>
            </Dialog>
          </div>

          <div className="border border-[#2A2A2A]">
            <Table>
              <TableHeader>
                <TableRow className="border-b border-[#2A2A2A] hover:bg-[#1A1A1A]">
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Name</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Email</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {subAdmins.map((admin) => (
                  <TableRow key={admin.id} className="border-b border-[#2A2A2A] hover:bg-[#1A1A1A]">
                    <TableCell className="text-white">{admin.name}</TableCell>
                    <TableCell className="text-[#8A8A8E]">{admin.email}</TableCell>
                    <TableCell className="text-right">
                      <Button
                        data-testid={`delete-subadmin-${admin.id}`}
                        onClick={() => handleDeleteSubAdmin(admin.id)}
                        variant="destructive"
                        size="sm"
                        className="bg-[#FF3B30] hover:bg-[#FF6259] text-white"
                      >
                        Remove
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </div>

        {/* Active Rooms */}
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
                <div className="flex items-center justify-between mt-4">
                  <span className="text-sm text-[#8A8A8E]">
                    {room.active_users}/{room.max_users} users
                  </span>
                  <Button
                    data-testid={`force-close-room-${room.id}`}
                    onClick={() => handleForceCloseRoom(room.id)}
                    variant="destructive"
                    size="sm"
                    className="bg-[#FF3B30] hover:bg-[#FF6259] text-white"
                  >
                    Force Close
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* User Management */}
        <div className="bg-[#141414] border border-[#2A2A2A] p-6">
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight uppercase text-white mb-4">User Management</h2>
          <div className="border border-[#2A2A2A] overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow className="border-b border-[#2A2A2A] hover:bg-[#1A1A1A]">
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Name</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Email</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Role</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Coins</TableHead>
                  <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Can Create Rooms</TableHead>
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
                    <TableCell className="text-white">
                      <input
                        data-testid={`coins-input-${usr.id}`}
                        type="number"
                        defaultValue={usr.coins}
                        onBlur={(e) => handleUpdateCoins(usr.id, parseInt(e.target.value))}
                        className="w-20 bg-[#1A1A1A] border border-[#2A2A2A] text-white px-2 py-1 text-sm"
                      />
                    </TableCell>
                    <TableCell>
                      <Switch
                        data-testid={`room-permission-toggle-${usr.id}`}
                        checked={usr.can_create_rooms}
                        onCheckedChange={() => handleToggleRoomPermission(usr.id, usr.can_create_rooms)}
                        className="data-[state=checked]:bg-[#007AFF]"
                      />
                    </TableCell>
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