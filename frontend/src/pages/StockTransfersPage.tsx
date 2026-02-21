import { useState, useEffect } from "react";
import { Plus, Search, Eye, ArrowRight, Truck, Trash2 } from "lucide-react";
import { useForm, useFieldArray, Controller } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { format } from "date-fns";

import { api } from "@/api/axios";
import { Product } from "@/types";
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
import { cn } from "@/lib/utils";

// Local types until moved
interface Branch {
    id: string;
    name: string;
    is_active: boolean;
}

interface TransferItem {
    product_id: string;
    quantity: number;
}

interface StockTransfer {
    id: string;
    from_branch_id: string;
    to_branch_id: string;
    status: "PENDING" | "APPROVED" | "COMPLETED" | "REJECTED";
    created_at: string;
    items: TransferItem[];
    notes?: string;
}

// Form Schema
const transferSchema = z.object({
    from_branch_id: z.string().min(1, "Source branch is required"),
    to_branch_id: z.string().min(1, "Destination branch is required"),
    notes: z.string().optional(),
    items: z.array(z.object({
        product_id: z.string().min(1, "Product is required"),
        quantity: z.coerce.number().min(1, "Quantity must be at least 1"),
    })).min(1, "At least one item is required"),
}).refine(data => data.from_branch_id !== data.to_branch_id, {
    message: "Source and destination branches must be different",
    path: ["to_branch_id"],
});

type TransferFormValues = z.infer<typeof transferSchema>;

