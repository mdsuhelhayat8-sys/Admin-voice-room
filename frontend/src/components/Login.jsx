import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { toast } from 'sonner';
import { Eye, EyeOff } from 'lucide-react';

export const Login = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isRegistering, setIsRegistering] = useState(false);
  const [name, setName] = useState('');
  const [referralCode, setReferralCode] = useState('');
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      if (isRegistering) {
        await register(email, password, name, referralCode);
        toast.success('Account created successfully!');
      } else {
        await login(email, password);
        toast.success('Login successful!');
      }
      navigate('/');
    } catch (error) {
      const errorMsg = error.response?.data?.detail || error.message || 'Authentication failed';
      toast.error(typeof errorMsg === 'string' ? errorMsg : JSON.stringify(errorMsg));
    }
  };

  return (
    <div className="min-h-screen bg-[#0A0A0A] flex items-center justify-center p-4">
      <div
        className="absolute inset-0 opacity-20"
        style={{
          backgroundImage: `url('https://images.unsplash.com/photo-1762278805645-cdcbd21c0e7f?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAzMzl8MHwxfHNlYXJjaHwxfHxhYnN0cmFjdCUyMGRhcmslMjB3YXZlcyUyMGJhY2tncm91bmR8ZW58MHx8fHwxNzc1NTQzOTQ0fDA&ixlib=rb-4.1.0&q=85')`,
          backgroundSize: 'cover',
          backgroundPosition: 'center',
        }}
      />
      <div className="relative w-full max-w-md">
        <div className="bg-[#141414] border border-[#2A2A2A] p-8">
          <h1 className="text-4xl font-black uppercase tracking-tighter text-white mb-2" data-testid="login-title">
            {isRegistering ? 'Create Account' : 'Sign In'}
          </h1>
          <p className="text-[#8A8A8E] text-sm mb-8">Gaming Platform Control Center</p>

          <form onSubmit={handleSubmit} className="space-y-6">
            {isRegistering && (
              <div>
                <Label htmlFor="name" className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">
                  Full Name
                </Label>
                <Input
                  id="name"
                  data-testid="name-input"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white focus:border-[#007AFF] transition-colors duration-200"
                  required={isRegistering}
                />
              </div>
            )}

            {isRegistering && (
              <div>
                <Label htmlFor="referral" className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">
                  Referral Code (Optional)
                </Label>
                <Input
                  id="referral"
                  data-testid="referral-input"
                  type="text"
                  value={referralCode}
                  onChange={(e) => setReferralCode(e.target.value.toUpperCase())}
                  className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white focus:border-[#007AFF] transition-colors duration-200"
                  placeholder="Enter referral code"
                />
                <p className="text-xs text-[#8A8A8E] mt-1">Get bonus coins with a referral code!</p>
              </div>
            )}

            <div>
              <Label htmlFor="email" className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">
                Email Address
              </Label>
              <Input
                id="email"
                data-testid="email-input"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-2 bg-[#1A1A1A] border-[#2A2A2A] text-white focus:border-[#007AFF] transition-colors duration-200"
                required
              />
            </div>

            <div>
              <Label htmlFor="password" className="text-xs font-bold tracking-[0.2em] uppercase text-[#8A8A8E]">
                Password
              </Label>
              <div className="relative mt-2">
                <Input
                  id="password"
                  data-testid="password-input"
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="bg-[#1A1A1A] border-[#2A2A2A] text-white focus:border-[#007AFF] transition-colors duration-200 pr-12"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-[#8A8A8E] hover:text-white transition-colors duration-200"
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              data-testid="submit-button"
              className="w-full bg-[#007AFF] hover:bg-[#3395FF] text-white font-bold uppercase tracking-wider transition-colors duration-200"
            >
              {isRegistering ? 'Create Account' : 'Sign In'}
            </Button>
          </form>

          <div className="mt-6 text-center">
            <button
              data-testid="toggle-auth-mode"
              onClick={() => setIsRegistering(!isRegistering)}
              className="text-[#007AFF] hover:text-[#3395FF] text-sm transition-colors duration-200"
            >
              {isRegistering ? 'Already have an account? Sign in' : "Don't have an account? Register"}
            </button>
          </div>

          <div className="mt-8 p-4 bg-[#1A1A1A] border border-[#2A2A2A]">
            <p className="text-xs text-[#8A8A8E] mb-2 uppercase tracking-wider font-bold">Test Accounts:</p>
            <div className="space-y-1 text-xs text-[#8A8A8E]">
              <p>Super Admin: admin@gaming.com / admin123</p>
              <p>Sub Admin: subadmin@gaming.com / subadmin123</p>
              <p>User: user@gaming.com / user123</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};