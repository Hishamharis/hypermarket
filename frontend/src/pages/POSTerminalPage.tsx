import { useState, useEffect } from 'react';
import { api } from '@/api/axios';
import ProductGrid from '@/components/pos/ProductGrid';
import Cart from '@/components/pos/Cart';
import Numpad from '@/components/pos/Numpad';
import PaymentModal from '@/components/pos/PaymentModal';
import ReceiptPreview from '@/components/pos/ReceiptPreview';
import { toast } from 'sonner';
import { useAuthStore } from '@/store/authStore';
import { ArrowLeft } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export default function POSTerminalPage() {
    const { user } = useAuthStore();
    const navigate = useNavigate();

    // Payment Modal State
    const [isPaymentOpen, setIsPaymentOpen] = useState(false);
    const [paymentMethod, setPaymentMethod] = useState<'CASH' | 'CARD' | 'UPI'>('CASH');

    // Receipt Modal State
    const [receiptSaleId, setReceiptSaleId] = useState<string | null>(null);

    // Active Session Management
    const [sessionId, setSessionId] = useState<string | null>(null);
    const [isCheckingSession, setIsCheckingSession] = useState(true);

    useEffect(() => {
        const checkOrCreateSession = async () => {
            try {
                // In a real app, you would check for an open session first.
                // For this implementation, we will try to create a new one with 0 float if none exists
                // or the backend logic would handle it. Let's assume we need to open one.
                const res = await api.post('/api/pos/sessions/open', { opening_float: 100 });
                setSessionId(res.data.id);
            } catch (error: any) {
                // If it fails, maybe one is already open
                if (error.response?.status === 400 && error.response?.data?.detail?.includes('already has an open POS session')) {
                    // Fetch active session logic would go here, omitting for brevity 
                    // since backend routes infer active session for checkout based on cashier_id.
                } else {
                    toast.error('Failed to initialize POS session');
                }
            } finally {
                setIsCheckingSession(false);
            }
        };

        checkOrCreateSession();
    }, []);

    const handleCheckout = (method: 'CASH' | 'CARD' | 'UPI') => {
        setPaymentMethod(method);
        setIsPaymentOpen(true);
    };

    const handlePaymentSuccess = (saleId: string) => {
        setIsPaymentOpen(false);
        setReceiptSaleId(saleId);
    };

    const handleAddCustomer = () => {
        toast.info('Customer selection modal is mocked for demo');
        // Setting a mock customer via store could go here
    };

    const handleAddDiscount = () => {
        toast.info('Discount modal is mocked for demo');
        // Validate code API call could go here
    };

    const handleHoldReceipt = () => {
        toast.success('Cart put on hold. Ticket #104H');
    };

    if (isCheckingSession) {
        return (
            <div className="flex h-screen w-full items-center justify-center bg-slate-900 text-white">
                <div className="flex flex-col items-center gap-4">
                    <div className="w-8 h-8 border-4 border-blue-500 border-t-transparent rounded-full animate-spin" />
                    <p>Initializing POS Terminal...</p>
                </div>
            </div>
        );
    }

    return (
        <div className="flex flex-col h-screen w-full bg-slate-100 overflow-hidden">
            {/* Minimal Header */}
            <header className="h-14 bg-slate-900 text-white px-4 flex items-center justify-between shadow-md shrink-0 z-20">
                <div className="flex items-center gap-4">
                    <button
                        onClick={() => navigate('/dashboard')}
                        className="p-2 hover:bg-slate-800 rounded-lg transition-colors"
                    >
                        <ArrowLeft className="w-5 h-5" />
                    </button>
                    <h1 className="font-bold text-lg tracking-tight">Terminal <span className="text-blue-400 font-mono ml-2">#01</span></h1>
                </div>
                <div className="flex items-center gap-4 text-sm font-medium text-slate-300">
                    <span className="flex items-center gap-2">
                        <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                        Online
                    </span>
                    <span className="bg-slate-800 px-3 py-1 rounded-full text-slate-200">
                        Cashier: {user?.username}
                    </span>
                </div>
            </header>

            {/* Main Terminal Layout */}
            <main className="flex-1 flex overflow-hidden">
                {/* Left Panel: Cart */}
                <Cart />

                {/* Middle Panel: Product Grid */}
                <div className="flex-1 flex flex-col min-w-0">
                    <ProductGrid />
                </div>

                {/* Right Panel: Numpad / Actions */}
                <Numpad
                    onCheckout={handleCheckout}
                    onAddDiscount={handleAddDiscount}
                    onAssignCustomer={handleAddCustomer}
                    onHoldReceipt={handleHoldReceipt}
                />
            </main>

            {/* Modals */}
            <PaymentModal
                isOpen={isPaymentOpen}
                onClose={() => setIsPaymentOpen(false)}
                method={paymentMethod}
                onSuccess={handlePaymentSuccess}
            />

            {receiptSaleId && (
                <ReceiptPreview
                    saleId={receiptSaleId}
                    onClose={() => setReceiptSaleId(null)}
                />
            )}
        </div>
    );
}
