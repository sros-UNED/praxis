import React, { createContext, useContext, useState, useEffect } from 'react';
import type { ReactNode } from 'react';
import { getUser, getCurrentUserAPI, clearAuth, isAuthenticated } from './auth';
import type { User } from './auth';

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (user: User) => void;
  logout: () => void;
  checkAuth: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const checkAuth = async () => {
    const storedUser = getUser();
    if (storedUser && isAuthenticated()) {
      // Verify with API
      const response = await getCurrentUserAPI();
      if (response.status === 'success' && response.user) {
        setUser(response.user);
      } else {
        clearAuth();
        setUser(null);
      }
    }
    setLoading(false);
  };

  const login = (user: User) => {
    setUser(user);
  };

  const logout = () => {
    clearAuth();
    setUser(null);
  };

  useEffect(() => {
    checkAuth();
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, checkAuth }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};