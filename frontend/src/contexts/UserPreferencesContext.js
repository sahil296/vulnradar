import React, { createContext, useContext, useMemo, useState } from 'react';

const STORAGE_KEY = 'vulnradar.identity';
const DEFAULT_IDENTITY = {
  operatorName: '',
  agentName: 'VulnRadar AI',
};

const UserPreferencesContext = createContext({
  identity: DEFAULT_IDENTITY,
  saveIdentity: () => {},
  resetIdentity: () => {},
  isOnboarded: false,
});

function readIdentity() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_IDENTITY;
    return { ...DEFAULT_IDENTITY, ...JSON.parse(raw) };
  } catch {
    return DEFAULT_IDENTITY;
  }
}

function writeCookie(identity) {
  const value = encodeURIComponent(JSON.stringify(identity));
  document.cookie = `${STORAGE_KEY}=${value}; path=/; max-age=31536000; SameSite=Lax`;
}

export function UserPreferencesProvider({ children }) {
  const [identity, setIdentity] = useState(readIdentity);

  const saveIdentity = (nextIdentity) => {
    const cleaned = {
      operatorName: String(nextIdentity.operatorName || '').trim(),
      agentName: String(nextIdentity.agentName || DEFAULT_IDENTITY.agentName).trim() || DEFAULT_IDENTITY.agentName,
    };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(cleaned));
    writeCookie(cleaned);
    setIdentity(cleaned);
  };

  const resetIdentity = () => {
    window.localStorage.removeItem(STORAGE_KEY);
    document.cookie = `${STORAGE_KEY}=; path=/; max-age=0; SameSite=Lax`;
    setIdentity(DEFAULT_IDENTITY);
  };

  const value = useMemo(() => ({
    identity,
    saveIdentity,
    resetIdentity,
    isOnboarded: Boolean(identity.operatorName),
  }), [identity]);

  return (
    <UserPreferencesContext.Provider value={value}>
      {children}
    </UserPreferencesContext.Provider>
  );
}

export function useUserPreferences() {
  return useContext(UserPreferencesContext);
}
