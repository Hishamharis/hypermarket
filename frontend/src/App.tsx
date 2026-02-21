import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { Toaster } from 'sonner';
import { useEffect, useRef } from 'react';
import { useAuthStore } from '@/store/authStore';
import { api } from '@/api/axios';

import LoginPage from '@/pages/LoginPage';
import UnauthorizedPage from '@/pages/UnauthorizedPage';
import DashboardPage from '@/pages/DashboardPage';
import ProductCatalogPage from '@/pages/ProductCatalogPage';
import PurchaseOrdersPage from '@/pages/PurchaseOrdersPage'; // Ensure import
import StockTransfersPage from '@/pages/StockTransfersPage'; // Ensure import
import StockDashboardPage from '@/pages/StockDashboardPage'; // Ensure import
import AdminPage from '@/pages/AdminPage';
import SettingsPage from '@/pages/SettingsPage';
import POSTerminalPage from '@/pages/POSTerminalPage';
import ProtectedRoute from '@/components/ProtectedRoute';
import AppLayout from '@/components/layout/AppLayout';

function App() {
    const { setAuth, clearAuth, isAuthenticated } = useAuthStore();

    // Silent token refresh on app load
    const isChecked = useRef(false);

    // Silent token refresh on app load
    useEffect(() => {
        const refreshToken = async () => {
            if (isChecked.current || isAuthenticated) return;
            isChecked.current = true;

            try {
                const response = await api.post('/api/auth/refresh');
                if (response.data.access_token) {
                    const meResponse = await api.get('/api/auth/me', {
                        headers: { Authorization: `Bearer ${response.data.access_token}` },
                    });
                    setAuth(meResponse.data, response.data.access_token);
                }
            } catch {
                clearAuth();
            }
        };

        refreshToken();
    }, [isAuthenticated, setAuth, clearAuth]);

    return (
        <BrowserRouter>
            <Toaster position="top-right" richColors closeButton />
            <Routes>
                {/* Public routes */}
                <Route path="/login" element={<LoginPage />} />
                <Route path="/unauthorized" element={<UnauthorizedPage />} />

                {/* Protected Layout Routes */}
                <Route element={
                    <ProtectedRoute>
                        <AppLayout />
                    </ProtectedRoute>
                }>
                    <Route path="/dashboard" element={<DashboardPage />} />

                    {/* Inventory Module */}
                    <Route path="/inventory" element={<StockDashboardPage />} />
                    <Route path="/products" element={<ProductCatalogPage />} />
                    <Route path="/purchases" element={<PurchaseOrdersPage />} />
                    <Route path="/transfers" element={<StockTransfersPage />} />

                    {/* Placeholder routes for future implementation */}
                    <Route path="/reports/*" element={<DashboardPage />} />
                    <Route path="/admin" element={<AdminPage />} />
                    <Route path="/settings" element={<SettingsPage />} />
                </Route>

                {/* Full-screen Protected Routes */}
                <Route path="/pos" element={
                    <ProtectedRoute allowedRoles={['SUPERADMIN', 'MANAGER', 'CASHIER']}>
                        <POSTerminalPage />
                    </ProtectedRoute>
                } />

                {/* Default redirect */}
                <Route path="/" element={<Navigate to="/dashboard" replace />} />
                <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
        </BrowserRouter>
    )
}

export default App;
