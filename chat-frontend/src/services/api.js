import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const getAuthHeaders = () => {
  const user = JSON.parse(localStorage.getItem('chat_user') || '{}');
  return user.token ? { Authorization: `Token ${user.token}` } : {};
};

const api = axios.create({
  baseURL: `${API_BASE_URL}/api/`,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const headers = getAuthHeaders();
  Object.assign(config.headers, headers);
  return config;
});

export const authService = {
  register: async (name, password) => {
    const response = await api.post('/register/', { name, password });
    return response.data;
  },

  login: async (number, password) => {
    const response = await api.post('/login/', { number, password });
    return response.data;
  },
};

export const chatService = {
  getChats: async () => {
    const response = await api.get('/chats/');
    return response.data;
  },

  getChatMessages: async (chatId) => {
    const response = await api.get(`/chats/${chatId}/messages/`);
    return response.data;
  },

  sendMessage: async (chatId, formData, onProgress) => {
    const response = await api.post(`/chats/${chatId}/messages/send/`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: onProgress ? (progressEvent) => {
        const percentCompleted = Math.round((progressEvent.loaded * 100) / progressEvent.total);
        onProgress(percentCompleted);
      } : undefined,
    });
    return response.data;
  },

  createOrGetChat: async (userNumber) => {
    const response = await api.post(`/chats/create/${userNumber}/`);
    return response.data;
  },

  searchUsers: async (query) => {
    const response = await api.get(`/users/search/?q=${query}`);
    return response.data;
  },

  getProfile: async () => {
    const response = await api.get('/profile/');
    return response.data;
  },

  updateProfile: async (data) => {
    const response = await api.put('/profile/', data);
    return response.data;
  },

  getUserProfile: async (userNumber) => {
    const response = await api.get(`/profile/${userNumber}/`);
    return response.data;
  },

  updateStatus: async (status) => {
    const response = await api.post('/profile/status/', { status });
    return response.data;
  },
};

export default api;
