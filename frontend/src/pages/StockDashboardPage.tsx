import { useState, useEffect } from "react";
import {
    BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
    PieChart, Pie, Cell
} from "recharts";
import { AlertTriangle, Package, DollarSign, TrendingUp } from "lucide-react";

import { api } from "@/api/axios";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from "@/components/ui/table";

export default function StockDashboardPage() {
    const [valuation, setValuation] = useState<any[]>([]);
    const [lowStockProducts, setLowStockProducts] = useState<any[]>([]);
    const [kpis, setKpis] = useState({
        totalValue: 0,
        totalItems: 0,
        lowStockCount: 0,
        potentialProfit: 0,
    });
    const [isLoading, setIsLoading] = useState(true);

    useEffect(() => {
        const fetchData = async () => {
            try {
                setIsLoading(true);
                const [valRes, lowStockRes] = await Promise.all([
                    api.get("/api/inventory/valuation"),
                    api.get("/api/products?low_stock=true&limit=10"),
                ]);

                const valData = valRes.data || [];
                const lowData = lowStockRes.data.items || [];

                // Calculate KPIs
                const totalValue = valData.reduce((acc: number, item: any) => acc + Number(item.value_at_retail || 0), 0);
                const totalCost = valData.reduce((acc: number, item: any) => acc + Number(item.value_at_cost || 0), 0);
                const totalItems = valData.reduce((acc: number, item: any) => acc + Number(item.quantity || 0), 0);

                setValuation(valData);
                setLowStockProducts(lowData);
                setKpis({
                    totalValue,
                    totalItems,
                    lowStockCount: lowData.length, // Should be total count from API meta, but list len is ok for now
                    potentialProfit: totalValue - totalCost,
                });

            } catch (error) {
                console.error("Failed to load dashboard data", error);
            } finally {
                setIsLoading(false);
            }
        };

        fetchData();
    }, []);

    // Top 5 High Value Items for Chart
    const topValueItems = [...valuation]
        .sort((a, b) => b.value_at_retail - a.value_at_retail)
        .slice(0, 5)
        .map(item => ({
            name: item.product_name,
            value: item.value_at_retail
        }));

    const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#8884d8'];

    return (
        <div className="space-y-6">
            <h2 className="text-3xl font-bold tracking-tight">Stock Dashboard</h2>

            {/* KPIs */}
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Total Terminals Value</CardTitle>
                        <DollarSign className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">${kpis.totalValue.toLocaleString()}</div>
                        <p className="text-xs text-muted-foreground">Retail value of current stock</p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Potential Profit</CardTitle>
                        <TrendingUp className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold text-green-600">+${kpis.potentialProfit.toLocaleString()}</div>
                        <p className="text-xs text-muted-foreground">Projected margin</p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Total Items</CardTitle>
                        <Package className="h-4 w-4 text-muted-foreground" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{kpis.totalItems.toLocaleString()}</div>
                        <p className="text-xs text-muted-foreground">Units in stock</p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                        <CardTitle className="text-sm font-medium">Low Stock Alerts</CardTitle>
                        <AlertTriangle className="h-4 w-4 text-destructive" />
                    </CardHeader>
                    <CardContent>
                        <div className="text-2xl font-bold">{kpis.lowStockCount}</div>
                        <p className="text-xs text-muted-foreground">Products below reorder level</p>
                    </CardContent>
                </Card>
            </div>

            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-7">

                {/* Charts */}
                <Card className="col-span-4">
                    <CardHeader>
                        <CardTitle>Top Value Products</CardTitle>
                    </CardHeader>
                    <CardContent className="pl-2">
                        <div className="h-[300px] w-full">
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart data={topValueItems}>
                                    <CartesianGrid strokeDasharray="3 3" />
                                    <XAxis dataKey="name" fontSize={12} tickLine={false} axisLine={false} />
                                    <YAxis fontSize={12} tickLine={false} axisLine={false} tickFormatter={(value) => `$${value}`} />
                                    <Tooltip formatter={(value) => [`$${Number(value).toLocaleString()}`, 'Value']} />
                                    <Bar dataKey="value" fill="#adfa1d" radius={[4, 4, 0, 0]} />
                                </BarChart>
                            </ResponsiveContainer>
                        </div>
                    </CardContent>
                </Card>

                {/* Recent Low Stock */}
                <Card className="col-span-3">
                    <CardHeader>
                        <CardTitle>Low Stock Alerts</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <Table>
                            <TableHeader>
                                <TableRow>
                                    <TableHead>Product</TableHead>
                                    <TableHead className="text-right">Stock</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {lowStockProducts.slice(0, 5).map((p: any) => (
                                    <TableRow key={p.id}>
                                        <TableCell>
                                            <div className="font-medium">{p.name}</div>
                                            <div className="text-xs text-muted-foreground">{p.sku}</div>
                                        </TableCell>
                                        <TableCell className="text-right text-destructive font-bold">
                                            {p.stock_quantity} / {p.reorder_level}
                                        </TableCell>
                                    </TableRow>
                                ))}
                                {lowStockProducts.length === 0 && (
                                    <TableRow>
                                        <TableCell colSpan={2} className="text-center text-muted-foreground">All stock levels healthy.</TableCell>
                                    </TableRow>
                                )}
                            </TableBody>
                        </Table>
                    </CardContent>
                </Card>

            </div>
        </div>
    );
}
