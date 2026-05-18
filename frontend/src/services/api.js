import axios from "axios";

const API_BASE_URL = "/api";

const request = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

request.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  },
);

request.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.removeItem("token");
      localStorage.removeItem("user");
      window.location.href = "/login";
    }
    return Promise.reject(error);
  },
);

export const api = {
  login: (username, password) => {
    return request.post("/login", { username, password });
  },

  parseVideo: (url) => {
    return request.post("/parse", { url });
  },

  downloadVideo: (data) => {
    return request.post("/download", data);
  },

  getProgress: (taskId) => {
    return request.get(`/progress/${taskId}`);
  },

  getHistory: (page = 1, perPage = 20) => {
    return request.get(`/history?page=${page}&per_page=${perPage}`);
  },

  downloadFile: (historyId) => {
    const token = localStorage.getItem("token");
    window.open(
      `${API_BASE_URL}/download/${historyId}?token=${token}`,
      "_blank",
    );
  },

  healthCheck: () => {
    return request.get("/health");
  },
};

export default request;
