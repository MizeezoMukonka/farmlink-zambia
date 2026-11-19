import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, setUnauthorizedHandler, tokenStore } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      tokenStore.clear();
      setUser(null);
    });
    if (!tokenStore.get()) {
      setReady(true);
      return;
    }
    api("/auth/me")
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setReady(true));
  }, []);

  const login = useCallback(async (email, password) => {
    const { access_token } = await api("/auth/login", {
      method: "POST",
      form: { username: email.trim(), password },
    });
    tokenStore.set(access_token);
    const me = await api("/auth/me");
    setUser(me);
    return me;
  }, []);

  const register = useCallback(
    async (details) => {
      await api("/auth/register", { method: "POST", json: details });
      return login(details.email, details.password);
    },
    [login]
  );

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  // Re-read the signed-in person, e.g. after they change their name or picture.
  const refreshUser = useCallback(async () => {
    const me = await api("/auth/me");
    setUser(me);
    return me;
  }, []);

  const value = useMemo(
    () => ({ user, ready, login, register, logout, refreshUser }),
    [user, ready, login, register, logout, refreshUser]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
