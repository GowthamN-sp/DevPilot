import axios from "axios";
const baseURL = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://127.0.0.1:8000" : "");
const api = axios.create({baseURL, timeout: 20000});
api.interceptors.request.use(config => {
  const token = localStorage.getItem("devpilot_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});
export default api;
