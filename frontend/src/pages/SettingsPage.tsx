import { useState, useEffect } from 'react';
import { api } from '@/api/axios';
import { toast } from 'sonner';
import { Loader2, Save } from 'lucide-react';
import { useAuthStore } from '@/store/authStore';

export default function SettingsPage() {
    const { user } = useAuthStore();
    const [config, setConfig] = useState<any>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [isSaving, setIsSaving] = useState(false);

    // Form state
    const [storeName, setStoreName] = useState('');
    const [currency, setCurrency] = useState('USD');
    const [taxRate, setTaxRate] = useState('0.00');
    const [loyaltyRatio, setLoyaltyRatio] = useState('1.0');

    useEffect(() => {
        const fetchConfig = async () => {
            try {
                const res = await api.get('/api/config');
                setConfig(res.data);

                // Parse nested config
                const tax = res.data.tax_settings?.default_rate || 0;
                const loyalty = res.data.loyalty_settings?.point_ratio || 1.0;

                setStoreName(res.data.store_name || '');
                setCurrency(res.data.currency || 'USD');
                setTaxRate(tax.toString());
                setLoyaltyRatio(loyalty.toString());
            } catch (error) {
                // toast.error('Failed to load system configuration');
                console.warn('System configuration endpoint not available yet');
            } finally {
                setIsLoading(false);
            }
        };
        fetchConfig();
    }, []);

    const handleSave = async () => {
        setIsSaving(true);
        try {
            const payload = {
                store_name: storeName,
                currency: currency,
                tax_settings: { default_rate: parseFloat(taxRate) },
                loyalty_settings: { point_ratio: parseFloat(loyaltyRatio) }
            };

            await api.put('/api/config', payload);
            toast.success('System configuration saved successfully');
        } catch (error) {
            toast.error('Failed to save configuration');
        } finally {
            setIsSaving(false);
        }
    };

    if (user?.role !== 'SUPERADMIN' && user?.role !== 'MANAGER') {
        return (
            <div className="flex items-center justify-center h-full">
                <p className="text-slate-500">You do not have permission to view this page.</p>
            </div>
        );
    }

    if (isLoading) {
        return (
            <div className="flex justify-center items-center h-full min-h-[50vh]">
                <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
            </div>
        );
    }

    return (
        <div className="max-w-4xl mx-auto space-y-8">
            <div className="flex justify-between items-center">
                <div>
                    <h2 className="text-3xl font-bold tracking-tight text-slate-900">System Settings</h2>
                    <p className="text-slate-500 mt-1">Manage global configuration for the hypermarket.</p>
                </div>
                <button
                    onClick={handleSave}
                    disabled={isSaving}
                    className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-5 py-2.5 rounded-xl font-medium transition-colors disabled:opacity-70 shadow-sm"
                >
                    {isSaving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                    Save Changes
                </button>
            </div>

            <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden text-slate-800">
                <div className="p-6 border-b border-slate-100">
                    <h3 className="font-bold text-lg">General Settings</h3>
                </div>
                <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-8">
                    <div className="space-y-2">
                        <label className="text-sm font-semibold text-slate-700">Store Name</label>
                        <input
                            type="text"
                            className="w-full px-4 py-2 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none"
                            value={storeName}
                            onChange={(e) => setStoreName(e.target.value)}
                        />
                    </div>
                    <div className="space-y-2">
                        <label className="text-sm font-semibold text-slate-700">Currency</label>
                        <select
                            className="w-full px-4 py-2 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none bg-white"
                            value={currency}
                            onChange={(e) => setCurrency(e.target.value)}
                        >
                            <option value="USD">USD ($)</option>
                            <option value="EUR">EUR (€)</option>
                            <option value="GBP">GBP (£)</option>
                        </select>
                    </div>
                </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden text-slate-800">
                    <div className="p-6 border-b border-slate-100">
                        <h3 className="font-bold text-lg">Tax Configuration</h3>
                    </div>
                    <div className="p-6 space-y-4">
                        <div className="space-y-2">
                            <label className="text-sm font-semibold text-slate-700">Default Tax Rate (%)</label>
                            <input
                                type="number"
                                step="0.01"
                                className="w-full px-4 py-2 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none"
                                value={taxRate}
                                onChange={(e) => setTaxRate(e.target.value)}
                            />
                            <p className="text-xs text-slate-500 mt-1">This rate applies to products without specific tax overrides.</p>
                        </div>
                    </div>
                </div>

                <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden text-slate-800">
                    <div className="p-6 border-b border-slate-100">
                        <h3 className="font-bold text-lg">Loyalty Program</h3>
                    </div>
                    <div className="p-6 space-y-4">
                        <div className="space-y-2">
                            <label className="text-sm font-semibold text-slate-700">Points Ratio (Points per $1)</label>
                            <input
                                type="number"
                                step="0.1"
                                className="w-full px-4 py-2 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none"
                                value={loyaltyRatio}
                                onChange={(e) => setLoyaltyRatio(e.target.value)}
                            />
                            <p className="text-xs text-slate-500 mt-1">Multiplier for earning points on purchases.</p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}
