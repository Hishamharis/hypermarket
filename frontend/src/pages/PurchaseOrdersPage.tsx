import { useState, useEffect } from "react";
import { Plus, Search, Eye, FileText, CheckCircle, XCircle, Truck } from "lucide-react";
import { useForm, useFieldArray, Controller } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { format } from "date-fns";

import { api } from "@/api/axios";
import { Product, Supplier } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from "@/components/ui/table";
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "@/components/ui/select";

// Types for PO (locally defined until moved to global types)
interface POItem {
    id: string;
    product_id: string;
    quantity_ordered: number;
    cost_price_at_time: number;
    quantity_received: number;
}

interface PurchaseOrder {
    id: string;
    po_number: string;
    supplier_id: string;
    status: "DRAFT" | "PENDING" | "SENT" | "PARTIAL" | "COMPLETED" | "CANCELLED";
    total_amount: number;
    expected_at: string | null;
    created_at: string;
    items: POItem[];
    supplier?: Supplier; // Join needed or fetch separately
}

// Form Schema
const poSchema = z.object({
    supplier_id: z.string().min(1, "Supplier is required"),
    notes: z.string().optional(),
    expected_at: z.string().optional(),
    items: z.array(z.object({
        product_id: z.string().min(1, "Product is required"),
        quantity_ordered: z.coerce.number().min(1, "Quantity must be at least 1"),
        cost_price_at_time: z.coerce.number().min(0, "Cost must be positive"),
    })).min(1, "At least one item is required"),
});

type POFormValues = z.infer<typeof poSchema>;

