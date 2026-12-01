import { createContext, useContext, useEffect, useState } from "react";
import { api } from "./api";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!localStorage.getItem("en_token")) return setLoading(false);
    api.get("/auth/me").then((r) => setUser(r.data)).catch(() => {}).finally(() => setLoading(false));
  }, []);

  const save = ({ token, user }) => {
    localStorage.setItem("en_token", token);
    setUser(user);
  };
  const login = async (email, password) => save((await api.post("/auth/login", { email, password })).data);
  const register = async (name, email, password) => save((await api.post("/auth/register", { name, email, password })).data);
  const logout = () => {
    localStorage.removeItem("en_token");
    setUser(null);
  };

  return <AuthCtx.Provider value={{ user, loading, login, register, logout }}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);
