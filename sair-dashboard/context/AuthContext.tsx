
import React, { createContext, useContext, useState, useEffect } from 'react';

interface AuthContextType {
  isAuthenticated: boolean;
  user: { name: string; role: string } | null;
  login: (email: string) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType>(null!);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [user, setUser] = useState<{ name: string; role: string } | null>(null);

  useEffect(() => {
    // Check for existing session
    const storedAuth = localStorage.getItem('sair_auth');
    if (storedAuth === 'true') {
      setIsAuthenticated(true);
      setUser({ name: 'Officer Admin', role: 'Supervisor' });
    }
  }, []);

  const login = (email: string) => {
    localStorage.setItem('sair_auth', 'true');
    setIsAuthenticated(true);
    setUser({ name: 'Officer Admin', role: 'Supervisor' });
  };

  const logout = () => {
    localStorage.removeItem('sair_auth');
    setIsAuthenticated(false);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ isAuthenticated, user, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
