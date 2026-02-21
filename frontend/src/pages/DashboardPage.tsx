import { useState, useEffect } from "react";
import { useAuthStore } from "@/store/authStore";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DollarSign, ShoppingCart, Package, Users, TrendingUp, Presentation, AlertOctagon } from "lucide-react";
import { api } from "@/api/axios";
import { toast } from "sonner";
import {
    AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, ResponsiveContainer,
    BarChart, Bar
} from 'recharts';

interface DashboardData {
    today_revenue: number;
    yesterday_revenue: number;
    revenue_change_pct: number;
    today_sales_count: number;
    avg_cart_value: number;
    top_products: { product: string; quantity_sold: number; revenue: number }[];
    hourly_trend: { hour: number; revenue: number; sales_count: number }[];
    low_stock_count: number;
    customer_count: number;
    active_sessions: number;
}

export default function DashboardPage() {
    const { user } = useAuthStore();
    const [data, setData] = useState<DashboardData | null>(null);
    const [isLoading, setIsLoading] = useState(true);

    useEffect(() => {
        const fetchDashboardData = async () => {
            try {
                const res = await api.get('/api/reports/dashboard');
                setData(res.data);
            } catch (error) {
                toast.error("Failed to load dashboard data");
            } finally {
                setIsLoading(false);
            }
        };

        if (user) {
            fetchDashboardData();
            // Optional: Set up polling every 60 seconds
            const interval = setInterval(fetchDashboardData, 60000);
            return () => clearInterval(interval);
        }
    }, [user]);

    if (!user) return null;

    if (isLoading || !data) {
        return (
            <div className="flex justify-center items-center h-full min-h-[50vh]">
                <div className="w-8 h-8 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
            </div>
        );
    }

    // Format hourly data for the chart
    const formattedHourlyTrend = data.hourly_trend.map(item => ({
        time: `${item.hour.toString().padStart(2, '0')}:00`,
        revenue: item.revenue,
        sales: item.sales_count
    }));

    return (
        <div className="space-y-6">
            <div className="flex items-center justify-between">
                <h2 className="text-3xl font-bold tracking-tight">Overview</h2>
                <div className="text-sm text-slate-500 font-medium">
                    Last updated: {new Date().toLocaleTimeString()}
                </div>
            </div>

            {/* KPI Cards */}
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Today's Revenue</CardTitle>
                        <DollarSign className="h-4 w-4 text-blue-500" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">${data.today_revenue.toFixed(2)}</div>
                        <p className={`text-xs flex items-center mt-1 font-medium ${data.revenue_change_pct >= 0 ? 'text-emerald-500' : 'text-red-500'}`}>
                            {data.revenue_change_pct >= 0 ? '+' : ''}{data.revenue_change_pct}% from yesterday
                            <TrendingUp className={`w-3 h-3 ml-1 ${data.revenue_change_pct < 0 ? 'transform rotate-180' : ''}`} />
                        </p>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Sales Completed</CardTitle>
                        <ShoppingCart className="h-4 w-4 text-emerald-500" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{data.today_sales_count}</div>
                        <p className="text-xs text-muted-foreground mt-1">
                            Avg cart value: ${data.avg_cart_value.toFixed(2)}
                        </p>
                    </CardContent>
                </Card>
                <Card className={data.low_stock_count > 0 ? 'border-amber-200 bg-amber-50/30' : ''}>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium text-slate-800">Low Stock Items</CardTitle>
                        <AlertOctagon className={`h-4 w-4 ${data.low_stock_count > 0 ? 'text-amber-500' : 'text-slate-400'}`} />
                    </CardHeader>
                    <CardContent>
                        <div className={`text-2xl font-bold ${data.low_stock_count > 0 ? 'text-amber-600' : 'text-slate-800'}`}>
                            {data.low_stock_count}
                        </div>
                        <p className="text-xs text-muted-foreground mt-1">
                            {data.low_stock_count > 0 ? 'Requires immediate attention' : 'All stocks optimal'}
                        </p>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Active Registers</CardTitle>
                        <Presentation className="h-4 w-4 text-indigo-500" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{data.active_sessions}</div>
                        <p className="text-xs text-muted-foreground mt-1">
                            Open POS sessions right now
                        </p>
                    </CardContent>
                </Card>
            </div>

            {/* Charts Section */}
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-7">
                <Card className="col-span-4">
                    <CardHeader>
                        <CardTitle className="text-slate-800">Today's Hourly Trend</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="h-[300px] w-full">
                            {formattedHourlyTrend.length > 0 ? (
                                <ResponsiveContainer width="100%" height="100%">
                                    <AreaChart data={formattedHourlyTrend} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                                        <defs>
                                            <linearGradient id="colorRevenue" x1="0" y1="0" x2="0" y2="1">
                                                <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                                                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                                            </linearGradient>
                                        </defs>
                                        <XAxis dataKey="time" stroke="#94a3b8" fontSize={12} tickLine={false} axisLine={false} />
                                        <YAxis stroke="#94a3b8" fontSize={12} tickLine={false} axisLine={false} tickFormatter={(value) => `$${value}`} />
                                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                                        <RechartsTooltip
                                            formatter={(value: number) => [`$${value.toFixed(2)}`, 'Revenue']}
                                            contentStyle={{ borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
                                        />
                                        <Area type="monotone" dataKey="revenue" stroke="#3b82f6" strokeWidth={3} fillOpacity={1} fill="url(#colorRevenue)" />
                                    </AreaChart>
                                </ResponsiveContainer>
                            ) : (
                                <div className="h-full w-full flex items-center justify-center text-slate-400 bg-slate-50 rounded-xl border border-dashed border-slate-200">
                                    No sales data yet today
                                </div>
                            )}
                        </div>
                    </CardContent>
                </Card>

                <Card className="col-span-3">
                    <CardHeader>
                        <CardTitle className="text-slate-800">Top Selling Products</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="space-y-6">
                            {data.top_products.length > 0 ? data.top_products.map((item, i) => (
                                <div key={i} className="flex items-center">
                                    <div className="flex items-center justify-center w-8 h-8 rounded-full bg-blue-100 text-blue-600 font-bold text-sm mr-4">
                                        {i + 1}
                                    </div>
                                    <div className="space-y-1 flex-1 min-w-0">
                                        <p className="text-sm font-semibold leading-none truncate">{item.product}</p>
                                        <p className="text-xs text-slate-500">{item.quantity_sold} units sold</p>
                                    </div>
                                    <div className="ml-auto font-bold text-slate-900">
                                        ${item.revenue.toFixed(2)}
                                    </div>
                                </div>
                            )) : (
                                <div className="h-[250px] flex items-center justify-center text-slate-400">
                                    No products sold today
                                </div>
                            )}
                        </div>
                    </CardContent>
                </Card>
            </div>

            {/* Secondary KPIs */}
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                <Card>
                    <CardHeader className="flex flex-row items-center justify-between pb-2">
                        <CardTitle className="text-sm font-medium">Total Registered Customers</CardTitle>
                        <Users className="h-4 w-4 text-purple-500" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{data.customer_count}</div>
                        <p className="text-xs text-muted-foreground mt-1">In loyalty program</p>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader className="flex flex-row items-center justify-between pb-2">
                        <CardTitle className="text-sm font-medium">Fast Moving Items</CardTitle>
                        <Package className="h-4 w-4 text-orange-500" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{data.top_products.length}</div>
                        <p className="text-xs text-muted-foreground mt-1">Trending products today</p>
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}
