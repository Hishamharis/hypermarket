export type UserRole = 'SUPERADMIN' | 'MANAGER' | 'STOCK_CLERK' | 'CASHIER';

export interface User {
    id: string;
    username: string;
    email: string;
    full_name: string;
    role: UserRole;
    is_active: boolean;
    branch_id: string | null;
    created_at: string;
    updated_at: string;
    last_login: string | null;
}

export interface AuthResponse {
    access_token: string;
    token_type: string;
    user: User;
}

export interface LoginCredentials {
    username: string;
    password: string;
}

export interface PaginatedResponse<T> {
    items: T[];
    total: number;
    page: number;
    limit: number;
    pages: number;
}

export interface Category {
    id: string;
    name: string;
    parent_id: string | null;
    created_at: string;
    updated_at: string;
}

export interface Supplier {
    id: string;
    name: string;
    contact_name: string | null;
    email: string | null;
    phone: string | null;
    address: string | null;
    payment_terms: string | null;
    lead_time_days: number | null;
}

export interface Product {
    id: string;
    category_id: string;
    supplier_id: string | null;
    name: string;
    sku: string;
    barcode: string;
    description: string | null;
    unit: string;
    cost_price: number;
    selling_price: number;
    tax_rate: number;
    image_url: string | null;
    is_active: boolean;
    created_at: string;
    updated_at: string;
    // from ProductWithStock
    stock_quantity?: number;
    reorder_level?: number;
    category_name?: string;
    supplier_name?: string;
    category?: Category;
    supplier?: Supplier;
}

export interface Customer {
    id: string;
    name: string;
    phone: string;
    email: string | null;
    loyalty_points: number;
    total_lifetime_spend: number;
    tier: string;
    notes: string | null;
    created_at: string;
}

export interface Discount {
    id: string;
    code: string;
    name: string;
    type: 'PERCENTAGE' | 'FIXED_AMOUNT' | 'CATEGORY_WIDE';
    value: number;
    is_valid?: boolean;
    message?: string;
}
