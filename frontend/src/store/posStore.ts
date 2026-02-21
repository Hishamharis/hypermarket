import { create } from 'zustand';
import { Product, Customer, Discount } from '@/types';

export interface CartItem extends Product {
    cartQuantity: number;
    subtotal: number;
}

interface PosState {
    cart: CartItem[];
    customer: Customer | null;
    discount: Discount | null;

    // Totals
    subtotal: number;
    taxTotal: number;
    discountTotal: number;
    grandTotal: number;

    // Actions
    addToCart: (product: Product, quantity?: number) => void;
    removeFromCart: (productId: string) => void;
    updateQuantity: (productId: string, quantity: number) => void;
    clearCart: () => void;

    setCustomer: (customer: Customer | null) => void;
    setDiscount: (discount: Discount | null) => void;
}

const calculateTotals = (cart: CartItem[], discount: Discount | null) => {
    const subtotal = cart.reduce((sum, item) => sum + item.subtotal, 0);

    let discountTotal = 0;
    if (discount) {
        if (discount.type === 'PERCENTAGE') {
            discountTotal = subtotal * (discount.value / 100);
        } else if (discount.type === 'FIXED_AMOUNT') {
            discountTotal = discount.value;
        }
        // Simplified category-wide discount logic for frontend store demo purposes.
        // Backend handles exact calculation.
    }

    // Assuming a flat tax rate based on items or global for now, 
    // real implementation usually calculates tax per item. 
    // Let's use item.tax_rate for accuracy.
    const taxTotal = cart.reduce((sum, item) => {
        const itemTax = (item.selling_price * item.cartQuantity) * (item.tax_rate / 100);
        return sum + itemTax;
    }, 0);

    const grandTotal = subtotal - discountTotal + taxTotal;

    return { subtotal, taxTotal, discountTotal, grandTotal: Math.max(0, grandTotal) };
};

export const usePosStore = create<PosState>((set: any) => ({
    cart: [],
    customer: null,
    discount: null,

    subtotal: 0,
    taxTotal: 0,
    discountTotal: 0,
    grandTotal: 0,

    addToCart: (product: Product, quantity = 1) => {
        set((state: PosState) => {
            const existingItem = state.cart.find((item) => item.id === product.id);
            let newCart;

            if (existingItem) {
                newCart = state.cart.map((item) =>
                    item.id === product.id
                        ? { ...item, cartQuantity: item.cartQuantity + quantity, subtotal: (item.cartQuantity + quantity) * item.selling_price }
                        : item
                );
            } else {
                newCart = [...state.cart, { ...product, cartQuantity: quantity, subtotal: quantity * product.selling_price }];
            }

            return { cart: newCart, ...calculateTotals(newCart, state.discount) };
        });
    },

    removeFromCart: (productId: string) => {
        set((state: PosState) => {
            const newCart = state.cart.filter((item) => item.id !== productId);
            return { cart: newCart, ...calculateTotals(newCart, state.discount) };
        });
    },

    updateQuantity: (productId: string, quantity: number) => {
        set((state: PosState) => {
            if (quantity <= 0) {
                const newCart = state.cart.filter((item) => item.id !== productId);
                return { cart: newCart, ...calculateTotals(newCart, state.discount) };
            }
            const newCart = state.cart.map((item) =>
                item.id === productId
                    ? { ...item, cartQuantity: quantity, subtotal: quantity * item.selling_price }
                    : item
            );
            return { cart: newCart, ...calculateTotals(newCart, state.discount) };
        });
    },

    clearCart: () => {
        set({ cart: [], subtotal: 0, taxTotal: 0, discountTotal: 0, grandTotal: 0, customer: null, discount: null });
    },

    setCustomer: (customer: Customer | null) => set({ customer }),

    setDiscount: (discount: Discount | null) => {
        set((state: PosState) => ({ discount, ...calculateTotals(state.cart, discount) }));
    }
}));
