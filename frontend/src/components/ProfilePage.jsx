import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../contexts/AuthContext';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Avatar, AvatarFallback, AvatarImage } from './ui/avatar';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Textarea } from './ui/textarea';
import { toast } from 'sonner';
import { User, Coins, PencilSimple, Camera, SignOut, Gift, Copy, Users as UsersIcon, ArrowLeft } from '@phosphor-icons/react';
import { useNavigate } from 'react-router-dom';

const API_URL = process.env.REACT_APP_BACKEND_URL;

export const ProfilePage = () => {
  const { user, logout, checkAuth } = useAuth();
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [referralStats, setReferralStats] = useState(null);
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);
  const [editData, setEditData] = useState({ name: '', bio: '' });
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (user) {
      setProfile(user);
      setEditData({ name: user.name, bio: user.bio || '' });
      fetchReferralStats();
    }
  }, [user]);

  const fetchReferralStats = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/referrals/my-stats`, { withCredentials: true });
      setReferralStats(response.data);
    } catch (error) {
      console.error('Failed to fetch referral stats:', error);
    }
  };

  const handleFileSelect = (event) => {
    const file = event.target.files[0];
    if (file) {
      if (file.size > 5 * 1024 * 1024) {
        toast.error('Image size must be less than 5MB');
        return;
      }
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
    }
  };

  const handleUploadPicture = async () => {
    if (!selectedFile) return;

    setUploading(true);
    try {
      const formData = new FormData();
      formData.append('file', selectedFile);

      const response = await axios.post(`${API_URL}/api/profile/picture`, formData, {
        withCredentials: true,
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      toast.success('Profile picture updated!');
      setSelectedFile(null);
      setPreviewUrl(null);
      await checkAuth();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to upload picture');
    } finally {
      setUploading(false);
    }
  };

  const handleUpdateProfile = async () => {
    try {
      await axios.put(
        `${API_URL}/api/profile`,
        editData,
        { withCredentials: true }
      );
      toast.success('Profile updated successfully!');
      setIsEditDialogOpen(false);
      await checkAuth();
    } catch (error) {
      toast.error('Failed to update profile');
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const copyReferralCode = () => {
    if (referralStats?.referral_code) {
      navigator.clipboard.writeText(referralStats.referral_code);
      toast.success('Referral code copied to clipboard!');
    }
  };

  if (!profile) {
    return (
      <div className="min-h-screen bg-[#0A0A0A] flex items-center justify-center">
        <div className="text-white text-xl">Loading profile...</div>
      </div>
    );
  }

  const getAvatarColor = (name) => {
    const colors = ['#007AFF', '#32D74B', '#FFD60A', '#FF3B30', '#AF52DE', '#FF9500'];
    return colors[name.charCodeAt(0) % colors.length];
  };

  const avatarColor = getAvatarColor(profile.name);
  const profilePictureUrl = profile.profile_picture
    ? `${API_URL}${profile.profile_picture}`
    : null;

  return (
    <div className="min-h-screen bg-[#0A0A0A] p-6 pb-24" data-testid="profile-page">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-4">
            <Button
              onClick={() => navigate('/')}
              variant="ghost"
              className="text-[#8A8A8E] hover:text-white hover:bg-[#1A1A1A] p-2"
              data-testid="back-button"
            >
              <ArrowLeft size={24} weight="bold" />
            </Button>
            <h1 className="text-4xl sm:text-5xl font-black tracking-tighter uppercase text-white">
              Profile
            </h1>
          </div>
          <Button
            onClick={handleLogout}
            variant="outline"
            className="border-2 border-[#8A8A8E] text-white hover:bg-[#1A1A1A] hover:border-white"
            data-testid="logout-button"
          >
            <SignOut size={18} className="mr-2" weight="bold" />
            Logout
          </Button>
        </div>

        {/* Profile Card */}
        <div className="glass-effect border-2 border-[#007AFF]/30 p-8 mb-6 slide-up" style={{ boxShadow: '0 0 30px rgba(0, 122, 255, 0.2)' }}>
          <div className="flex flex-col md:flex-row gap-8">
            {/* Avatar Section */}
            <div className="flex flex-col items-center">
              <div className="relative group">
                <Avatar
                  className="w-40 h-40 border-4"
                  style={{ borderColor: avatarColor, boxShadow: `0 0 30px ${avatarColor}50` }}
                  data-testid="profile-avatar"
                >
                  {profilePictureUrl ? (
                    <AvatarImage src={profilePictureUrl} alt={profile.name} />
                  ) : (
                    <AvatarFallback
                      style={{ backgroundColor: avatarColor }}
                      className="text-white font-black text-6xl"
                    >
                      {profile.name[0].toUpperCase()}
                    </AvatarFallback>
                  )}
                </Avatar>

                {/* Camera Button */}
                <label
                  htmlFor="profile-picture-upload"
                  className="absolute bottom-2 right-2 w-12 h-12 rounded-full bg-[#007AFF] border-2 border-[#0A0A0A] flex items-center justify-center cursor-pointer hover:bg-[#3395FF] transition-colors duration-200"
                  style={{ boxShadow: '0 0 20px rgba(0, 122, 255, 0.6)' }}
                >
                  <Camera size={24} className="text-white" weight="bold" />
                  <input
                    id="profile-picture-upload"
                    type="file"
                    accept="image/*"
                    onChange={handleFileSelect}
                    className="hidden"
                    data-testid="file-upload-input"
                  />
                </label>
              </div>

              {/* Upload Preview */}
              {previewUrl && (
                <div className="mt-4 text-center">
                  <img src={previewUrl} alt="Preview" className="w-24 h-24 rounded-full mb-2" />
                  <Button
                    onClick={handleUploadPicture}
                    disabled={uploading}
                    className="bg-[#32D74B] hover:bg-[#30C248] text-white"
                    data-testid="upload-picture-button"
                  >
                    {uploading ? 'Uploading...' : 'Save Picture'}
                  </Button>
                </div>
              )}
            </div>

            {/* Profile Info */}
            <div className="flex-1">
              <div className="space-y-6">
                {/* Name & User ID */}
                <div>
                  <h2 className="text-3xl sm:text-4xl font-black text-white mb-2" data-testid="profile-name">
                    {profile.name}
                  </h2>
                  <div className="flex items-center gap-2">
                    <Badge
                      className="bg-[#007AFF]/20 text-[#007AFF] text-sm px-3 py-1 border border-[#007AFF]/30 rounded-sm"
                      data-testid="user-id-badge"
                    >
                      <User size={14} className="mr-1" weight="bold" />
                      {profile.user_id || 'USER00000'}
                    </Badge>
                    <Badge
                      className="bg-[#FFD60A]/20 text-[#FFD60A] text-sm px-3 py-1 border border-[#FFD60A]/30 rounded-sm"
                    >
                      {profile.role === 'super_admin' ? 'Super Admin' : profile.role === 'sub_admin' ? 'Sub Admin' : 'User'}
                    </Badge>
                  </div>
                </div>

                {/* Bio */}
                <div>
                  <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E] mb-2 block">
                    Bio
                  </Label>
                  <p className="text-white" data-testid="profile-bio">
                    {profile.bio || 'No bio added yet. Click edit to add one!'}
                  </p>
                </div>

                {/* Email */}
                <div>
                  <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E] mb-2 block">
                    Email
                  </Label>
                  <p className="text-white">{profile.email}</p>
                </div>

                {/* Coins */}
                <div className="bg-gradient-to-br from-[#141414] to-[#1A1A1A] border-2 border-[#FFD60A]/30 p-4 inline-block" style={{ boxShadow: '0 0 20px rgba(255, 214, 10, 0.2)' }}>
                  <div className="flex items-center gap-3">
                    <Coins size={32} className="text-[#FFD60A]" weight="duotone" style={{ filter: 'drop-shadow(0 0 10px rgba(255, 214, 10, 0.6))' }} />
                    <div>
                      <div className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Coins Balance</div>
                      <div className="text-3xl font-black text-white" style={{ textShadow: '0 0 20px rgba(255, 214, 10, 0.6)' }}>
                        {profile.coins || 0}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Edit Profile Button */}
                <Dialog open={isEditDialogOpen} onOpenChange={setIsEditDialogOpen}>
                  <DialogTrigger asChild>
                    <Button
                      className="bg-gradient-to-r from-[#007AFF] to-[#0051D5] hover:from-[#3395FF] hover:to-[#007AFF] text-white font-bold"
                      data-testid="edit-profile-button"
                    >
                      <PencilSimple size={18} className="mr-2" weight="bold" />
                      Edit Profile
                    </Button>
                  </DialogTrigger>
                  <DialogContent className="bg-[#141414] border border-[#2A2A2A] text-white">
                    <DialogHeader>
                      <DialogTitle className="text-2xl font-bold uppercase">Edit Profile</DialogTitle>
                    </DialogHeader>
                    <div className="space-y-4 mt-4">
                      <div>
                        <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Username</Label>
                        <Input
                          value={editData.name}
                          onChange={(e) => setEditData({ ...editData, name: e.target.value })}
                          className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                          data-testid="edit-name-input"
                        />
                      </div>
                      <div>
                        <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">Bio</Label>
                        <Textarea
                          value={editData.bio}
                          onChange={(e) => setEditData({ ...editData, bio: e.target.value })}
                          className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white"
                          rows={4}
                          maxLength={200}
                          data-testid="edit-bio-input"
                        />
                        <p className="text-xs text-[#8A8A8E] mt-1">{editData.bio.length}/200 characters</p>
                      </div>
                      <Button
                        onClick={handleUpdateProfile}
                        className="w-full bg-[#007AFF] hover:bg-[#3395FF] text-white font-bold"
                        data-testid="save-profile-button"
                      >
                        Save Changes
                      </Button>
                    </div>
                  </DialogContent>
                </Dialog>
              </div>
            </div>
          </div>
        </div>

        {/* Additional Info */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-[#141414] border border-[#2A2A2A] p-6">
            <h3 className="text-lg font-bold text-white mb-2">Account Status</h3>
            <div className="flex items-center gap-2">
              <div className="w-3 h-3 rounded-full bg-[#32D74B]" style={{ boxShadow: '0 0 10px #32D74B' }}></div>
              <span className="text-[#32D74B] font-bold">Active</span>
            </div>
          </div>

          <div className="bg-[#141414] border border-[#2A2A2A] p-6">
            <h3 className="text-lg font-bold text-white mb-2">Permissions</h3>
            <div className="space-y-1 text-sm">
              <div className="text-white">Can Create Rooms: <span className={profile.can_create_rooms ? 'text-[#32D74B]' : 'text-[#FF3B30]'}>{profile.can_create_rooms ? 'Yes' : 'No'}</span></div>
            </div>
          </div>
        </div>

        {/* Referral System */}
        {referralStats && (
          <div className="bg-gradient-to-br from-[#141414] to-[#1A1A1A] border-2 border-[#32D74B]/30 p-6 mt-6" style={{ boxShadow: '0 0 30px rgba(50, 215, 75, 0.2)' }}>
            <div className="flex items-center gap-3 mb-4">
              <Gift size={32} className="text-[#32D74B]" weight="duotone" style={{ filter: 'drop-shadow(0 0 10px rgba(50, 215, 75, 0.6))' }} />
              <h2 className="text-2xl font-bold text-white uppercase">Invite & Earn</h2>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {/* Referral Code */}
              <div>
                <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E] mb-2 block">
                  Your Referral Code
                </Label>
                <div className="flex items-center gap-2">
                  <div className="flex-1 bg-[#1A1A1A] border-2 border-[#32D74B] p-3 text-center">
                    <span className="text-2xl font-black text-[#32D74B] tracking-wider" data-testid="referral-code">
                      {referralStats.referral_code}
                    </span>
                  </div>
                  <Button
                    onClick={copyReferralCode}
                    className="bg-[#32D74B] hover:bg-[#30C248] text-white"
                    data-testid="copy-referral-button"
                  >
                    <Copy size={18} weight="bold" />
                  </Button>
                </div>
                <p className="text-xs text-[#8A8A8E] mt-2">
                  Share this code with friends. They get started, you get <span className="text-[#32D74B] font-bold">{referralStats.reward_per_referral} coins</span>!
                </p>
              </div>

              {/* Stats */}
              <div>
                <Label className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E] mb-2 block">
                  Referral Stats
                </Label>
                <div className="space-y-3">
                  <div className="flex items-center justify-between bg-[#1A1A1A] border border-[#2A2A2A] p-3">
                    <div className="flex items-center gap-2">
                      <UsersIcon size={20} className="text-[#32D74B]" weight="bold" />
                      <span className="text-sm text-white">Total Referrals</span>
                    </div>
                    <span className="text-xl font-black text-[#32D74B]" data-testid="total-referrals">
                      {referralStats.total_referrals}
                    </span>
                  </div>
                  <div className="flex items-center justify-between bg-[#1A1A1A] border border-[#2A2A2A] p-3">
                    <div className="flex items-center gap-2">
                      <Coins size={20} className="text-[#FFD60A]" weight="bold" />
                      <span className="text-sm text-white">Coins Earned</span>
                    </div>
                    <span className="text-xl font-black text-[#FFD60A]">
                      {referralStats.total_referrals * referralStats.reward_per_referral}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Referred Users List */}
            {referralStats.referrals && referralStats.referrals.length > 0 && (
              <div className="mt-6 pt-6 border-t border-[#2A2A2A]">
                <h3 className="text-sm font-bold text-white uppercase mb-3">Recent Referrals</h3>
                <div className="space-y-2">
                  {referralStats.referrals.slice(0, 5).map((ref, idx) => (
                    <div key={idx} className="flex items-center justify-between bg-[#1A1A1A] border border-[#2A2A2A] p-2 text-sm">
                      <span className="text-white">{ref.name}</span>
                      <span className="text-[#8A8A8E] text-xs">
                        {new Date(ref.joined_at).toLocaleDateString()}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};