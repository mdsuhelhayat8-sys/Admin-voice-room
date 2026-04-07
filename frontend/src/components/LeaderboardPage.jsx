import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useNavigate } from 'react-router-dom';
import { Avatar, AvatarFallback, AvatarImage } from './ui/avatar';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs';
import { Trophy, Medal, Coins, ArrowLeft } from '@phosphor-icons/react';

const API_URL = process.env.REACT_APP_BACKEND_URL;

const getAvatarColor = (name) => {
  const colors = ['#007AFF', '#32D74B', '#FFD60A', '#FF3B30', '#AF52DE', '#FF9500'];
  return colors[name?.charCodeAt(0) % colors.length] || '#007AFF';
};

const getRankIcon = (rank) => {
  switch (rank) {
    case 1:
      return <Trophy size={32} className="text-[#FFD60A]" weight="fill" style={{ filter: 'drop-shadow(0 0 10px rgba(255, 214, 10, 0.8))' }} />;
    case 2:
      return <Medal size={32} className="text-[#8A8A8E]" weight="fill" style={{ filter: 'drop-shadow(0 0 10px rgba(138, 138, 142, 0.6))' }} />;
    case 3:
      return <Medal size={32} className="text-[#FF9500]" weight="fill" style={{ filter: 'drop-shadow(0 0 10px rgba(255, 149, 0, 0.6))' }} />;
    default:
      return <span className="text-2xl font-black text-white">#{rank}</span>;
  }
};