export default function PurchaseOrdersPage() {
    const [orders, setOrders] = useState<PurchaseOrder[]>([]);
    const [suppliers, setSuppliers] = useState<Supplier[]>([]);
    const [products, setProducts] = useState<Product[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [isDialogOpen, setIsDialogOpen] = useState(false);
    const [isSubmitting, setIsSubmitting] = useState(false);

    const form = useForm<POFormValues>({
        resolver: zodResolver(poSchema),
        defaultValues: {
            items: [{ quantity_ordered: 1, cost_price_at_time: 0 }],
        },
    });

    const { fields, append, remove } = useFieldArray({
        control: form.control,
        name: "items",
    });

    const fetchData = async () => {
        try {
            setIsLoading(true);
            const [poRes, supRes, prodRes] = await Promise.all([
                api.get("/api/purchases"),
                api.get("/api/suppliers"),
                api.get("/api/products"),
            ]);

            const poData = Array.isArray(poRes.data) ? poRes.data : poRes.data.items || [];
            // Enrich POs with supplier details locally if backend doesn't join (it does check logic later)
            // Assuming backend returns supplier_id but frontend needs name. 
            // Actually backend route likely returns POOut which has supplier_id only. We map it here.

            const supData = Array.isArray(supRes.data) ? supRes.data : supRes.data.items || [];
            const prodData = Array.isArray(prodRes.data) ? prodRes.data : prodRes.data.items || [];

            setOrders(poData);
            setSuppliers(supData);
            setProducts(prodData);
        } catch (error) {
            toast.error("Failed to load purchase orders");
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        fetchData();
    }, []);

    const onSubmit = async (data: POFormValues) => {
        setIsSubmitting(true);
        try {
            const payload = {
                ...data,
                expected_at: data.expected_at ? new Date(data.expected_at).toISOString() : null,
            };

            await api.post("/api/purchases", payload);
            toast.success("Purchase Order created");
            setIsDialogOpen(false);
            form.reset();
            fetchData();
        } catch (error: any) {
            toast.error(error.response?.data?.detail || "Failed to create PO");
        } finally {
            setIsSubmitting(false);
        }
    };

    // Helper to get supplier name
    const getSupplierName = (id: string) => suppliers.find(s => s.id === id)?.name || "Unknown";

    const getStatusBadge = (status: string) => {
        switch (status) {
            case "COMPLETED": return <Badge variant="success">Completed</Badge>;
            case "PENDING": return <Badge variant="warning">Pending</Badge>;
            case "CANCELLED": return <Badge variant="destructive">Cancelled</Badge>;
            default: return <Badge variant="secondary">{status}</Badge>;
        }
    };

    // Watch product selection to auto-fill cost
    const watchItems = form.watch("items");
    useEffect(() => {
        watchItems.forEach((item, index) => {
            if (item.product_id && item.cost_price_at_time === 0) {
                const prod = products.find(p => p.id === item.product_id);
                if (prod) {
                    form.setValue(`items.${index}.cost_price_at_time`, prod.cost || 0);
                }
            }
        });
    }, [watchItems, products, form]);


    return (
        <div className="space-y-6">
            <div className="flex items-center justify-between">
                <div>
                    <h2 className="text-3xl font-bold tracking-tight">Purchase Orders</h2>
                    <p className="text-muted-foreground">
                        Manage orders to suppliers and stock receipts.
                    </p>
                </div>
                <Button onClick={() => setIsDialogOpen(true)}>
                    <Plus className="mr-2 h-4 w-4" /> New PO
                </Button>
            </div>

            <div className="rounded-md border bg-card">
                <Table>
                    <TableHeader>
                        <TableRow>
                            <TableHead>PO Number</TableHead>
                            <TableHead>Supplier</TableHead>
                            <TableHead>Expected Date</TableHead>
                            <TableHead>Total Amount</TableHead>
                            <TableHead>Status</TableHead>
                            <TableHead className="w-[100px]">Actions</TableHead>
                        </TableRow>
                    </TableHeader>
                    <TableBody>
                        {isLoading ? (
                            <TableRow>
                                <TableCell colSpan={6} className="h-24 text-center">Loading POs...</TableCell>
                            </TableRow>
                        ) : orders.length === 0 ? (
                            <TableRow>
                                <TableCell colSpan={6} className="h-24 text-center">No purchase orders found.</TableCell>
                            </TableRow>
                        ) : (
                            orders.map((po) => (
                                <TableRow key={po.id}>
                                    <TableCell className="font-medium">{po.po_number}</TableCell>
                                    <TableCell>{getSupplierName(po.supplier_id)}</TableCell>
                                    <TableCell>{po.expected_at ? format(new Date(po.expected_at), "PP") : "-"}</TableCell>
                                    <TableCell>${po.total_amount.toFixed(2)}</TableCell>
                                    <TableCell>{getStatusBadge(po.status)}</TableCell>
                                    <TableCell>
                                        <Button variant="ghost" size="sm">
                                            <Eye className="h-4 w-4 mr-2" /> View
                                        </Button>
                                    </TableCell>
                                </TableRow>
                            ))
                        )}
                    </TableBody>
                </Table>
            </div>

            <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
                <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
                    <DialogHeader>
                        <DialogTitle>Create Purchase Order</DialogTitle>
                        <DialogDescription>Create a new order for restocking.</DialogDescription>
                    </DialogHeader>

                    <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4 py-4">
                        <div className="grid grid-cols-2 gap-4">
                            <div className="space-y-2">
                                <Label>Supplier</Label>
                                <Controller
                                    name="supplier_id"
                                    control={form.control}
                                    render={({ field }) => (
                                        <Select onValueChange={field.onChange} defaultValue={field.value}>
                                            <SelectTrigger>
                                                <SelectValue placeholder="Select supplier" />
                                            </SelectTrigger>
                                            <SelectContent>
                                                {suppliers.map((sup) => (
                                                    <SelectItem key={sup.id} value={sup.id}>
                                                        {sup.name}
                                                    </SelectItem>
                                                ))}
                                            </SelectContent>
                                        </Select>
                                    )}
                                />
                                {form.formState.errors.supplier_id && <p className="text-xs text-red-500">{form.formState.errors.supplier_id.message}</p>}
                            </div>
                            <div className="space-y-2">
                                <Label>Expected Date</Label>
                                <Input type="date" {...form.register("expected_at")} />
                            </div>
                        </div>

                        <div className="space-y-2">
                            <Label>Order Items</Label>
                            <div className="border rounded-md p-4 space-y-4">
                                {fields.map((field, index) => (
                                    <div key={field.id} className="grid grid-cols-12 gap-2 items-end">
                                        <div className="col-span-5 space-y-1">
                                            <Label className="text-xs">Product</Label>
                                            <Controller
                                                name={`items.${index}.product_id`}
                                                control={form.control}
                                                render={({ field }) => (
                                                    <Select onValueChange={field.onChange} defaultValue={field.value}>
                                                        <SelectTrigger className="h-9">
                                                            <SelectValue placeholder="Select product" />
                                                        </SelectTrigger>
                                                        <SelectContent>
                                                            {products.map((p) => (
                                                                <SelectItem key={p.id} value={p.id}>
                                                                    {p.name} ({p.sku})
                                                                </SelectItem>
                                                            ))}
                                                        </SelectContent>
                                                    </Select>
                                                )}
                                            />
                                        </div>
                                        <div className="col-span-3 space-y-1">
                                            <Label className="text-xs">Quantity</Label>
                                            <Input type="number" className="h-9" {...form.register(`items.${index}.quantity_ordered`)} />
                                        </div>
                                        <div className="col-span-3 space-y-1">
                                            <Label className="text-xs">Unit Cost</Label>
                                            <Input type="number" step="0.01" className="h-9" {...form.register(`items.${index}.cost_price_at_time`)} />
                                        </div>
                                        <div className="col-span-1 pb-1">
                                            <Button type="button" variant="ghost" size="sm" onClick={() => remove(index)}>
                                                <XCircle className="h-4 w-4 text-red-500" />
                                            </Button>
                                        </div>
                                    </div>
                                ))}
                                <Button type="button" variant="outline" size="sm" onClick={() => append({ product_id: "", quantity_ordered: 1, cost_price_at_time: 0 })}>
                                    <Plus className="h-4 w-4 mr-2" /> Add Item
                                </Button>
                            </div>
                            {form.formState.errors.items && <p className="text-xs text-red-500">{form.formState.errors.items.message}</p>}
                        </div>

                        <div className="space-y-2">
                            <Label>Notes</Label>
                            <Input {...form.register("notes")} placeholder="Optional notes regarding this order" />
                        </div>

                        <DialogFooter>
                            <Button type="button" variant="outline" onClick={() => setIsDialogOpen(false)}>Cancel</Button>
                            <Button type="submit" disabled={isSubmitting}>
                                {isSubmitting ? "Creating..." : "Create PO"}
                            </Button>
                        </DialogFooter>
                    </form>
                </DialogContent>
            </Dialog>
        </div>
    );
}
