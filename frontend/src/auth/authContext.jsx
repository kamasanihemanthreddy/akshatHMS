import React, { createContext, useContext, useEffect, useState } from "react";
import axios from "axios";
import {jwtDecode} from 'jwt-decode'; 
import {getUserDetails} from "../api/users/apiUser";
const AuthContext = createContext();

export const useAuth = () => useContext(AuthContext);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);         // User object
  const [loading, setLoading] = useState(true);   // For loading state
  const [role_type, setRoleType] = useState(null)

  const accessToken = localStorage.getItem("access_token");
  const refreshToken = localStorage.getItem("refresh_token");

useEffect(() => {
  const initialize = async () => {
    const token = localStorage.getItem("access_token");

    if (!token) {
      setLoading(false); // no token, no login
      return;
    }

    try {
      await fetchUser(); // attempt fetch
    } catch (error) {
      console.error("Error fetching user:", error);
    } finally {
      setLoading(false); // ✅ always set loading to false
    }
  };

  initialize();
}, []);



  // Load user info from backend
const fetchUser = async () => {
  try {
    const token = localStorage.getItem("access_token");
    if (!token) throw new Error("No access token");

    const decoded = jwtDecode(token);
    const userId = decoded.sub;

    const res = await getUserDetails();
    // if (res.status !== 200) throw new Error("User fetch failed");

    setUser(res.data.result);
    setRoleType(res.data.result.profile_type)
    if (res.data.result && (!res.data.result.permissions || res.data.result.permissions.length === 0)) {
        localStorage.removeItem("access_token");
        localStorage.removeItem("refresh_token");
        setUser(null);
      }

  } catch (err) {
    console.error("fetchUser error:", err);
    setUser(null);
  }finally{
    setLoading(false)
  }
};



  // Login handler
  const login = async (access_token, refresh_token) => {

    localStorage.setItem("access_token", access_token);
    localStorage.setItem("refresh_token", refresh_token);

    await fetchUser();
  };

  // Logout
  const logout = () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    setUser(null);
    window.location.href = "/";
  };

  // Token refresh (can be triggered on 401 responses)
  const refresh = async () => {
    try {
      const res = await axios.post("/api/refresh", {
        refresh_token: localStorage.getItem("refresh_token"),
      });
      const { access_token, refresh_token } = res.data;
      localStorage.setItem("access_token", access_token);
      localStorage.setItem("refresh_token", refresh_token);
      // axios.defaults.headers.common["Authorization"] = `Bearer ${access_token}`;
      await fetchUser();
    } catch {
      logout();
    }
  };

  const hasPermission = (page, action) => {

    if (!user) return false; // No user, no permissions
    if (!user.permissions) return false; // No permissions array, no access
    if (!Array.isArray(user.permissions)) {
      console.error("User permissions is not an array:", user.permissions);
    }
    if (!user?.permissions || !Array.isArray(user.permissions)) return false;
      return user.permissions.some((p) => p.page === page && p.action === action
      );
  };

  return (
    <AuthContext.Provider value={{ user, login, logout, refresh, hasPermission, loading }}>
      {children}
    </AuthContext.Provider>
  );
};