export const LeaderboardPage = () => {
  const navigate = useNavigate();
  const [weeklyLeaderboard, setWeeklyLeaderboard] = useState([]);
  const [monthlyLeaderboard, setMonthlyLeaderboard] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchLeaderboards();
    const interval = setInterval(fetchLeaderboards, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, []);

  const fetchLeaderboards = async () => {
    try {
      const [weeklyRes, monthlyRes] = await Promise.all([
        axios.get(`${API_URL}/api/leaderboard/weekly`),
        axios.get(`${API_URL}/api/leaderboard/monthly`)
      ]);
      setWeeklyLeaderboard(weeklyRes.data.leaderboard || []);
      setMonthlyLeaderboard(monthlyRes.data.leaderboard || []);
    } catch (error) {
      console.error('Failed to fetch leaderboards:', error);
    } finally {
      setLoading(false);
    }
  };

  const renderLeaderboard = (data, period) => {
    if (loading) {
      return (
        <div className="text-center py-12">
          <div className="text-white text-xl">Loading leaderboard...</div>
        </div>
      );
    }

    if (data.length === 0) {
      return (
        <div className="text-center py-12">
          <Trophy size={64} className="text-[#8A8A8E] mx-auto mb-4" weight="duotone" />
          <p className="text-[#8A8A8E] text-lg">No data yet. Start earning coins to appear here!</p>
        </div>
      );
    }

    return (
      <div className="space-y-4">
        {data.map((entry, index) => {
          const avatarColor = getAvatarColor(entry.name);
          const isTopThree = entry.rank <= 3;
          const profilePicture = entry.profile_picture ? `${API_URL}${entry.profile_picture}` : null;

          return (
            <div
              key={entry.user_id}
              className={`bg-gradient-to-br from-[#141414] to-[#1A1A1A] border-2 p-4 slide-up hover:scale-[1.02] transition-all duration-300 ${
                isTopThree ? 'border-[#FFD60A]' : 'border-[#2A2A2A]'
              }`}
              style={{
                boxShadow: isTopThree ? '0 0 30px rgba(255, 214, 10, 0.3)' : 'none',
                animationDelay: `${index * 50}ms`
              }}
              data-testid={`leaderboard-entry-${entry.rank}`}
            >
              <div className="flex items-center gap-4">
                {/* Rank */}
                <div className="w-16 flex justify-center">
                  {getRankIcon(entry.rank)}
                </div>

                {/* Avatar */}
                <Avatar
                  className="w-16 h-16 border-2"
                  style={{
                    borderColor: avatarColor,
                    boxShadow: isTopThree ? `0 0 20px ${avatarColor}80` : `0 0 10px ${avatarColor}40`
                  }}
                >
                  {profilePicture ? (
                    <AvatarImage src={profilePicture} alt={entry.name} />
                  ) : (
                    <AvatarFallback
                      style={{ backgroundColor: avatarColor }}
                      className="text-white font-black text-2xl"
                    >
                      {entry.name[0].toUpperCase()}
                    </AvatarFallback>
                  )}
                </Avatar>

                {/* User Info */}
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <h3 className="text-xl font-bold text-white">{entry.name}</h3>
                    {isTopThree && (
                      <Badge className="bg-[#FFD60A]/20 text-[#FFD60A] text-xs px-2 py-0.5">
                        Top {entry.rank}
                      </Badge>
                    )}
                  </div>
                  <div className="flex items-center gap-4">
                    <div className="flex items-center gap-1">
                      <Coins size={16} className="text-[#FFD60A]" weight="bold" />
                      <span className="text-sm text-[#8A8A8E]">
                        <span className="text-white font-bold">{entry.coins_earned}</span> earned
                      </span>
                    </div>
                    {entry.reward > 0 && (
                      <div className="flex items-center gap-1">
                        <Trophy size={16} className="text-[#32D74B]" weight="bold" />
                        <span className="text-sm text-[#32D74B] font-bold">
                          +{entry.reward} reward
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Rank Number (for mobile) */}
                <div className="md:hidden">
                  <span className="text-3xl font-black text-white">#{entry.rank}</span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-[#0A0A0A] p-6 pb-24" data-testid="leaderboard-page">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <div className="mb-8 text-center">
          <div className="flex justify-start mb-4">
            <Button
              onClick={() => navigate('/')}
              variant="ghost"
              className="text-[#8A8A8E] hover:text-white hover:bg-[#1A1A1A] p-2"
              data-testid="back-button"
            >
              <ArrowLeft size={24} weight="bold" />
            </Button>
          </div>
          <Trophy size={64} className="text-[#FFD60A] mx-auto mb-4" weight="duotone" style={{ filter: 'drop-shadow(0 0 20px rgba(255, 214, 10, 0.6))' }} />
          <h1 className="text-4xl sm:text-5xl font-black tracking-tighter uppercase text-white mb-2 neon-text">
            Leaderboard
          </h1>
          <p className="text-[#8A8A8E]">Compete for the top spot and win rewards!</p>
        </div>

        {/* Tabs */}
        <Tabs defaultValue="weekly" className="w-full">
          <TabsList className="grid w-full grid-cols-2 mb-8 bg-[#141414] border-2 border-[#2A2A2A] p-1">
            <TabsTrigger
              value="weekly"
              className="data-[state=active]:bg-[#007AFF] data-[state=active]:text-white text-[#8A8A8E] font-bold uppercase transition-all duration-200"
              data-testid="weekly-tab"
            >
              Weekly
            </TabsTrigger>
            <TabsTrigger
              value="monthly"
              className="data-[state=active]:bg-[#007AFF] data-[state=active]:text-white text-[#8A8A8E] font-bold uppercase transition-all duration-200"
              data-testid="monthly-tab"
            >
              Monthly
            </TabsTrigger>
          </TabsList>

          {/* Weekly Leaderboard */}
          <TabsContent value="weekly">
            <div className="bg-[#141414] border-2 border-[#2A2A2A] p-6 mb-6">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-2xl font-bold text-white uppercase">Weekly Top 10</h2>
                <Badge className="bg-[#32D74B]/20 text-[#32D74B] px-3 py-1">
                  Last 7 Days
                </Badge>
              </div>
              <div className="mb-4 p-4 bg-[#1A1A1A] border border-[#2A2A2A]">
                <h3 className="text-sm font-bold text-white uppercase mb-2">Rewards</h3>
                <div className="space-y-1 text-sm text-[#8A8A8E]">
                  <div>🥇 Rank 1 → <span className="text-[#FFD60A] font-bold">400 coins</span></div>
                  <div>🥈 Rank 2 → <span className="text-[#8A8A8E] font-bold">300 coins</span></div>
                  <div>🥉 Rank 3 → <span className="text-[#FF9500] font-bold">200 coins</span></div>
                </div>
              </div>
              {renderLeaderboard(weeklyLeaderboard, 'weekly')}
            </div>
          </TabsContent>

          {/* Monthly Leaderboard */}
          <TabsContent value="monthly">
            <div className="bg-[#141414] border-2 border-[#2A2A2A] p-6 mb-6">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-2xl font-bold text-white uppercase">Monthly Top 10</h2>
                <Badge className="bg-[#AF52DE]/20 text-[#AF52DE] px-3 py-1">
                  Last 30 Days
                </Badge>
              </div>
              <div className="mb-4 p-4 bg-[#1A1A1A] border border-[#2A2A2A]">
                <h3 className="text-sm font-bold text-white uppercase mb-2">Rewards</h3>
                <div className="space-y-1 text-sm text-[#8A8A8E]">
                  <div>🥇 Rank 1 → <span className="text-[#FFD60A] font-bold">4000 coins</span></div>
                  <div>🥈 Rank 2 → <span className="text-[#8A8A8E] font-bold">3000 coins</span></div>
                  <div>🥉 Rank 3 → <span className="text-[#FF9500] font-bold">2000 coins</span></div>
                </div>
              </div>
              {renderLeaderboard(monthlyLeaderboard, 'monthly')}
            </div>
          </TabsContent>
        </Tabs>

        {/* Info */}
        <div className="bg-[#141414] border border-[#2A2A2A] p-4 text-center">
          <p className="text-xs text-[#8A8A8E]">
            Leaderboards are updated in real-time. Rewards are distributed by admins.
          </p>
        </div>
      </div>
    </div>
  );
};
