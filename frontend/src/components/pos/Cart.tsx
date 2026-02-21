import { Minus, Plus, Trash2, User as UserIcon, Tag } from 'lucide-react';
import { usePosStore } from '@/store/posStore';

export default function Cart() {
    const {
        cart,
        customer,
        discount,
        subtotal,
        taxTotal,
        discountTotal,
        grandTotal,
        updateQuantity,
        removeFromCart,
        clearCart
    } = usePosStore();

    if (cart.length === 0) {
        return (
            <div className="flex flex-col h-full bg-white border-r border-slate-200 w-full sm:w-96 min-w-96 p-6">
                <div className="flex-1 flex flex-col items-center justify-center text-slate-400">
                    <div className="w-16 h-16 bg-slate-50 rounded-full flex items-center justify-center mb-4">
                        <ShoppingCart className="w-8 h-8 text-slate-300" />
                    </div>
                    <p className="font-medium text-slate-500">Cart is empty</p>
                    <p className="text-sm mt-1 text-center">Scan a barcode or select a product to start</p>
                </div>
            </div>
        );
    }

    return (
        <div className="flex flex-col h-full bg-white border-r border-slate-200 w-full lg:w-96 min-w-[24rem]">
            {/* Header: Customer & Discount Info */}
            <div className="p-4 border-b border-slate-100 space-y-2">
                <div className="flex items-center justify-between">
                    <h2 className="font-semibold text-slate-800">Current Order</h2>
                    <button
                        onClick={clearCart}
                        className="text-xs font-semibold text-red-500 hover:text-red-600 transition-colors"
                    >
                        Clear All
                    </button>
                </div>

                {customer && (
                    <div className="flex items-center gap-2 text-sm bg-blue-50 text-blue-700 px-3 py-2 rounded-lg">
                        <UserIcon className="w-4 h-4" />
                        <span className="font-medium">{customer.name}</span>
                        <span className="ml-auto text-xs opacity-70">{customer.tier} Tier</span>
                    </div>
                )}
            </div>

            {/* Cart Items */}
            <div className="flex-1 overflow-y-auto min-h-0 custom-scrollbar p-2">
                <div className="space-y-2">
                    {cart.map((item) => (
                        <div key={item.id} className="bg-white border border-slate-100 p-3 rounded-xl hover:shadow-sm transition-all group">
                            <div className="flex justify-between items-start mb-2">
                                <span className="font-medium text-slate-800 text-sm leading-tight pr-4">
                                    {item.name}
                                </span>
                                <span className="font-semibold text-slate-900">
                                    ${item.subtotal.toFixed(2)}
                                </span>
                            </div>

                            <div className="flex items-center justify-between mt-3">
                                <div className="text-xs text-slate-500">
                                    ${item.selling_price.toFixed(2)} / {item.unit}
                                </div>
                                <div className="flex items-center gap-1 bg-slate-50 rounded-lg p-1 border border-slate-200">
                                    <button
                                        onClick={() => updateQuantity(item.id, item.cartQuantity - 1)}
                                        className="w-7 h-7 flex items-center justify-center rounded-md hover:bg-white hover:shadow-sm text-slate-600 transition-all disabled:opacity-50"
                                    >
                                        {item.cartQuantity === 1 ? <Trash2 className="w-4 h-4 text-red-500" /> : <Minus className="w-4 h-4" />}
                                    </button>
                                    <span className="w-8 text-center text-sm font-semibold select-none">
                                        {item.cartQuantity}
                                    </span>
                                    <button
                                        onClick={() => updateQuantity(item.id, item.cartQuantity + 1)}
                                        className="w-7 h-7 flex items-center justify-center rounded-md bg-white shadow-sm text-slate-600 hover:text-blue-600 transition-all"
                                        disabled={item.cartQuantity >= (item.stock_quantity ?? Infinity)}
                                    >
                                        <Plus className="w-4 h-4" />
                                    </button>
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            </div>

            {/* Totals Summary */}
            <div className="bg-slate-50 p-4 border-t border-slate-200 space-y-3">
                <div className="flex justify-between text-sm text-slate-600">
                    <span>Subtotal</span>
                    <span className="font-medium text-slate-900">${subtotal.toFixed(2)}</span>
                </div>

                {discount && (
                    <div className="flex justify-between text-sm text-emerald-600 font-medium bg-emerald-50/50 p-2 -mx-2 rounded-lg">
                        <span className="flex items-center gap-1">
                            <Tag className="w-4 h-4" /> {discount.code}
                        </span>
                        <span>-${discountTotal.toFixed(2)}</span>
                    </div>
                )}

                <div className="flex justify-between text-sm text-slate-600">
                    <span>Tax</span>
                    <span className="font-medium text-slate-900">${taxTotal.toFixed(2)}</span>
                </div>

                <div className="my-2 border-t border-slate-200 border-dashed"></div>

                <div className="flex justify-between items-end">
                    <span className="text-base font-medium text-slate-800">Total</span>
                    <span className="text-3xl font-bold text-slate-900">${grandTotal.toFixed(2)}</span>
                </div>
            </div>
        </div>
    );
}

// Ensure ShoppingCart is imported for the empty state
import { ShoppingCart } from 'lucide-react';
