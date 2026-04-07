import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Switch } from './ui/switch';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from './ui/table';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';
import { Badge } from './ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs';
import { Avatar, AvatarFallback, AvatarImage } from './ui/avatar';
import { toast } from 'sonner';
import {
  Users, Radio, Coins, UserPlus, Prohibit, UserCheck, Crown,
  ShieldStar, Trophy, Plus, Trash, ArrowUp, ArrowDown, Lightning
} from '@phosphor-icons/react';

const API_URL = process.env.REACT_APP_BACKEND_URL;

const getAvatarColor = (name) => {
  const colors = ['#007AFF', '#32D74B', '#FFD60A', '#FF3B30', '#AF52DE', '#FF9500'];
  return colors[name?.charCodeAt(0) % colors.length] || '#007AFF';
};

// ========== USERS TAB ==========
const UsersTab = ({ users, fetchData }) => {
  const handleBlockUser = async (userId, currentlyBlocked) => {
    try {
      const endpoint = currentlyBlocked ? 'unblock' : 'block';
      await axios.put(`${API_URL}/api/users/${userId}/${endpoint}`, {}, { withCredentials: true });
      toast.success(`User ${currentlyBlocked ? 'unblocked' : 'blocked'}`);
      fetchData();
    } catch { toast.error('Failed to update user'); }
  };

  const handleToggleRoomPermission = async (userId, current) => {
    try {
      await axios.put(`${API_URL}/api/users/${userId}/room-permission?can_create=${!current}`, {}, { withCredentials: true });
      toast.success('Room permission updated');
      fetchData();
    } catch { toast.error('Failed to update permission'); }
  };

  const handleUpdateCoins = async (userId, newCoins) => {
    try {
      await axios.put(`${API_URL}/api/users/${userId}/coins?coins=${newCoins}`, {}, { withCredentials: true });
      toast.success('Coins updated');
      fetchData();
    } catch { toast.error('Failed to update coins'); }
  };

  const handleDeleteUser = async (userId) => {
    if (!window.confirm('Delete this user permanently?')) return;
    try {
      await axios.delete(`${API_URL}/api/users/${userId}`, { withCredentials: true });
      toast.success('User deleted');
      fetchData();
    } catch { toast.error('Failed to delete user'); }
  };

  return (
    <div className="bg-[#141414] border border-[#2A2A2A] p-4 sm:p-6">
      <h2 className="text-lg sm:text-2xl font-bold tracking-tight uppercase text-white mb-4">User Management</h2>
      <div className="border border-[#2A2A2A] overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow className="border-b border-[#2A2A2A] hover:bg-[#1A1A1A]">
              <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">User</TableHead>
              <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Role</TableHead>
              <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Coins</TableHead>
              <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Room Access</TableHead>
              <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs">Status</TableHead>
              <TableHead className="text-[#8A8A8E] font-bold uppercase text-xs text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {users.map((usr) => (
              <TableRow key={usr.id} className="border-b border-[#2A2A2A] hover:bg-[#1A1A1A]">
                <TableCell>
                  <div className="flex items-center gap-2">
                    <Avatar className="w-8 h-8 border" style={{ borderColor: getAvatarColor(usr.name) }}>
                      <AvatarFallback style={{ backgroundColor: getAvatarColor(usr.name) }} className="text-white font-bold text-xs">
                        {usr.name[0].toUpperCase()}
                      </AvatarFallback>
                    </Avatar>
                    <div>
                      <div className="text-white text-sm font-bold">{usr.name}</div>
                      <div className="text-[#8A8A8E] text-xs">{usr.email}</div>
                    </div>
                  </div>
                </TableCell>
                <TableCell>
                  <Badge className="bg-[#007AFF]/20 text-[#007AFF] rounded-sm text-xs">{usr.role}</Badge>
                </TableCell>
                <TableCell>
                  <div className="flex items-center gap-1">
                    <input
                      data-testid={`coins-input-${usr.id}`}
                      type="number"
                      defaultValue={usr.coins}
                      onBlur={(e) => {
                        const val = parseInt(e.target.value);
                        if (val !== usr.coins) handleUpdateCoins(usr.id, val);
                      }}
                      className="w-20 bg-[#1A1A1A] border border-[#2A2A2A] text-white px-2 py-1 text-sm rounded"
                    />
                    <Coins size={14} className="text-[#FFD60A]" weight="bold" />
                  </div>
                </TableCell>
                <TableCell>
                  <Switch
                    data-testid={`room-permission-${usr.id}`}
                    checked={usr.can_create_rooms}
                    onCheckedChange={() => handleToggleRoomPermission(usr.id, usr.can_create_rooms)}
                    className="data-[state=checked]:bg-[#32D74B]"
                  />
                </TableCell>
                <TableCell>
                  <Badge className={`rounded-sm text-xs ${usr.is_blocked ? 'bg-[#FF3B30]/20 text-[#FF3B30]' : 'bg-[#32D74B]/20 text-[#32D74B]'}`}>
                    {usr.is_blocked ? 'Blocked' : 'Active'}
                  </Badge>
                </TableCell>
                <TableCell className="text-right">
                  <div className="flex items-center gap-2 justify-end">
                    <Button
                      data-testid={`block-user-${usr.id}`}
                      onClick={() => handleBlockUser(usr.id, usr.is_blocked)}
                      size="sm"
                      className={usr.is_blocked ? 'bg-[#32D74B] hover:bg-[#32D74B]/90 text-white h-8 px-2' : 'bg-[#FF3B30] hover:bg-[#FF6259] text-white h-8 px-2'}
                    >
                      {usr.is_blocked ? <UserCheck size={14} weight="bold" /> : <Prohibit size={14} weight="bold" />}
                    </Button>
                    <Button
                      data-testid={`delete-user-${usr.id}`}
                      onClick={() => handleDeleteUser(usr.id)}
                      size="sm"
                      className="bg-[#FF3B30]/20 hover:bg-[#FF3B30]/40 text-[#FF3B30] h-8 px-2"
                    >
                      <Trash size={14} weight="bold" />
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  );
};

// ========== ROOMS TAB ==========
const RoomsTab = ({ rooms, fetchData }) => {
  const navigate = useNavigate();
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [newRoom, setNewRoom] = useState({ name: '', is_private: false });

  const handleCreateRoom = async () => {
    try {
      const res = await axios.post(`${API_URL}/api/rooms`, newRoom, { withCredentials: true });
      toast.success('Room created!');
      setShowCreateDialog(false);
      setNewRoom({ name: '', is_private: false });
      navigate(`/room/${res.data.id}`);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to create room');
    }
  };

  const handleForceClose = async (roomId) => {
    try {
      await axios.delete(`${API_URL}/api/rooms/${roomId}`, { withCredentials: true });
      toast.success('Room closed');
      fetchData();
    } catch { toast.error('Failed to close room'); }
  };

  return (
    <div className="bg-[#141414] border border-[#2A2A2A] p-4 sm:p-6">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg sm:text-2xl font-bold tracking-tight uppercase text-white">Rooms</h2>
        <Dialog open={showCreateDialog} onOpenChange={setShowCreateDialog}>
          <DialogTrigger asChild>
            <Button data-testid="admin-create-room-button" className="bg-[#007AFF] hover:bg-[#3395FF] text-white">
              <Plus size={16} className="mr-1" weight="bold" /> Create Room
            </Button>
          </DialogTrigger>
          <DialogContent className="bg-[#141414] border border-[#2A2A2A] text-white">
            <DialogHeader>
              <DialogTitle className="text-xl font-bold uppercase">Create Voice Room</DialogTitle>
            </DialogHeader>
            <div className="space-y-4 mt-4">
              <div>
                <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Room Name</Label>
                <Input
                  data-testid="admin-room-name-input"
                  value={newRoom.name}
                  onChange={(e) => setNewRoom({ ...newRoom, name: e.target.value })}
                  className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                  placeholder="Enter room name"
                />
              </div>
              <div className="flex items-center justify-between">
                <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Private Room</Label>
                <Switch
                  checked={newRoom.is_private}
                  onCheckedChange={(checked) => setNewRoom({ ...newRoom, is_private: checked })}
                  className="data-[state=checked]:bg-[#007AFF]"
                />
              </div>
              <Button data-testid="admin-confirm-create-room" onClick={handleCreateRoom} className="w-full bg-[#007AFF] hover:bg-[#3395FF] text-white font-bold">
                Create Room
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {rooms.length === 0 ? (
        <div className="text-center py-12">
          <Radio size={48} className="text-[#8A8A8E] mx-auto mb-3" weight="duotone" />
          <p className="text-[#8A8A8E]">No active rooms</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {rooms.map((room) => (
            <div key={room.id} className="bg-[#1A1A1A] border border-[#2A2A2A] p-4 hover:border-[#007AFF] transition-colors" data-testid={`admin-room-${room.id}`}>
              <div className="flex items-start justify-between mb-3">
                <div>
                  <h3 className="text-base font-bold text-white">{room.name}</h3>
                  <div className="flex items-center gap-1 mt-1">
                    <Crown size={12} className="text-[#FFD60A]" weight="fill" />
                    <span className="text-xs text-[#8A8A8E]">{room.host_name}</span>
                  </div>
                </div>
                <div className="flex items-center gap-1 bg-[#32D74B]/10 px-2 py-0.5 border border-[#32D74B]/30">
                  <div className="w-1.5 h-1.5 rounded-full bg-[#32D74B] pulse-animation"></div>
                  <span className="text-[10px] font-bold text-[#32D74B]">LIVE</span>
                </div>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-[#8A8A8E]">{room.active_users}/{room.max_users} users</span>
                <Button
                  data-testid={`force-close-${room.id}`}
                  onClick={() => handleForceClose(room.id)}
                  size="sm"
                  className="bg-[#FF3B30] hover:bg-[#FF6259] text-white h-7 text-xs"
                >
                  Force Close
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

// ========== LEADERBOARD TAB ==========
const LeaderboardTab = ({ fetchData }) => {
  const [weeklyData, setWeeklyData] = useState([]);
  const [monthlyData, setMonthlyData] = useState([]);
  const [activePeriod, setActivePeriod] = useState('weekly');
  const [boostUserId, setBoostUserId] = useState('');
  const [boostAmount, setBoostAmount] = useState(100);
  const [boostReason, setBoostReason] = useState('Admin rank boost');
  const [showBoostDialog, setShowBoostDialog] = useState(false);
  const [loading, setLoading] = useState(true);

  const fetchLeaderboard = useCallback(async () => {
    try {
      const [w, m] = await Promise.all([
        axios.get(`${API_URL}/api/leaderboard/weekly`, { withCredentials: true }),
        axios.get(`${API_URL}/api/leaderboard/monthly`, { withCredentials: true }),
      ]);
      setWeeklyData(w.data.leaderboard || []);
      setMonthlyData(m.data.leaderboard || []);
    } catch { toast.error('Failed to fetch leaderboard'); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { fetchLeaderboard(); }, [fetchLeaderboard]);

  const handleDistributeRewards = async (period) => {
    if (!window.confirm(`Distribute ${period} rewards to top players?`)) return;
    try {
      const res = await axios.post(`${API_URL}/api/leaderboard/distribute-rewards?period=${period}`, {}, { withCredentials: true });
      toast.success(res.data.message);
      fetchLeaderboard();
      fetchData();
    } catch { toast.error('Failed to distribute rewards'); }
  };

  const handleResetLeaderboard = async (period) => {
    if (!window.confirm(`RESET ${period} leaderboard? This will delete all coin activity records for this period. This action cannot be undone!`)) return;
    try {
      const res = await axios.post(`${API_URL}/api/leaderboard/reset?period=${period}`, {}, { withCredentials: true });
      toast.success(res.data.message);
      fetchLeaderboard();
    } catch { toast.error('Failed to reset leaderboard'); }
  };

  const handleBoostUser = async () => {
    if (!boostUserId) return;
    try {
      await axios.post(`${API_URL}/api/leaderboard/boost-user`, {
        user_id: boostUserId,
        coins: boostAmount,
        reason: boostReason
      }, { withCredentials: true });
      toast.success(`User boosted by ${boostAmount} coins`);
      setShowBoostDialog(false);
      setBoostUserId('');
      setBoostAmount(100);
      fetchLeaderboard();
      fetchData();
    } catch (err) { toast.error(err.response?.data?.detail || 'Failed to boost user'); }
  };

  const openBoostForUser = (userId) => {
    setBoostUserId(userId);
    setShowBoostDialog(true);
  };

  const currentData = activePeriod === 'weekly' ? weeklyData : monthlyData;

  return (
    <div className="space-y-4">
      {/* Admin Controls Bar */}
      <div className="bg-[#141414] border border-[#2A2A2A] p-4 sm:p-6">
        <h2 className="text-lg sm:text-2xl font-bold tracking-tight uppercase text-white mb-4">Leaderboard Control</h2>
        <div className="flex flex-wrap gap-3">
          <Button
            data-testid="distribute-weekly-btn"
            onClick={() => handleDistributeRewards('weekly')}
            className="bg-[#32D74B] hover:bg-[#30C248] text-white font-bold"
          >
            <Coins size={16} className="mr-1" weight="bold" /> Distribute Weekly
          </Button>
          <Button
            data-testid="distribute-monthly-btn"
            onClick={() => handleDistributeRewards('monthly')}
            className="bg-[#AF52DE] hover:bg-[#9B38CC] text-white font-bold"
          >
            <Coins size={16} className="mr-1" weight="bold" /> Distribute Monthly
          </Button>
          <Dialog open={showBoostDialog} onOpenChange={setShowBoostDialog}>
            <DialogTrigger asChild>
              <Button data-testid="boost-user-btn" className="bg-[#FFD60A] hover:bg-[#E6C009] text-black font-bold">
                <Lightning size={16} className="mr-1" weight="fill" /> Boost User
              </Button>
            </DialogTrigger>
            <DialogContent className="bg-[#141414] border border-[#2A2A2A] text-white">
              <DialogHeader>
                <DialogTitle className="text-xl font-bold uppercase">Boost User Rank</DialogTitle>
              </DialogHeader>
              <div className="space-y-4 mt-4">
                <p className="text-sm text-[#8A8A8E]">Add coins to a user to boost their leaderboard position.</p>
                {boostUserId && (
                  <div className="bg-[#1A1A1A] border border-[#2A2A2A] p-3 rounded">
                    <span className="text-xs text-[#8A8A8E]">Selected User ID:</span>
                    <span className="text-sm text-white ml-2 font-mono">{boostUserId}</span>
                  </div>
                )}
                <div>
                  <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Coins to Add</Label>
                  <Input
                    data-testid="boost-coins-input"
                    type="number"
                    value={boostAmount}
                    onChange={(e) => setBoostAmount(parseInt(e.target.value) || 0)}
                    className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                  />
                  <p className="text-xs text-[#8A8A8E] mt-1">Use negative values to decrease rank</p>
                </div>
                <div>
                  <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Reason</Label>
                  <Input
                    data-testid="boost-reason-input"
                    value={boostReason}
                    onChange={(e) => setBoostReason(e.target.value)}
                    className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                  />
                </div>
                <Button data-testid="confirm-boost-btn" onClick={handleBoostUser} className="w-full bg-[#FFD60A] hover:bg-[#E6C009] text-black font-bold">
                  Boost User
                </Button>
              </div>
            </DialogContent>
          </Dialog>
          <Button
            data-testid="reset-weekly-btn"
            onClick={() => handleResetLeaderboard('weekly')}
            variant="outline"
            className="border-[#FF3B30] text-[#FF3B30] hover:bg-[#FF3B30] hover:text-white font-bold"
          >
            Reset Weekly
          </Button>
          <Button
            data-testid="reset-monthly-btn"
            onClick={() => handleResetLeaderboard('monthly')}
            variant="outline"
            className="border-[#FF3B30] text-[#FF3B30] hover:bg-[#FF3B30] hover:text-white font-bold"
          >
            Reset Monthly
          </Button>
        </div>
      </div>

      {/* Leaderboard View */}
      <div className="bg-[#141414] border border-[#2A2A2A] p-4 sm:p-6">
        <div className="flex items-center gap-3 mb-4">
          <Button
            onClick={() => setActivePeriod('weekly')}
            className={activePeriod === 'weekly' ? 'bg-[#007AFF] text-white' : 'bg-[#1A1A1A] text-[#8A8A8E] hover:text-white'}
            data-testid="admin-weekly-tab"
          >
            Weekly
          </Button>
          <Button
            onClick={() => setActivePeriod('monthly')}
            className={activePeriod === 'monthly' ? 'bg-[#007AFF] text-white' : 'bg-[#1A1A1A] text-[#8A8A8E] hover:text-white'}
            data-testid="admin-monthly-tab"
          >
            Monthly
          </Button>
        </div>

        {loading ? (
          <div className="text-center py-12"><span className="text-[#8A8A8E]">Loading...</span></div>
        ) : currentData.length === 0 ? (
          <div className="text-center py-12">
            <Trophy size={48} className="text-[#8A8A8E] mx-auto mb-3" weight="duotone" />
            <p className="text-[#8A8A8E]">No leaderboard data for this period</p>
          </div>
        ) : (
          <div className="space-y-2">
            {currentData.map((entry) => {
              const color = getAvatarColor(entry.name);
              const pic = entry.profile_picture ? `${API_URL}${entry.profile_picture}` : null;
              return (
                <div
                  key={entry.user_id}
                  className={`flex items-center gap-4 p-3 border transition-colors hover:border-[#007AFF] ${
                    entry.rank <= 3 ? 'border-[#FFD60A]/50 bg-[#FFD60A]/5' : 'border-[#2A2A2A] bg-[#1A1A1A]'
                  }`}
                  data-testid={`admin-lb-entry-${entry.rank}`}
                >
                  <div className="w-8 text-center">
                    <span className={`text-lg font-black ${entry.rank <= 3 ? 'text-[#FFD60A]' : 'text-white'}`}>
                      #{entry.rank}
                    </span>
                  </div>
                  <Avatar className="w-10 h-10 border" style={{ borderColor: color }}>
                    {pic ? <AvatarImage src={pic} /> : (
                      <AvatarFallback style={{ backgroundColor: color }} className="text-white font-bold text-sm">
                        {entry.name[0].toUpperCase()}
                      </AvatarFallback>
                    )}
                  </Avatar>
                  <div className="flex-1 min-w-0">
                    <div className="text-white font-bold text-sm truncate">{entry.name}</div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-[#FFD60A]">{entry.coins_earned} coins</span>
                      {entry.reward > 0 && <span className="text-xs text-[#32D74B]">+{entry.reward} reward</span>}
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    <Button
                      onClick={() => openBoostForUser(entry.user_id)}
                      size="sm"
                      className="bg-[#007AFF]/20 hover:bg-[#007AFF]/40 text-[#007AFF] h-8 px-2"
                      data-testid={`boost-entry-${entry.rank}`}
                      title="Boost this user"
                    >
                      <ArrowUp size={14} weight="bold" />
                    </Button>
                    <Button
                      onClick={() => { setBoostUserId(entry.user_id); setBoostAmount(-100); setShowBoostDialog(true); }}
                      size="sm"
                      className="bg-[#FF3B30]/20 hover:bg-[#FF3B30]/40 text-[#FF3B30] h-8 px-2"
                      data-testid={`demote-entry-${entry.rank}`}
                      title="Demote this user"
                    >
                      <ArrowDown size={14} weight="bold" />
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

// ========== SUB ADMINS TAB ==========
const SubAdminsTab = ({ subAdmins, fetchData }) => {
  const [showDialog, setShowDialog] = useState(false);
  const [newAdmin, setNewAdmin] = useState({ email: '', password: '', name: '' });

  const handleCreate = async () => {
    try {
      await axios.post(`${API_URL}/api/sub-admins`, newAdmin, { withCredentials: true });
      toast.success('Sub-admin created');
      setShowDialog(false);
      setNewAdmin({ email: '', password: '', name: '' });
      fetchData();
    } catch (err) { toast.error(err.response?.data?.detail || 'Failed to create'); }
  };

  const handleDelete = async (id) => {
    try {
      await axios.delete(`${API_URL}/api/sub-admins/${id}`, { withCredentials: true });
      toast.success('Sub-admin removed');
      fetchData();
    } catch { toast.error('Failed to remove'); }
  };

  return (
    <div className="bg-[#141414] border border-[#2A2A2A] p-4 sm:p-6">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg sm:text-2xl font-bold tracking-tight uppercase text-white">Sub Admins</h2>
        <Dialog open={showDialog} onOpenChange={setShowDialog}>
          <DialogTrigger asChild>
            <Button data-testid="create-subadmin-button" className="bg-[#007AFF] hover:bg-[#3395FF] text-white">
              <UserPlus size={16} className="mr-1" weight="bold" /> Add
            </Button>
          </DialogTrigger>
          <DialogContent className="bg-[#141414] border border-[#2A2A2A] text-white">
            <DialogHeader>
              <DialogTitle className="text-xl font-bold uppercase">Create Sub Admin</DialogTitle>
            </DialogHeader>
            <div className="space-y-4 mt-4">
              <div>
                <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Name</Label>
                <Input data-testid="subadmin-name-input" value={newAdmin.name} onChange={(e) => setNewAdmin({ ...newAdmin, name: e.target.value })} className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white" />
              </div>
              <div>
                <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Email</Label>
                <Input data-testid="subadmin-email-input" type="email" value={newAdmin.email} onChange={(e) => setNewAdmin({ ...newAdmin, email: e.target.value })} className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white" />
              </div>
              <div>
                <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Password</Label>
                <Input data-testid="subadmin-password-input" type="password" value={newAdmin.password} onChange={(e) => setNewAdmin({ ...newAdmin, password: e.target.value })} className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white" />
              </div>
              <Button data-testid="confirm-create-subadmin" onClick={handleCreate} className="w-full bg-[#007AFF] hover:bg-[#3395FF] text-white font-bold">
                Create Sub Admin
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {subAdmins.length === 0 ? (
        <p className="text-[#8A8A8E] text-center py-8">No sub-admins created yet</p>
      ) : (
        <div className="border border-[#2A2A2A]">
          <Table>
            <TableHeader>
              <TableRow className="border-b border-[#2A2A2A]">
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
                    <Button data-testid={`delete-subadmin-${admin.id}`} onClick={() => handleDelete(admin.id)} size="sm" className="bg-[#FF3B30] hover:bg-[#FF6259] text-white h-7 text-xs">
                      Remove
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
};

// ========== MAIN DASHBOARD ==========
export const SuperAdminDashboard = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [stats, setStats] = useState({ total_users: 0, active_rooms: 0, total_coins_distributed: 0 });
  const [users, setUsers] = useState([]);
  const [subAdmins, setSubAdmins] = useState([]);
  const [rooms, setRooms] = useState([]);

  const fetchData = useCallback(async () => {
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
    } catch { toast.error('Failed to fetch data'); }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  return (
    <div className="min-h-screen bg-[#0A0A0A] pb-20" data-testid="super-admin-dashboard">
      <div className="max-w-7xl mx-auto p-4 sm:p-6">
        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-3xl sm:text-4xl font-black tracking-tighter uppercase text-white" data-testid="dashboard-title">
              Super Admin
            </h1>
            <p className="text-[#8A8A8E] text-sm mt-1">Full platform control</p>
          </div>
          <div className="flex items-center gap-2">
            <Badge className="bg-[#FF3B30]/20 text-[#FF3B30] border border-[#FF3B30]/30 px-3 py-1">
              <Crown size={14} className="mr-1" weight="fill" /> SUPER ADMIN
            </Badge>
          </div>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-3 gap-3 mb-6">
          <div className="bg-[#141414] border border-[#007AFF]/30 p-4 hover:border-[#007AFF] transition-colors" data-testid="stat-total-users">
            <Users size={24} className="text-[#007AFF] mb-2" weight="duotone" />
            <div className="text-3xl font-black text-white">{stats.total_users}</div>
            <div className="text-[10px] font-bold tracking-[0.15em] uppercase text-[#8A8A8E]">Users</div>
          </div>
          <div className="bg-[#141414] border border-[#32D74B]/30 p-4 hover:border-[#32D74B] transition-colors" data-testid="stat-active-rooms">
            <Radio size={24} className="text-[#32D74B] mb-2" weight="duotone" />
            <div className="text-3xl font-black text-white">{stats.active_rooms}</div>
            <div className="text-[10px] font-bold tracking-[0.15em] uppercase text-[#8A8A8E]">Rooms</div>
          </div>
          <div className="bg-[#141414] border border-[#FFD60A]/30 p-4 hover:border-[#FFD60A] transition-colors" data-testid="stat-total-coins">
            <Coins size={24} className="text-[#FFD60A] mb-2" weight="duotone" />
            <div className="text-3xl font-black text-white">{stats.total_coins_distributed}</div>
            <div className="text-[10px] font-bold tracking-[0.15em] uppercase text-[#8A8A8E]">Coins</div>
          </div>
        </div>

        {/* Tabs */}
        <Tabs defaultValue="users" className="w-full">
          <TabsList className="grid w-full grid-cols-4 mb-6 bg-[#141414] border border-[#2A2A2A] p-1 h-auto">
            <TabsTrigger value="users" className="data-[state=active]:bg-[#007AFF] data-[state=active]:text-white text-[#8A8A8E] font-bold text-xs sm:text-sm py-2" data-testid="tab-users">
              <Users size={16} className="mr-1" weight="bold" /> Users
            </TabsTrigger>
            <TabsTrigger value="rooms" className="data-[state=active]:bg-[#007AFF] data-[state=active]:text-white text-[#8A8A8E] font-bold text-xs sm:text-sm py-2" data-testid="tab-rooms">
              <Radio size={16} className="mr-1" weight="bold" /> Rooms
            </TabsTrigger>
            <TabsTrigger value="leaderboard" className="data-[state=active]:bg-[#007AFF] data-[state=active]:text-white text-[#8A8A8E] font-bold text-xs sm:text-sm py-2" data-testid="tab-leaderboard">
              <Trophy size={16} className="mr-1" weight="bold" /> Leaderboard
            </TabsTrigger>
            <TabsTrigger value="subadmins" className="data-[state=active]:bg-[#007AFF] data-[state=active]:text-white text-[#8A8A8E] font-bold text-xs sm:text-sm py-2" data-testid="tab-subadmins">
              <ShieldStar size={16} className="mr-1" weight="bold" /> Sub Admins
            </TabsTrigger>
          </TabsList>

          <TabsContent value="users">
            <UsersTab users={users} fetchData={fetchData} />
          </TabsContent>
          <TabsContent value="rooms">
            <RoomsTab rooms={rooms} fetchData={fetchData} />
          </TabsContent>
          <TabsContent value="leaderboard">
            <LeaderboardTab fetchData={fetchData} />
          </TabsContent>
          <TabsContent value="subadmins">
            <SubAdminsTab subAdmins={subAdmins} fetchData={fetchData} />
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
};
