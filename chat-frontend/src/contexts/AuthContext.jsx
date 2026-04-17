import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { authService, chatService } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const savedUser = sessionStorage.getItem('chat_user');
    if (savedUser) {
      try {
        setUser(JSON.parse(savedUser));
      } catch {
        sessionStorage.removeItem('chat_user');
      }
    }
    setLoading(false);
  }, []);

  const loadProfile = useCallback(async () => {
    if (!user?.token) return;
    try {
      const response = await chatService.getProfile();
      if (response.success) {
        setProfile(response.profile);
      }
    } catch (err) {
      console.error('Error loading profile:', err);
    }
  }, [user?.token]);

  useEffect(() => {
    if (user?.token) {
      loadProfile();
    }
  }, [user?.token, loadProfile]);

  const login = async (number, password) => {
    try {
      setError(null);
      const response = await authService.login(number, password);
      if (response.success) {
        const userData = response.user;
        setUser(userData);
        sessionStorage.setItem('chat_user', JSON.stringify(userData));
        return true;
      } else {
        setError(response.message);
        return false;
      }
    } catch (err) {
      setError(err.message || 'حدث خطأ أثناء تسجيل الدخول');
      return false;
    }
  };

  const register = async (name, password) => {
    try {
      setError(null);
      const response = await authService.register(name, password);
      if (response.success) {
        const userData = response.user;
        setUser(userData);
        sessionStorage.setItem('chat_user', JSON.stringify(userData));
        return true;
      } else {
        setError(response.message || 'حدث خطأ أثناء التسجيل');
        return false;
      }
    } catch (err) {
      setError(err.message || 'حدث خطأ أثناء التسجيل');
      return false;
    }
  };

  const updateProfile = async (data) => {
    try {
      const response = await chatService.updateProfile(data);
      if (response.success) {
        setProfile(response.profile);
        setUser(prev => prev ? { ...prev, name: response.profile.name } : prev);
        return { success: true, profile: response.profile };
      }
      return { success: false, message: response.message };
    } catch (err) {
      return { success: false, message: err.message };
    }
  };

  const logout = () => {
    setUser(null);
    setProfile(null);
    setError(null);
    sessionStorage.removeItem('chat_user');
  };

  const clearError = () => setError(null);

  return (
    <AuthContext.Provider
      value={{
        user,
        profile,
        loading,
        error,
        login,
        register,
        logout,
        updateProfile,
        loadProfile,
        clearError,
        isAuthenticated: !!user,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return context;
}
