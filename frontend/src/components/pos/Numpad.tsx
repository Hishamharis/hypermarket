import { Delete, UserCheck, Tag, CreditCard, Banknote, HelpCircle, PauseCircle } from 'lucide-react';
import { usePosStore } from '@/store/posStore';
import { toast } from 'sonner';

interface NumpadProps {
    onCheckout: (method: 'CASH' | 'CARD' | 'UPI') => void;
    onAddDiscount: () => void;
    onAssignCustomer: () => void;
    onHoldReceipt: () => void;
}

export default function Numpad({ onCheckout, onAddDiscount, onAssignCustomer, onHoldReceipt }: NumpadProps) {
    const { cart, grandTotal } = usePosStore();
    const isCartEmpty = cart.length === 0;

    return (
        <div className="w-full lg:w-80 min-w-[20rem] bg-white border-l border-slate-200 flex flex-col p-4 h-full">

            {/* Quick Actions Grid */}
            <div className="grid grid-cols-2 gap-3 mb-6">
                <button
                    onClick={onAssignCustomer}
                    className="flex flex-col items-center justify-center gap-2 bg-slate-50 hover:bg-blue-50 hover:text-blue-600 border border-slate-200 hover:border-blue-200 text-slate-600 p-4 rounded-xl transition-all"
                >
                    <UserCheck className="w-6 h-6" />
                    <span className="text-sm font-medium">Customer</span>
                </button>
                <button
                    onClick={onAddDiscount}
                    disabled={isCartEmpty}
                    className="flex flex-col items-center justify-center gap-2 bg-slate-50 hover:bg-emerald-50 hover:text-emerald-600 border border-slate-200 hover:border-emerald-200 text-slate-600 p-4 rounded-xl transition-all disabled:opacity-50 disabled:hover:bg-slate-50 disabled:hover:text-slate-600 disabled:hover:border-slate-200 disabled:cursor-not-allowed"
                >
                    <Tag className="w-6 h-6" />
                    <span className="text-sm font-medium">Discount</span>
                </button>
                <button
                    onClick={onHoldReceipt}
                    disabled={isCartEmpty}
                    className="flex flex-col items-center justify-center gap-2 bg-slate-50 hover:bg-amber-50 hover:text-amber-600 border border-slate-200 hover:border-amber-200 text-slate-600 p-4 rounded-xl transition-all disabled:opacity-50 disabled:hover:bg-slate-50 disabled:hover:text-slate-600 disabled:hover:border-slate-200 disabled:cursor-not-allowed"
                >
                    <PauseCircle className="w-6 h-6" />
                    <span className="text-sm font-medium">Hold Cart</span>
                </button>
                <button
                    onClick={() => toast.info('Advanced functions not available in demo')}
                    className="flex flex-col items-center justify-center gap-2 bg-slate-50 hover:bg-slate-100 border border-slate-200 text-slate-600 p-4 rounded-xl transition-all"
                >
                    <HelpCircle className="w-6 h-6" />
                    <span className="text-sm font-medium">Other</span>
                </button>
            </div>

            <div className="mt-auto space-y-3">
                <div className="text-center mb-4">
                    <p className="text-sm text-slate-500 font-medium">Amount Due</p>
                    <h2 className="text-4xl font-bold text-blue-600">${grandTotal.toFixed(2)}</h2>
                </div>

                <h3 className="text-sm font-semibold text-slate-400 uppercase tracking-wider mb-2">Payment Methods</h3>

                <button
                    onClick={() => onCheckout('CASH')}
                    disabled={isCartEmpty}
                    className="w-full bg-emerald-500 hover:bg-emerald-600 text-white p-4 rounded-xl font-bold text-lg flex items-center justify-between transition-all disabled:opacity-50 disabled:cursor-not-allowed shadow-sm hover:shadow-emerald-500/25"
                >
                    <span className="flex items-center gap-2">
                        <Banknote className="w-6 h-6" />
                        Cash
                    </span>
                    <span>→</span>
                </button>

                <button
                    onClick={() => onCheckout('CARD')}
                    disabled={isCartEmpty}
                    className="w-full bg-slate-800 hover:bg-slate-900 text-white p-4 rounded-xl font-bold text-lg flex items-center justify-between transition-all disabled:opacity-50 disabled:cursor-not-allowed shadow-sm"
                >
                    <span className="flex items-center gap-2">
                        <CreditCard className="w-6 h-6" />
                        Card
                    </span>
                    <span>→</span>
                </button>
            </div>
        </div>
    );
}
