import { createContext, useContext, useEffect, useRef, useState } from "react";
import { API_UNAUTHORIZED_EVENT, apiRequest } from "../api";

const AuthContext = createContext(null);
const TOKEN_STORAGE_KEY = "taskflow-access-token";

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_STORAGE_KEY));
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(localStorage.getItem(TOKEN_STORAGE_KEY)));
  const [authError, setAuthError] = useState("");
  const verificationRef = useRef(null);
  const tokenRef = useRef(token);

  useEffect(() => {
    const expireSession = (event) => {
      if (!event.detail?.token || event.detail.token !== tokenRef.current) return;
      tokenRef.current = null;
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      setToken(null);
      setUser(null);
      setAuthError("Your session has expired. Please sign in again.");
    };

    window.addEventListener(API_UNAUTHORIZED_EVENT, expireSession);
    return () => window.removeEventListener(API_UNAUTHORIZED_EVENT, expireSession);
  }, []);

  useEffect(() => {
    let active = true;
    if (!token) {
      setUser(null);
      setLoading(false);
      return () => {
        active = false;
      };
    }

    setLoading(true);
    let verification = verificationRef.current;
    if (!verification || verification.token !== token) {
      verification = {
        token,
        promise: apiRequest("/api/auth/me", { token }),
      };
      verificationRef.current = verification;
    }

    verification.promise
      .then((currentUser) => {
        if (!active) return;
        setUser(currentUser);
        setAuthError("");
      })
      .catch((error) => {
        if (!active) return;
        setUser(null);
        setAuthError(error.message);
        if (error.status === 401) {
          tokenRef.current = null;
          localStorage.removeItem(TOKEN_STORAGE_KEY);
          setToken(null);
        }
      })
      .finally(() => {
        if (verificationRef.current === verification) {
          verificationRef.current = null;
        }
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token]);

  const completeSignIn = (authResponse) => {
    tokenRef.current = authResponse.access_token;
    localStorage.setItem(TOKEN_STORAGE_KEY, authResponse.access_token);
    setToken(authResponse.access_token);
    setUser(authResponse.user);
    setAuthError("");
  };

  const signIn = async (email, password) => {
    setAuthError("");
    try {
      const authResponse = await apiRequest("/api/auth/login", {
        method: "POST",
        body: { email, password },
      });
      completeSignIn(authResponse);
    } catch (error) {
      setAuthError(error.message);
      throw error;
    }
  };

  const register = async ({ name, email, password }) => {
    setAuthError("");
    try {
      await apiRequest("/api/auth/register", {
        method: "POST",
        body: { name, email, password },
      });
      const authResponse = await apiRequest("/api/auth/login", {
        method: "POST",
        body: { email, password },
      });
      completeSignIn(authResponse);
    } catch (error) {
      setAuthError(error.message);
      throw error;
    }
  };

  const updateProfile = async (name) => {
    const updatedUser = await apiRequest("/api/users/me", {
      method: "PUT",
      token,
      body: { name },
    });
    setUser(updatedUser);
    return updatedUser;
  };

  const updateProfilePhoto = async (photoData) => {
    const updatedUser = await apiRequest("/api/users/me/photo", {
      method: "PUT",
      token,
      body: { photo_data: photoData },
    });
    setUser(updatedUser);
    return updatedUser;
  };

  const changePassword = async (currentPassword, newPassword) => {
    await apiRequest("/api/users/me/password", {
      method: "PUT",
      token,
      body: {
        current_password: currentPassword,
        new_password: newPassword,
      },
    });
  };

  const signOut = () => {
    tokenRef.current = null;
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken(null);
    setUser(null);
    setAuthError("");
  };

  return (
    <AuthContext.Provider
      value={{
        authenticated: Boolean(token && user),
        authError,
        clearAuthError: () => setAuthError(""),
        changePassword,
        loading,
        register,
        signIn,
        signOut,
        token,
        updateProfile,
        updateProfilePhoto,
        user,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
