import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import AgoraRTC from 'agora-rtc-sdk-ng';
import { useAuth } from '../contexts/AuthContext';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Avatar, AvatarFallback } from './ui/avatar';
import { toast } from 'sonner';
import { Microphone, MicrophoneSlash, SignOut, UserMinus, Crown, ShieldStar, SpeakerHigh, SpeakerSlash, Phone, PhoneDisconnect } from '@phosphor-icons/react';

const API_URL = process.env.REACT_APP_BACKEND_URL;
const AGORA_APP_ID = process.env.REACT_APP_AGORA_APP_ID || 'demo_app_id';

const getAvatarColor = (name) => {
  const colors = ['#007AFF', '#32D74B', '#FFD60A', '#FF3B30', '#AF52DE', '#FF9500'];
  const index = name.charCodeAt(0) % colors.length;
  return colors[index];
};

export const VoiceRoom = () => {
  const { roomId } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [room, setRoom] = useState(null);
  const [participants, setParticipants] = useState([]);
  const [isMuted, setIsMuted] = useState(false);
  const [isJoined, setIsJoined] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const [speakingUsers, setSpeakingUsers] = useState(new Set());
  const agoraClientRef = useRef(null);
  const localAudioTrackRef = useRef(null);

  useEffect(() => {
    fetchRoomDetails();
    const interval = setInterval(fetchRoomDetails, 10000);
    return () => {
      clearInterval(interval);
      leaveRoom();
    };
  }, [roomId]);

  const fetchRoomDetails = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/rooms`, { withCredentials: true });
      const currentRoom = response.data.find((r) => r.id === roomId);
      if (!currentRoom) {
        toast.error('Room not found or has been closed');
        navigate('/');
        return;
      }
      setRoom(currentRoom);
    } catch (error) {
      console.error('Failed to fetch room details:', error);
    }
  };

  const joinVoiceChannel = async () => {
    if (isConnecting) return;
    setIsConnecting(true);
    
    try {
      await axios.post(`${API_URL}/api/rooms/${roomId}/join`, {}, { withCredentials: true });
      
      const userId = parseInt(user.id.substring(Math.max(0, user.id.length - 8)), 16) % 1000000;
      
      let token = null;
      try {
        const tokenResponse = await axios.post(
          `${API_URL}/api/agora/token`,
          {
            channel_name: room.channel_name,
            user_id: userId,
            role: 1,
          },
          { withCredentials: true }
        );
        token = tokenResponse.data.token;
      } catch (tokenError) {
        console.warn('Agora token generation failed, using demo mode:', tokenError);
        token = null;
      }

      const client = AgoraRTC.createClient({ mode: 'rtc', codec: 'vp8' });
      agoraClientRef.current = client;

      client.on('user-published', async (remoteUser, mediaType) => {
        try {
          await client.subscribe(remoteUser, mediaType);
          if (mediaType === 'audio') {
            remoteUser.audioTrack?.play();
            setParticipants((prev) => {
              const exists = prev.find((p) => p.uid === remoteUser.uid);
              if (!exists) {
                return [...prev, { uid: remoteUser.uid, name: `User ${remoteUser.uid}`, speaking: false }];
              }
              return prev;
            });
          }
        } catch (error) {
          console.error('Failed to subscribe to user:', error);
        }
      });

      client.on('user-unpublished', (remoteUser) => {
        setParticipants((prev) => prev.filter((p) => p.uid !== remoteUser.uid));
      });

      client.on('user-left', (remoteUser) => {
        setParticipants((prev) => prev.filter((p) => p.uid !== remoteUser.uid));
      });

      client.on('volume-indicator', (volumes) => {
        const speaking = new Set();
        volumes.forEach((volume) => {
          if (volume.level > 10) {
            speaking.add(volume.uid);
          }
        });
        setSpeakingUsers(speaking);
      });

      try {
        await client.join(AGORA_APP_ID, room.channel_name, token, userId);
      } catch (joinError) {
        console.error('Agora join failed:', joinError);
        toast.error('Voice service not configured. Demo mode active.');
        setIsJoined(true);
        setParticipants([{ uid: userId, name: user.name, speaking: false }]);
        setIsConnecting(false);
        return;
      }

      try {
        const audioTrack = await AgoraRTC.createMicrophoneAudioTrack();
        localAudioTrackRef.current = audioTrack;
        await client.publish([audioTrack]);
        client.enableAudioVolumeIndicator();
      } catch (audioError) {
        console.error('Microphone access failed:', audioError);
        toast.warning('Microphone access denied. You can listen but not speak.');
      }

      setIsJoined(true);
      setParticipants((prev) => [...prev, { uid: userId, name: user.name, speaking: false }]);
      toast.success('Joined voice channel');
    } catch (error) {
      console.error('Failed to join voice channel:', error);
      toast.error(error.response?.data?.detail || 'Failed to join voice channel');
    } finally {
      setIsConnecting(false);
    }
  };

  const leaveRoom = async () => {
    try {
      if (localAudioTrackRef.current) {
        localAudioTrackRef.current.close();
        localAudioTrackRef.current = null;
      }
      if (agoraClientRef.current) {
        await agoraClientRef.current.leave();
        agoraClientRef.current = null;
      }
      if (roomId) {
        await axios.post(`${API_URL}/api/rooms/${roomId}/leave`, {}, { withCredentials: true });
      }
    } catch (error) {
      console.error('Error leaving room:', error);
    }
  };

  const toggleMute = async () => {
    if (localAudioTrackRef.current) {
      await localAudioTrackRef.current.setEnabled(isMuted);
      setIsMuted(!isMuted);
      toast.info(isMuted ? '🎤 Microphone unmuted' : '🔇 Microphone muted');
    } else {
      toast.error('Microphone not available');
    }
  };

  const handleMuteUser = async (targetUserId) => {
    try {
      await axios.put(
        `${API_URL}/api/rooms/${roomId}/mute-user?target_user_id=${targetUserId}&mute=true`,
        {},
        { withCredentials: true }
      );
      toast.success('User muted');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to mute user');
    }
  };

  const handleKickUser = async (targetUserId) => {
    try {
      await axios.put(
        `${API_URL}/api/rooms/${roomId}/kick-user?target_user_id=${targetUserId}`,
        {},
        { withCredentials: true }
      );
      toast.success('User kicked from room');
      fetchRoomDetails();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to kick user');
    }
  };

  const handleAssignCoHost = async (targetUserId) => {
    try {
      await axios.put(
        `${API_URL}/api/rooms/${roomId}/assign-cohost?target_user_id=${targetUserId}`,
        {},
        { withCredentials: true }
      );
      toast.success('Co-host assigned successfully');
      fetchRoomDetails();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to assign co-host');
    }
  };

  const handleLeaveRoom = async () => {
    await leaveRoom();
    navigate('/');
  };

  const handleCloseRoom = async () => {
    try {
      await axios.delete(`${API_URL}/api/rooms/${roomId}`, { withCredentials: true });
      toast.success('Room closed successfully');
      navigate('/');
    } catch (error) {
      toast.error('Failed to close room');
    }
  };

  const isHost = room?.host_id === user?.id;
  const isCoHost = room?.co_host_id === user?.id;
  const canControl = isHost || isCoHost;
  const currentUserId = user ? parseInt(user.id.substring(Math.max(0, user.id.length - 8)), 16) % 1000000 : 0;

  if (!room) {
    return (
      <div className="min-h-screen bg-[#0A0A0A] flex items-center justify-center">
        <div className="text-white text-xl neon-text">Loading...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#0A0A0A] p-4 md:p-6" data-testid="voice-room">
      <div className="max-w-6xl mx-auto">
        {/* Room Header */}
        <div className="glass-effect border-2 border-[#007AFF]/30 p-6 mb-6 slide-up" style={{ boxShadow: '0 0 30px rgba(0, 122, 255, 0.2)' }}>
          <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 mb-6">
            <div className="flex-1">
              <h1 className="text-3xl sm:text-5xl font-black tracking-tighter uppercase text-white mb-3 neon-text" data-testid="room-title">
                {room.name}
              </h1>
              <div className="flex flex-wrap items-center gap-4">
                <div className="flex items-center gap-2 bg-[#1A1A1A] px-3 py-2 border border-[#FFD60A]/30" style={{ boxShadow: '0 0 10px rgba(255, 214, 10, 0.2)' }}>
                  <Crown size={20} className="text-[#FFD60A]" weight="fill" />
                  <span className="text-sm text-white font-bold">Host: {room.host_name}</span>
                </div>
                {room.co_host_name && (
                  <div className="flex items-center gap-2 bg-[#1A1A1A] px-3 py-2 border border-[#007AFF]/30" style={{ boxShadow: '0 0 10px rgba(0, 122, 255, 0.2)' }}>
                    <ShieldStar size={20} className="text-[#007AFF]" weight="fill" />
                    <span className="text-sm text-white font-bold">Co-Host: {room.co_host_name}</span>
                  </div>
                )}
                <div className="flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full bg-[#32D74B] pulse-animation" style={{ boxShadow: '0 0 10px #32D74B' }}></div>
                  <span className="text-sm font-bold text-[#32D74B] uppercase">Live</span>
                </div>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-3">
            {!isJoined ? (
              <Button
                data-testid="join-voice-button"
                onClick={joinVoiceChannel}
                disabled={isConnecting}
                className="bg-gradient-to-r from-[#32D74B] to-[#30C248] hover:from-[#30C248] hover:to-[#32D74B] text-white font-bold glow-pulse"
              >
                <Phone size={18} className="mr-2" weight="bold" />
                {isConnecting ? 'Connecting...' : 'Join Voice Channel'}
              </Button>
            ) : (
              <>
                <Button
                  data-testid="toggle-mute-button"
                  onClick={toggleMute}
                  className={`${
                    isMuted 
                      ? 'bg-gradient-to-r from-[#FF3B30] to-[#FF6259] hover:from-[#FF6259] hover:to-[#FF3B30]' 
                      : 'bg-gradient-to-r from-[#32D74B] to-[#30C248] hover:from-[#30C248] hover:to-[#32D74B]'
                  } text-white font-bold`}
                  style={{ boxShadow: isMuted ? '0 0 20px rgba(255, 59, 48, 0.5)' : '0 0 20px rgba(50, 215, 75, 0.5)' }}
                >
                  {isMuted ? (
                    <>
                      <MicrophoneSlash size={18} className="mr-2" weight="bold" />
                      Unmute
                    </>
                  ) : (
                    <>
                      <Microphone size={18} className="mr-2" weight="bold" />
                      Mute
                    </>
                  )}
                </Button>

                <Button
                  data-testid="leave-room-button"
                  onClick={handleLeaveRoom}
                  variant="outline"
                  className="border-2 border-[#8A8A8E] text-white hover:bg-[#1A1A1A] hover:border-white hover:text-white font-bold"
                >
                  <PhoneDisconnect size={18} className="mr-2" weight="bold" />
                  Leave
                </Button>
              </>
            )}

            {isHost && (
              <Button
                data-testid="close-room-button"
                onClick={handleCloseRoom}
                className="bg-gradient-to-r from-[#FF3B30] to-[#FF6259] hover:from-[#FF6259] hover:to-[#FF3B30] text-white font-bold"
                style={{ boxShadow: '0 0 20px rgba(255, 59, 48, 0.4)' }}
              >
                <SignOut size={18} className="mr-2" weight="bold" />
                Close Room
              </Button>
            )}
          </div>
        </div>

        {/* Participants Grid */}
        <div className="glass-effect border-2 border-[#2A2A2A] p-6 slide-up">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight uppercase text-white">Participants</h2>
            <Badge className="bg-[#007AFF]/20 text-[#007AFF] text-lg px-4 py-2 border border-[#007AFF]/30" style={{ boxShadow: '0 0 10px rgba(0, 122, 255, 0.3)' }}>
              {participants.length}
            </Badge>
          </div>
          
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {participants.map((participant) => {
              const isSpeaking = speakingUsers.has(participant.uid);
              const isCurrentUser = participant.uid === currentUserId;
              const avatarColor = getAvatarColor(participant.name);
              
              return (
                <div
                  key={participant.uid}
                  className={`bg-[#141414] border-2 ${
                    isSpeaking ? 'border-[#32D74B] speaking-indicator' : 'border-[#2A2A2A]'
                  } p-4 hover:border-[#007AFF] transition-all duration-200`}
                  style={isSpeaking ? { boxShadow: '0 0 20px rgba(50, 215, 75, 0.4)' } : {}}
                  data-testid={`participant-${participant.uid}`}
                >
                  <div className="flex items-start gap-3 mb-3">
                    <Avatar className="w-12 h-12 border-2" style={{ borderColor: avatarColor, boxShadow: `0 0 15px ${avatarColor}50` }}>
                      <AvatarFallback style={{ backgroundColor: avatarColor }} className="text-white font-bold text-lg">
                        {participant.name[0].toUpperCase()}
                      </AvatarFallback>
                    </Avatar>
                    <div className="flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-white font-bold">{participant.name}</span>
                        {isCurrentUser && (
                          <Badge className="bg-[#007AFF]/20 text-[#007AFF] text-xs px-2 py-0.5">You</Badge>
                        )}
                        {isSpeaking && (
                          <div className="flex items-center gap-1">
                            <SpeakerHigh size={14} className="text-[#32D74B]" weight="fill" />
                            <span className="text-xs text-[#32D74B] font-bold">Speaking</span>
                          </div>
                        )}
                      </div>
                      <span className="text-xs text-[#8A8A8E]">ID: {participant.uid}</span>
                    </div>
                  </div>

                  {canControl && !isCurrentUser && (
                    <div className="flex items-center gap-2 mt-3 pt-3 border-t border-[#2A2A2A]">
                      {isHost && !isCoHost && (
                        <Button
                          data-testid={`assign-cohost-${participant.uid}`}
                          onClick={() => handleAssignCoHost(participant.uid.toString())}
                          size="sm"
                          className="flex-1 bg-[#007AFF] hover:bg-[#3395FF] text-white text-xs"
                        >
                          <ShieldStar size={14} className="mr-1" weight="bold" />
                          Co-Host
                        </Button>
                      )}
                      <Button
                        data-testid={`mute-user-${participant.uid}`}
                        onClick={() => handleMuteUser(participant.uid.toString())}
                        size="sm"
                        className="bg-[#FFD60A] hover:bg-[#FFD60A]/90 text-black text-xs"
                      >
                        <SpeakerSlash size={14} weight="bold" />
                      </Button>
                      <Button
                        data-testid={`kick-user-${participant.uid}`}
                        onClick={() => handleKickUser(participant.uid.toString())}
                        size="sm"
                        className="bg-[#FF3B30] hover:bg-[#FF6259] text-white text-xs"
                      >
                        <UserMinus size={14} weight="bold" />
                      </Button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {participants.length === 0 && (
            <div className="text-center py-12">
              <p className="text-[#8A8A8E] text-lg">No participants yet. Join the voice channel to get started!</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};