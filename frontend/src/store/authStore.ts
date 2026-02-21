import { create } from 'zustand';
import { User } from '@/types';

interface AuthState {
    user: User | null;
    accessToken: string | null;
    isAuthenticated: boolean;
    setAuth: (user: User, accessToken: string) => void;
    clearAuth: () => void;
    updateToken: (accessToken: string) => void;
}

export const useAuthStore = create<AuthState>((set) => ({
    user: null,
    accessToken: null,
    isAuthenticated: false,

    setAuth: (user: User, accessToken: string) =>
        set({ user, accessToken, isAuthenticated: true }),

    clearAuth: () =>
        set({ user: null, accessToken: null, isAuthenticated: false }),

    updateToken: (accessToken: string) =>
        set({ accessToken }),
}));
