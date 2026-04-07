import React from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { House, Trophy, User, ShieldStar } from '@phosphor-icons/react';
import { useAuth } from '../contexts/AuthContext';

export const BottomNav = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuth();

  const navItems = [
    { path: '/', icon: House, label: 'Home' },
    { path: '/leaderboard', icon: Trophy, label: 'Leaderboard' },
    { path: '/profile', icon: User, label: 'Profile' },
  ];

  if (user?.role === 'super_admin') {
    navItems.splice(2, 0, { path: '/admin', icon: ShieldStar, label: 'Admin' });
  }

  return (
    <nav
      className="fixed bottom-0 left-0 right-0 z-50 bg-[#0A0A0A]/95 backdrop-blur-xl border-t border-[#2A2A2A]"
      data-testid="bottom-nav"
    >
      <div className="max-w-lg mx-auto flex items-center justify-around py-2">
        {navItems.map((item) => {
          const isActive = location.pathname === item.path;
          const Icon = item.icon;
          return (
            <button
              key={item.path}
              onClick={() => navigate(item.path)}
              className={`flex flex-col items-center gap-0.5 px-4 py-1.5 rounded-lg transition-all duration-200 ${
                isActive
                  ? 'text-[#007AFF]'
                  : 'text-[#8A8A8E] hover:text-white'
              }`}
              data-testid={`nav-${item.label.toLowerCase()}`}
            >
              <Icon
                size={24}
                weight={isActive ? 'fill' : 'regular'}
                style={isActive ? { filter: 'drop-shadow(0 0 8px rgba(0, 122, 255, 0.6))' } : {}}
              />
              <span className="text-[10px] font-bold uppercase tracking-wider">
                {item.label}
              </span>
            </button>
          );
        })}
      </div>
    </nav>
  );
};