export default function StockTransfersPage() {
    const [transfers, setTransfers] = useState<StockTransfer[]>([]);
    const [branches, setBranches] = useState<Branch[]>([]);
    const [products, setProducts] = useState<Product[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [isDialogOpen, setIsDialogOpen] = useState(false);
    const [isSubmitting, setIsSubmitting] = useState(false);

    const form = useForm<TransferFormValues>({
        resolver: zodResolver(transferSchema),
        defaultValues: {
            items: [{ quantity: 1 }],
        },
    });

    const { fields, append, remove } = useFieldArray({
        control: form.control,
        name: "items",
    });

    const fetchData = async () => {
        try {
            setIsLoading(true);
            const [transRes, branchRes, prodRes] = await Promise.all([
                api.get("/api/transfers"),
                api.get("/api/branches"),
                api.get("/api/products"),
            ]);

            const transData = Array.isArray(transRes.data) ? transRes.data : transRes.data.items || [];
            const branchData = Array.isArray(branchRes.data) ? branchRes.data : branchRes.data.items || [];
            const prodData = Array.isArray(prodRes.data) ? prodRes.data : prodRes.data.items || [];

            setTransfers(transData);
            setBranches(branchData);
            setProducts(prodData);
        } catch (error) {
            toast.error("Failed to load transfers data");
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        fetchData();
    }, []);

    const onSubmit = async (data: TransferFormValues) => {
        setIsSubmitting(true);
        try {
            await api.post("/api/transfers", data);
            toast.success("Transfer request created");
            setIsDialogOpen(false);
            form.reset();
            fetchData();
        } catch (error: any) {
            toast.error(error.response?.data?.detail || "Failed to create transfer");
        } finally {
            setIsSubmitting(false);
        }
    };

    const getBranchName = (id: string) => branches.find(b => b.id === id)?.name || "Unknown";

    const getStatusBadge = (status: string) => {
        switch (status) {
            case "COMPLETED": return <Badge variant="success">Completed</Badge>;
            case "APPROVED": return <Badge variant="default">Approved</Badge>;
            case "REJECTED": return <Badge variant="destructive">Rejected</Badge>;
            default: return <Badge variant="warning">Pending</Badge>;
        }
    };

    return (
        <div className="space-y-6">
            <div className="flex items-center justify-between">
                <div>
                    <h2 className="text-3xl font-bold tracking-tight">Stock Transfers</h2>
                    <p className="text-muted-foreground">
                        Move inventory between branches.
                    </p>
                </div>
                <Button onClick={() => setIsDialogOpen(true)}>
                    <Plus className="mr-2 h-4 w-4" /> Request Transfer
                </Button>
            </div>

            <div className="rounded-md border bg-card">
                <Table>
                    <TableHeader>
                        <TableRow>
                            <TableHead>From Location</TableHead>
                            <TableHead>To Location</TableHead>
                            <TableHead>Items</TableHead>
                            <TableHead>Requested Date</TableHead>
                            <TableHead>Status</TableHead>
                            <TableHead className="w-[100px]">Actions</TableHead>
                        </TableRow>
                    </TableHeader>
                    <TableBody>
                        {isLoading ? (
                            <TableRow>
                                <TableCell colSpan={6} className="h-24 text-center">Loading transfers...</TableCell>
                            </TableRow>
                        ) : transfers.length === 0 ? (
                            <TableRow>
                                <TableCell colSpan={6} className="h-24 text-center">No transfers found.</TableCell>
                            </TableRow>
                        ) : (
                            transfers.map((transfer) => (
                                <TableRow key={transfer.id}>
                                    <TableCell className="font-medium">{getBranchName(transfer.from_branch_id)}</TableCell>
                                    <TableCell>
                                        <div className="flex items-center">
                                            <ArrowRight className="h-3 w-3 mr-2 text-muted-foreground" />
                                            {getBranchName(transfer.to_branch_id)}
                                        </div>
                                    </TableCell>
                                    <TableCell>{transfer.items.length} items</TableCell>
                                    <TableCell>{format(new Date(transfer.created_at), "PP")}</TableCell>
                                    <TableCell>{getStatusBadge(transfer.status)}</TableCell>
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
                        <DialogTitle>Request Stock Transfer</DialogTitle>
                        <DialogDescription>Move items from one branch to another.</DialogDescription>
                    </DialogHeader>

                    <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4 py-4">
                        <div className="grid grid-cols-2 gap-4">
                            <div className="space-y-2">
                                <Label>From Branch (Source)</Label>
                                <Controller
                                    name="from_branch_id"
                                    control={form.control}
                                    render={({ field }) => (
                                        <Select onValueChange={field.onChange} defaultValue={field.value}>
                                            <SelectTrigger>
                                                <SelectValue placeholder="Select source" />
                                            </SelectTrigger>
                                            <SelectContent>
                                                {branches.map((b) => (
                                                    <SelectItem key={b.id} value={b.id}>
                                                        {b.name}
                                                    </SelectItem>
                                                ))}
                                            </SelectContent>
                                        </Select>
                                    )}
                                />
                                {form.formState.errors.from_branch_id && <p className="text-xs text-red-500">{form.formState.errors.from_branch_id.message}</p>}
                            </div>
                            <div className="space-y-2">
                                <Label>To Branch (Destination)</Label>
                                <Controller
                                    name="to_branch_id"
                                    control={form.control}
                                    render={({ field }) => (
                                        <Select onValueChange={field.onChange} defaultValue={field.value}>
                                            <SelectTrigger>
                                                <SelectValue placeholder="Select destination" />
                                            </SelectTrigger>
                                            <SelectContent>
                                                {branches.map((b) => (
                                                    <SelectItem key={b.id} value={b.id}>
                                                        {b.name}
                                                    </SelectItem>
                                                ))}
                                            </SelectContent>
                                        </Select>
                                    )}
                                />
                                {form.formState.errors.to_branch_id && <p className="text-xs text-red-500">{form.formState.errors.to_branch_id.message}</p>}
                            </div>
                        </div>

                        <div className="space-y-2">
                            <Label>Items to Transfer</Label>
                            <div className="border rounded-md p-4 space-y-4">
                                {fields.map((field, index) => (
                                    <div key={field.id} className="grid grid-cols-12 gap-2 items-end">
                                        <div className="col-span-8 space-y-1">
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
                                            <Input type="number" className="h-9" {...form.register(`items.${index}.quantity`)} />
                                        </div>
                                        <div className="col-span-1 pb-1">
                                            <Button type="button" variant="ghost" size="sm" onClick={() => remove(index)}>
                                                <Trash2 className="h-4 w-4 text-red-500" />
                                            </Button>
                                        </div>
                                    </div>
                                ))}
                                <Button type="button" variant="outline" size="sm" onClick={() => append({ product_id: "", quantity: 1 })}>
                                    <Plus className="h-4 w-4 mr-2" /> Add Item
                                </Button>
                            </div>
                            {form.formState.errors.items && <p className="text-xs text-red-500">{form.formState.errors.items.message}</p>}
                        </div>

                        <div className="space-y-2">
                            <Label>Notes</Label>
                            <Input {...form.register("notes")} placeholder="Optional reasoning for transfer" />
                        </div>

                        <DialogFooter>
                            <Button type="button" variant="outline" onClick={() => setIsDialogOpen(false)}>Cancel</Button>
                            <Button type="submit" disabled={isSubmitting}>
                                {isSubmitting ? "Submitting..." : "Submit Request"}
                            </Button>
                        </DialogFooter>
                    </form>
                </DialogContent>
            </Dialog>
        </div>
    );
}
