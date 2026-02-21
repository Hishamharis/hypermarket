import { useState } from 'react';
import { X, CheckCircle2, Loader2, Banknote, CreditCard, Smartphone } from 'lucide-react';
import { usePosStore } from '@/store/posStore';
import { api } from '@/api/axios';
import { toast } from 'sonner';

interface PaymentModalProps {
    isOpen: boolean;
    onClose: () => void;
    method: 'CASH' | 'CARD' | 'UPI';
    onSuccess: (saleId: string) => void;
}

export default function PaymentModal({ isOpen, onClose, method, onSuccess }: PaymentModalProps) {
    const { cart, customer, discount, grandTotal, clearCart } = usePosStore();
    const [amountTendered, setAmountTendered] = useState<string>(grandTotal.toFixed(2));
    const [isProcessing, setIsProcessing] = useState(false);

    if (!isOpen) return null;

    const numAmountTendered = parseFloat(amountTendered) || 0;
    const changeDue = Math.max(0, numAmountTendered - grandTotal);
    const isReady = method !== 'CASH' || numAmountTendered >= grandTotal;

    const handleCheckout = async () => {
        setIsProcessing(true);
        try {
            const payload = {
                items: cart.map(item => ({
                    product_id: item.id,
                    quantity: item.cartQuantity
                })),
                customer_id: customer?.id || null,
                discount_code: discount?.code || null,
                payment_method: method,
                amount_tendered: method === 'CASH' ? numAmountTendered : grandTotal
            };

            const response = await api.post('/api/pos/checkout', payload);
            toast.success('Payment processing successful');
            clearCart();
            onSuccess(response.data.id);
        } catch (error: any) {
            toast.error(error.response?.data?.detail || 'Failed to process checkout');
        } finally {
            setIsProcessing(false);
        }
    };

    const getIcon = () => {
        if (method === 'CASH') return <Banknote className="w-8 h-8 text-emerald-500" />;
        if (method === 'CARD') return <CreditCard className="w-8 h-8 text-blue-500" />;
        return <Smartphone className="w-8 h-8 text-purple-500" />;
    };

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <div className="absolute inset-0 bg-slate-900/60 backdrop-blur-sm" onClick={onClose} />
            <div className="relative bg-white rounded-2xl shadow-2xl w-full max-w-md overflow-hidden animate-in fade-in zoom-in-95 duration-200">
                <div className="p-6">
                    <div className="flex justify-between items-start mb-6">
                        <div className="flex items-center gap-3">
                            <div className="p-3 bg-slate-50 rounded-xl">
                                {getIcon()}
                            </div>
                            <div>
                                <h3 className="text-xl font-bold text-slate-800">
                                    {method === 'CASH' ? 'Cash Payment' : method === 'CARD' ? 'Card Payment' : 'UPI Payment'}
                                </h3>
                                <p className="text-sm text-slate-500">Complete transaction</p>
                            </div>
                        </div>
                        <button
                            onClick={onClose}
                            className="p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600 rounded-lg transition-colors"
                        >
                            <X className="w-5 h-5" />
                        </button>
                    </div>

                    <div className="bg-slate-50 rounded-xl p-4 mb-6 space-y-3">
                        <div className="flex justify-between items-center text-slate-600">
                            <span>Amount Due</span>
                            <span className="text-xl font-bold text-slate-900">${grandTotal.toFixed(2)}</span>
                        </div>

                        {method === 'CASH' && (
                            <>
                                <div className="border-t border-slate-200 pt-3 flex justify-between items-center">
                                    <span className="text-slate-600 font-medium">Tendered</span>
                                    <div className="relative">
                                        <span className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 font-medium">$</span>
                                        <input
                                            type="number"
                                            value={amountTendered}
                                            onChange={(e) => setAmountTendered(e.target.value)}
                                            step="0.01"
                                            className="w-32 pl-7 pr-3 py-2 text-right font-bold text-lg bg-white border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500"
                                            autoFocus
                                        />
                                    </div>
                                </div>

                                {numAmountTendered >= grandTotal && (
                                    <div className="border-t border-slate-200 pt-3 flex justify-between items-center text-emerald-600">
                                        <span className="font-medium">Change Due</span>
                                        <span className="text-xl font-bold">${changeDue.toFixed(2)}</span>
                                    </div>
                                )}
                            </>
                        )}
                    </div>

                    <button
                        onClick={handleCheckout}
                        disabled={!isReady || isProcessing}
                        className={`w-full py-4 rounded-xl flex justify-center items-center gap-2 font-bold text-lg transition-all ${isReady && !isProcessing
                                ? 'bg-blue-600 hover:bg-blue-700 text-white shadow-lg shadow-blue-500/30'
                                : 'bg-slate-100 text-slate-400 cursor-not-allowed'
                            }`}
                    >
                        {isProcessing ? (
                            <>
                                <Loader2 className="w-5 h-5 animate-spin" />
                                Processing...
                            </>
                        ) : (
                            <>
                                <CheckCircle2 className="w-6 h-6" />
                                Confirm Payment
                            </>
                        )}
                    </button>
                </div>
            </div>
        </div>
    );
}
