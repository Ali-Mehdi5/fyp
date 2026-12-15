import { useState } from 'react';
import IDE from './components/IDE';
import AuthPage from './components/AuthPage';

function App() {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('devpilot_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  const [token, setToken] = useState(() => localStorage.getItem('devpilot_token') || '');

  const handleAuthSuccess = (userData, authToken) => {
    setUser(userData);
    setToken(authToken);
  };

  const handleLogout = async () => {
    try {
      if (token) {
        await fetch('http://127.0.0.1:8000/api/v1/auth/logout', {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
        });
      }
    } catch {
      // Ignore network errors on logout
    }
    localStorage.removeItem('devpilot_token');
    localStorage.removeItem('devpilot_user');
    setUser(null);
    setToken('');
  };

  if (!user || !token) {
    return <AuthPage onAuthSuccess={handleAuthSuccess} />;
  }

  return <IDE user={user} token={token} onLogout={handleLogout} />;
}

export default App;