import axios from 'axios';

const API = axios.create({
  baseURL: import.meta.env.VITE_API_URL || (
    ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname)
      ? 'http://localhost:8000' : window.location.origin
  ),
  timeout: 120000, // 2 minutes, especially for Whisper and LLM grading calls which can take a bit longer
});

// Interceptor to inject JWT token
API.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token && (!config.url.startsWith('/api/auth/') || config.url === '/api/auth/me')) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Interceptor to handle JWT token expiration / 401 Unauthorized
API.interceptors.response.use(
  (response) => response,
  (error) => {
    const data = error.response?.data;
    if (data?.detail && typeof data.detail !== 'string') {
      const issue = Array.isArray(data.detail) ? data.detail[0] : data.detail;
      const field = issue?.loc?.at(-1);
      data.detail = field === 'email' ? 'Enter a valid email address.'
        : [field, issue?.msg].filter(Boolean).join(' — ') || 'Check your input and try again.';
    }
    const token = localStorage.getItem('token');
    if (error.response?.status === 401 && token && error.config?.headers?.Authorization === 'Bearer ' + token) {
      localStorage.removeItem('token');
      window.dispatchEvent(new Event('session-expired'));
    }
    return Promise.reject(error);
  }
);

// Retry only safe reads, never a sign-in, registration or answer submission.
export async function readPage(url, signal) {
  const options = { signal, timeout: 12000 };
  try {
    return (await API.get(url, options)).data;
  } catch (error) {
    if (signal.aborted || !(['ECONNABORTED', 'ERR_NETWORK', 'ETIMEDOUT'].includes(error.code)
        || [502, 503, 504].includes(error.response?.status))) throw error;
    return (await API.get(url, options)).data;
  }
}

export default API;
