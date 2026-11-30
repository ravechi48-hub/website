import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { API_BASE } from '../api';

export default function StaffLogin({ notice, onSignedIn }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const res = await fetch(`${API_BASE}/auth/login/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      });
      if (res.ok) {
        onSignedIn((await res.json()).token);
        return;
      }
      setError(
        res.status === 429
          ? 'Too many attempts. Wait a minute, then try again.'
          : res.status === 400
            ? 'That username or password is not correct.'
            : 'Sign-in is not available right now. Try again shortly.'
      );
    } catch {
      setError('Could not reach the server. Check your connection and try again.');
    }
    setBusy(false);
  };

  return (
    <form onSubmit={handleSubmit}>
      <h2 style={{ color: 'var(--clr-brand)', marginBottom: '.4rem' }}>Staff sign in</h2>
      <p style={{ color: 'var(--clr-text-muted)', marginBottom: '1.5rem' }}>
        {notice || 'Only Ravechi staff can add products.'}
      </p>
      {error && (
        <p role="alert" style={{ color: '#c62828', marginBottom: '1rem', fontWeight: 600 }}>{error}</p>
      )}
      <div className="form-row">
        <label htmlFor="staff-username">Username</label>
        <input id="staff-username" autoComplete="username" autoCapitalize="none" required
          value={username} onChange={(e) => setUsername(e.target.value)} />
      </div>
      <div className="form-row">
        <label htmlFor="staff-password">Password</label>
        <input id="staff-password" type="password" autoComplete="current-password" required
          value={password} onChange={(e) => setPassword(e.target.value)} />
      </div>
      <div style={{ display: 'flex', gap: '1rem', marginTop: '1.5rem' }}>
        <button type="submit" className="btn btn--blue" disabled={busy} style={{ flex: 1, justifyContent: 'center' }}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
        <Link to="/products" className="btn btn--outline">Cancel</Link>
      </div>
    </form>
  );
}
