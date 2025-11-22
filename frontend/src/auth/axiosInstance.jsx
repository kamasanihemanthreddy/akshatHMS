import axios from "axios";
import Unauthorized from "../errors/unAuthorised";
const baseURL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"; // your FastAPI base URL

const axiosInstance = axios.create({
  baseURL,
    headers: {
        "Content-Type": "application/json",
    },
});

// Request interceptor to attach access token
axiosInstance.interceptors.request.use(
  config => {
    const token = localStorage.getItem("access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  error => Promise.reject(error)
);


// Add inside axiosInstance.js
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach(prom => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

axiosInstance.interceptors.response.use(
  response => response,
  async error => {
    const originalRequest = error.config;

    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        }).then(token => {
          originalRequest.headers["Authorization"] = `Bearer ${token}`;
          return axiosInstance(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const refreshToken = localStorage.getItem("refresh_token");
        const res = await axios.post(`${baseURL}/refresh`, {
          refresh_token: refreshToken,
        });

        const newAccess = res.data.access_token;
        const newRefresh = res.data.refresh_token;

        localStorage.setItem("access_token", newAccess);
        localStorage.setItem("refresh_token", newRefresh);
        axiosInstance.defaults.headers.common["Authorization"] = `Bearer ${newAccess}`;
        processQueue(null, newAccess);
        return axiosInstance(originalRequest);
      } catch (err) {
        processQueue(err, null);
        localStorage.removeItem("access_token");
        localStorage.removeItem("refresh_token");
        window.location.href = "/";
        return Promise.reject(err);
      } finally {
        isRefreshing = false;
      }
    }
    // if (error.response?.status === 403) {
    //   window.location.href = "/unauthorized";
    //   return Promise.reject(err);
    // }
    // if (error.response?.status === 404) {
    //   window.location.href = "/not-found";
    //   return Promise.reject(err);
    // } 
    // if (error.response?.status === 500) {
    //   window.location.href = "/server-error";
    //   return Promise.reject(err);
    // }
    return Promise.reject(error);
  }
);


export default axiosInstance;
