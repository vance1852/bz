import axios from "axios";

const api = axios.create({
  baseURL: "/api",
  withCredentials: true,
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response && err.response.status === 401) {
      window.location.href = "/login";
    }
    return Promise.reject(err);
  },
);

export const checkLogin = () => api.get("/check");
export const login = (data) => api.post("/login", data);
export const logout = () => api.post("/logout");
export const parseVideo = (url) => api.post("/parse", { url });
export const downloadVideo = (bvid, cid, qn) =>
  api.post("/download", { bvid, cid, qn });
export const getProgress = (taskId) => api.get(`/progress/${taskId}`);
export const getDownloadUrl = (taskId) => `/api/file/${taskId}`;
export const proxyImageUrl = (url) =>
  `/api/image_proxy?url=${encodeURIComponent(url)}`;
export const getHistory = () => api.get("/history");
export const redownload = (id) => api.post(`/history/${id}/redownload`);

export default api;
