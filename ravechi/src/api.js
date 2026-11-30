export const API_BASE = (import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000/api').replace(/\/$/, '');

const API_ORIGIN = new URL(API_BASE, window.location.href).origin;

// Image paths from the API may be absolute URLs or site-relative
export const mediaUrl = (path) => new URL(path, API_ORIGIN).href;

// sessionStorage: signed out when the tab closes. The server also expires tokens.
const TOKEN_KEY = 'ravechi-staff-token';

export const getToken = () => {
  try { return sessionStorage.getItem(TOKEN_KEY); } catch { return null; }
};

export const setToken = (token) => {
  try {
    if (token) sessionStorage.setItem(TOKEN_KEY, token);
    else sessionStorage.removeItem(TOKEN_KEY);
  } catch { /* storage blocked: the session lasts until the page reloads */ }
};
