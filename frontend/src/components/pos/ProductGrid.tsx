import { useState, useEffect } from 'react';
import { Search, Loader2 } from 'lucide-react';
import { api } from '@/api/axios';
import { Product, Category } from '@/types';
import { usePosStore } from '@/store/posStore';
import { toast } from 'sonner';

export default function ProductGrid() {
    const [products, setProducts] = useState<Product[]>([]);
    const [categories, setCategories] = useState<Category[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [searchQuery, setSearchQuery] = useState('');
    const [selectedCategory, setSelectedCategory] = useState<string | null>(null);

    const { addToCart } = usePosStore();

    useEffect(() => {
        const fetchData = async () => {
            try {
                const [productsRes, categoriesRes] = await Promise.all([
                    api.get('/api/products', { params: { limit: 100 } }),
                    api.get('/api/categories', { params: { limit: 100 } })
                ]);
                setProducts(productsRes.data.items || []);
                setCategories(categoriesRes.data.items || []);
            } catch (error) {
                toast.error('Failed to load products');
            } finally {
                setIsLoading(false);
            }
        };
        fetchData();
    }, []);

    const filteredProducts = products.filter(product => {
        const matchesSearch = product.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
            product.barcode.includes(searchQuery);
        const matchesCategory = selectedCategory ? product.category_id === selectedCategory : true;
        return matchesSearch && matchesCategory && product.is_active;
    });

    if (isLoading) {
        return (
            <div className="flex-1 flex items-center justify-center bg-slate-50">
                <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
            </div>
        );
    }

    return (
        <div className="flex flex-col h-full bg-slate-50 p-4">
            {/* Search and Filter */}
            <div className="flex gap-3 mb-4">
                <div className="relative flex-1">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 w-5 h-5" />
                    <input
                        type="text"
                        placeholder="Search product or scan barcode..."
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        className="w-full pl-10 pr-4 py-2.5 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500 transition-all shadow-sm"
                        autoFocus
                    />
                </div>
                <select
                    value={selectedCategory || ''}
                    onChange={(e) => setSelectedCategory(e.target.value || null)}
                    className="px-4 py-2.5 bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500 shadow-sm outline-none"
                >
                    <option value="">All Categories</option>
                    {categories.map(cat => (
                        <option key={cat.id} value={cat.id}>{cat.name}</option>
                    ))}
                </select>
            </div>

            {/* Product Grid */}
            <div className="flex-1 overflow-y-auto min-h-0 pr-2 custom-scrollbar">
                <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 pb-4">
                    {filteredProducts.map(product => (
                        <button
                            key={product.id}
                            onClick={() => addToCart(product)}
                            className="flex flex-col text-left bg-white border border-slate-200 rounded-xl p-4 hover:border-blue-400 hover:shadow-md transition-all group relative overflow-hidden"
                            disabled={(product.stock_quantity ?? 0) <= 0}
                        >
                            <div className="flex-1 mb-3">
                                <h3 className="font-semibold text-slate-800 line-clamp-2 leading-tight group-hover:text-blue-600 transition-colors">
                                    {product.name}
                                </h3>
                                <p className="text-xs text-slate-500 mt-1">{product.barcode || product.sku}</p>
                            </div>
                            <div className="flex items-end justify-between w-full mt-auto">
                                <div className="space-y-0.5">
                                    <p className="text-lg font-bold text-slate-900">${product.selling_price.toFixed(2)}</p>
                                    <p className="text-xs font-medium text-slate-500 bg-slate-100 px-1.5 py-0.5 rounded w-fit">
                                        Per {product.unit}
                                    </p>
                                </div>
                                <div className={`text-xs font-medium px-2 py-1 rounded-full ${(product.stock_quantity ?? 0) > 10
                                    ? 'bg-emerald-100 text-emerald-700'
                                    : (product.stock_quantity ?? 0) > 0
                                        ? 'bg-amber-100 text-amber-700'
                                        : 'bg-red-100 text-red-700'
                                    }`}>
                                    {(product.stock_quantity ?? 0) > 0 ? `${product.stock_quantity} in stock` : 'Out of stock'}
                                </div>
                            </div>

                            {/* Out of stock overlay */}
                            {(product.stock_quantity ?? 0) <= 0 && (
                                <div className="absolute inset-0 bg-white/60 backdrop-blur-[1px] flex items-center justify-center">
                                    <span className="bg-red-500 text-white text-xs font-bold px-3 py-1.5 rounded-full shadow-lg transform -rotate-12">
                                        OUT OF STOCK
                                    </span>
                                </div>
                            )}
                        </button>
                    ))}

                    {filteredProducts.length === 0 && (
                        <div className="col-span-full py-12 text-center text-slate-500 bg-white rounded-xl border border-dashed border-slate-300">
                            No products found matching your search.
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
