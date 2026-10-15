import { message } from 'antd';

const BASE_URL = "";

export interface User {
  id: number;
  username: string;
  email: string;
  role: 'teacher' | 'student';
  course?: string;
}

export interface AuthResponse {
  status: string;
  token?: string;
  user?: User;
  message?: string;
}

// Save token to localStorage
export const saveToken = (token: string): void => {
  localStorage.setItem('auth_token', token);
};

// Get token from localStorage
export const getToken = (): string | null => {
  return localStorage.getItem('auth_token');
};

// Save user to localStorage
export const saveUser = (user: User): void => {
  localStorage.setItem('user', JSON.stringify(user));
};

// Get user from localStorage
export const getUser = (): User | null => {
  const userStr = localStorage.getItem('user');
  return userStr ? JSON.parse(userStr) : null;
};

// Clear auth data (logout)
export const clearAuth = (): void => {
  localStorage.removeItem('auth_token');
  localStorage.removeItem('user');
};

// Check if user is authenticated
export const isAuthenticated = (): boolean => {
  return !!getToken() && !!getUser();
};

// Login API call
export const loginAPI = async (email: string, password: string): Promise<AuthResponse> => {
  try {
    const response = await fetch(`${BASE_URL}/api/auth/login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ email, password }),
    });

    const data = await response.json();
    console.log('Login API response:', { status: response.status, ok: response.ok, data });

    if (response.ok && data.status === 'success') {
      saveToken(data.token);
      saveUser(data.user);
      return { status: 'success', token: data.token, user: data.user };
    } else {
      // Usar el mensaje de error del backend directamente
      const errorMessage = data.message || 'Error al iniciar sesión';
      console.log('Login error message:', errorMessage);
      return { status: 'error', message: errorMessage };
    }
  } catch (error) {
    console.error('Network error during login:', error);
    return { status: 'error', message: 'Error de conexión. Verifica que el servidor esté funcionando.' };
  }
};

// Register API call
export const registerAPI = async (username: string, email: string, password: string, role: string, course?: number | string): Promise<AuthResponse> => {
  try {
    const response = await fetch(`${BASE_URL}/api/auth/register`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ username, email, password, role, course }),
    });

    const data = await response.json();

    if (response.ok && data.status === 'success') {
      return { status: 'success', user: data.user };
    } else {
      // Usar el mensaje de error del backend directamente
      return { status: 'error', message: data.message || 'Error en el registro' };
    }
  } catch (error) {
    console.error('Network error during registration:', error);
    return { status: 'error', message: 'Error de conexión. Verifica que el servidor esté funcionando.' };
  }
};

// Get current user from API
export const getCurrentUserAPI = async (): Promise<AuthResponse> => {
  const token = getToken();
  if (!token) {
    return { status: 'error', message: 'No token' };
  }

  try {
    const response = await fetch(`${BASE_URL}/api/auth/me`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
    });

    const data = await response.json();

    if (response.ok && data.status === 'success') {
      return { status: 'success', user: data.user };
    } else {
      clearAuth();
      return { status: 'error', message: data.message || 'Failed to get user' };
    }
  } catch (error) {
    return { status: 'error', message: 'Network error' };
  }
};

// API helper with auth token
export const authFetch = async (endpoint: string, options: RequestInit = {}): Promise<any> => {
  const token = getToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
    ...options.headers,
  };

  const response = await fetch(`${BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  return response;
};

export interface Course {
  id: number;
  name: string;
  description: string;
  teacher_id: number;
  created_at: string;
}

export const getCoursesAPI = async (): Promise<{ status: string; courses?: Course[]; message?: string }> => {
  try {
    const response = await fetch(`${BASE_URL}/api/courses/list`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    const data = await response.json();

    if (response.ok && data.status === 'success') {
      return { status: 'success', courses: data.courses };
    } else {
      return { status: 'error', message: data.message || 'Error al obtener cursos' };
    }
  } catch (error) {
    console.error('Network error during get courses:', error);
    return { status: 'error', message: 'Error de conexión' };
  }
};