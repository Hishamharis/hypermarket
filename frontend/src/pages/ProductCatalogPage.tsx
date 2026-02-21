import { useState, useEffect } from "react";
import { Plus, Search, MoreHorizontal, Printer } from "lucide-react";
import { useForm, Controller } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";

import { api } from "@/api/axios";
import { Product, Category, Supplier } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuLabel,
    DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Label } from "@/components/ui/label";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";
import { Checkbox } from "@/components/ui/checkbox";

// Form Schema
const productSchema = z.object({
    name: z.string().min(1, "Name is required"),
    category_id: z.string().min(1, "Category is required"),
    supplier_id: z.string().optional(),
    description: z.string().optional(),
    unit: z.enum(["PCS", "KG", "LITRE", "PACK", "BOX"]),
    cost_price: z.coerce.number().min(0, "Cost price must be positive"),
    selling_price: z.coerce.number().min(0, "Selling price must be positive"),
    tax_rate: z.coerce.number().min(0).max(100).default(0),
    initial_stock: z.coerce.number().min(0).default(0),
    reorder_level: z.coerce.number().min(0).default(10),
    reorder_quantity: z.coerce.number().min(0).default(50),
});

type ProductFormValues = z.infer<typeof productSchema>;

export default function ProductCatalogPage() {
    const [products, setProducts] = useState<Product[]>([]);
    const [categories, setCategories] = useState<Category[]>([]);
    const [suppliers, setSuppliers] = useState<Supplier[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [searchQuery, setSearchQuery] = useState("");
    const [isDialogOpen, setIsDialogOpen] = useState(false);
    const [isSubmitting, setIsSubmitting] = useState(false);

    // Print Labels State
    const [selectedIds, setSelectedIds] = useState<string[]>([]);
    const [isPrintDialogOpen, setIsPrintDialogOpen] = useState(false);
    const [skipLabels, setSkipLabels] = useState(0);
    const [copiesPerProduct, setCopiesPerProduct] = useState(1);
    const [isPrinting, setIsPrinting] = useState(false);

    const form = useForm<ProductFormValues>({
        resolver: zodResolver(productSchema),
        defaultValues: {
            unit: "PCS",
            cost_price: 0,
            selling_price: 0,
            tax_rate: 0,
            initial_stock: 0,
            reorder_level: 10,
            reorder_quantity: 50,
        },
    });

    const fetchData = async () => {
        try {
            setIsLoading(true);
            const [prodRes, catRes, supRes] = await Promise.all([
                api.get("/api/products"),
                api.get("/api/categories"),
                api.get("/api/suppliers"),
            ]);

            const prodData = Array.isArray(prodRes.data) ? prodRes.data : prodRes.data.items || [];
            const catData = Array.isArray(catRes.data) ? catRes.data : catRes.data.items || [];
            const supData = Array.isArray(supRes.data) ? supRes.data : supRes.data.items || [];

            setProducts(prodData);
            setCategories(catData);
            setSuppliers(supData);
        } catch (error) {
            toast.error("Failed to load catalog data");
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        fetchData();
    }, []);

    const onSubmit = async (data: ProductFormValues) => {
        setIsSubmitting(true);
        try {
            const payload = {
                ...data,
                supplier_id: data.supplier_id || null,
                description: data.description || null,
            };

            await api.post("/api/products", payload);
            toast.success("Product created successfully");
            setIsDialogOpen(false);
            form.reset();
            fetchData();
        } catch (error: any) {
            toast.error(error.response?.data?.detail || "Failed to create product");
        } finally {
            setIsSubmitting(false);
        }
    };

    const handlePrintLabels = async () => {
        if (selectedIds.length === 0) return;
        setIsPrinting(true);
        try {
            const response = await api.post("/api/products/print-labels", {
                product_ids: selectedIds,
                skip_labels: skipLabels,
                copies_per_product: copiesPerProduct
            }, { responseType: 'blob' });

            // Create a blob URL and open it for printing/download
            const blob = new Blob([response.data], { type: 'application/pdf' });
            const url = window.URL.createObjectURL(blob);
            window.open(url, '_blank');

            toast.success("Barcode labels generated");
            setIsPrintDialogOpen(false);
            setSelectedIds([]); // Clear selection after printing
        } catch (error) {
            toast.error("Failed to generate labels");
        } finally {
            setIsPrinting(false);
        }
    };

    const toggleSelectAll = () => {
        if (selectedIds.length === filteredProducts.length) {
            setSelectedIds([]);
        } else {
            setSelectedIds(filteredProducts.map(p => p.id));
        }
    };

    const toggleSelect = (id: string) => {
        if (selectedIds.includes(id)) {
            setSelectedIds(selectedIds.filter(i => i !== id));
        } else {
            setSelectedIds([...selectedIds, id]);
        }
    };

    const filteredProducts = products.filter((product) =>
        product.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        product.sku.toLowerCase().includes(searchQuery.toLowerCase()) ||
        product.barcode.toLowerCase().includes(searchQuery.toLowerCase())
    );

    return (
        <div className="space-y-6">
            <div className="flex items-center justify-between">
                <div>
                    <h2 className="text-3xl font-bold tracking-tight">Product Catalog</h2>
                    <p className="text-muted-foreground">
                        Manage your product inventory, prices, and stock levels.
                    </p>
                </div>
                <div className="flex gap-2">
                    {selectedIds.length > 0 && (
                        <Button variant="outline" onClick={() => setIsPrintDialogOpen(true)} className="border-blue-200 text-blue-700 hover:bg-blue-50">
                            <Printer className="mr-2 h-4 w-4" /> Print Labels ({selectedIds.length})
                        </Button>
                    )}
                    <Button onClick={() => setIsDialogOpen(true)}>
                        <Plus className="mr-2 h-4 w-4" /> Add Product
                    </Button>
                </div>
            </div>

            <div className="flex items-center py-4">
                <div className="relative w-full max-w-sm">
                    <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                    <Input
                        placeholder="Search by name, SKU, or barcode..."
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        className="pl-8"
                    />
                </div>
            </div>

            <div className="rounded-md border bg-card">
                <Table>
                    <TableHeader>
                        <TableRow>
                            <TableHead className="w-[50px]">
                                <Checkbox
                                    checked={selectedIds.length > 0 && selectedIds.length === filteredProducts.length}
                                    onCheckedChange={toggleSelectAll}
                                />
                            </TableHead>
                            <TableHead>Name</TableHead>
                            <TableHead>SKU</TableHead>
                            <TableHead>Category</TableHead>
                            <TableHead>Price</TableHead>
                            <TableHead>Stock</TableHead>
                            <TableHead>Status</TableHead>
                            <TableHead className="w-[70px]"></TableHead>
                        </TableRow>
                    </TableHeader>
                    <TableBody>
                        {isLoading ? (
                            <TableRow>
                                <TableCell colSpan={8} className="h-24 text-center">
                                    Loading products...
                                </TableCell>
                            </TableRow>
                        ) : filteredProducts.length === 0 ? (
                            <TableRow>
                                <TableCell colSpan={8} className="h-24 text-center">
                                    No products found.
                                </TableCell>
                            </TableRow>
                        ) : (
                            filteredProducts.map((product) => (
                                <TableRow key={product.id}>
                                    <TableCell>
                                        <Checkbox
                                            checked={selectedIds.includes(product.id)}
                                            onCheckedChange={() => toggleSelect(product.id)}
                                        />
                                    </TableCell>
                                    <TableCell className="font-medium">
                                        <div className="flex flex-col">
                                            <span>{product.name}</span>
                                            <span className="text-xs text-muted-foreground">{product.barcode}</span>
                                        </div>
                                    </TableCell>
                                    <TableCell>{product.sku}</TableCell>
                                    <TableCell>{product.category?.name || product.category_name || "-"}</TableCell>
                                    <TableCell>${Number(product.selling_price || 0).toFixed(2)}</TableCell>
                                    <TableCell>
                                        <div className={cn("inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold",
                                            product.stock_quantity <= (product.reorder_level || 10) ? "bg-red-100 text-red-800" : "bg-green-100 text-green-800")}>
                                            {product.stock_quantity}
                                        </div>
                                    </TableCell>
                                    <TableCell>
                                        <div className={cn("h-2.5 w-2.5 rounded-full", product.is_active ? "bg-green-500" : "bg-gray-300")} />
                                    </TableCell>
                                    <TableCell>
                                        <DropdownMenu>
                                            <DropdownMenuTrigger asChild>
                                                <Button variant="ghost" className="h-8 w-8 p-0">
                                                    <MoreHorizontal className="h-4 w-4" />
                                                </Button>
                                            </DropdownMenuTrigger>
                                            <DropdownMenuContent align="end">
                                                <DropdownMenuLabel>Actions</DropdownMenuLabel>
                                                <DropdownMenuItem onClick={() => {
                                                    setSelectedIds([product.id]);
                                                    setIsPrintDialogOpen(true);
                                                }}>
                                                    Print Barcode
                                                </DropdownMenuItem>
                                                <DropdownMenuItem onClick={() => navigator.clipboard.writeText(product.id)}>
                                                    Copy ID
                                                </DropdownMenuItem>
                                            </DropdownMenuContent>
                                        </DropdownMenu>
                                    </TableCell>
                                </TableRow>
                            ))
                        )}
                    </TableBody>
                </Table>
            </div>

            {/* Print Labels Dialog */}
            <Dialog open={isPrintDialogOpen} onOpenChange={setIsPrintDialogOpen}>
                <DialogContent>
                    <DialogHeader>
                        <DialogTitle>Print Barcode Labels</DialogTitle>
                        <DialogDescription>
                            Generate Avery 5160 compatible PDF labels for {selectedIds.length} selected product(s).
                        </DialogDescription>
                    </DialogHeader>
                    <div className="space-y-4 py-4">
                        <div className="space-y-2">
                            <Label htmlFor="copies">Copies per Product</Label>
                            <Input
                                id="copies"
                                type="number"
                                min="1"
                                value={copiesPerProduct}
                                onChange={(e) => setCopiesPerProduct(parseInt(e.target.value) || 1)}
                            />
                            <p className="text-xs text-slate-500">How many labels to print for each selected item.</p>
                        </div>
                        <div className="space-y-2">
                            <Label htmlFor="skip">Skip Labels (Avery 5160)</Label>
                            <Input
                                id="skip"
                                type="number"
                                min="0"
                                max="29"
                                value={skipLabels}
                                onChange={(e) => setSkipLabels(parseInt(e.target.value) || 0)}
                            />
                            <p className="text-xs text-slate-500">Leave early labels blank if reusing a partially used sheet (0-29).</p>
                        </div>
                    </div>
                    <DialogFooter>
                        <Button variant="outline" onClick={() => setIsPrintDialogOpen(false)}>Cancel</Button>
                        <Button onClick={handlePrintLabels} disabled={isPrinting}>
                            {isPrinting ? "Generating PDF..." : "Generate PDF"}
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>

            {/* Add Product Dialog */}
            <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
                <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
                    <DialogHeader>
                        <DialogTitle>Add New Product</DialogTitle>
                        <DialogDescription>
                            Fill in the details below to create a new product. SKU and barcode will be generated automatically.
                        </DialogDescription>
                    </DialogHeader>

                    <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4 py-4">
                        <div className="grid grid-cols-2 gap-4">
                            <div className="space-y-2 col-span-2">
                                <Label htmlFor="name">Product Name</Label>
                                <Input id="name" {...form.register("name")} />
                                {form.formState.errors.name && <p className="text-xs text-red-500">{form.formState.errors.name.message}</p>}
                            </div>

                            <div className="space-y-2">
                                <Label>Category</Label>
                                <Controller
                                    name="category_id"
                                    control={form.control}
                                    render={({ field }) => (
                                        <Select onValueChange={field.onChange} defaultValue={field.value}>
                                            <SelectTrigger>
                                                <SelectValue placeholder="Select category" />
                                            </SelectTrigger>
                                            <SelectContent>
                                                {categories.map((cat) => (
                                                    <SelectItem key={cat.id} value={cat.id}>
                                                        {cat.name}
                                                    </SelectItem>
                                                ))}
                                            </SelectContent>
                                        </Select>
                                    )}
                                />
                                {form.formState.errors.category_id && <p className="text-xs text-red-500">{form.formState.errors.category_id.message}</p>}
                            </div>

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
                            </div>

                            <div className="space-y-2">
                                <Label>Unit</Label>
                                <Controller
                                    name="unit"
                                    control={form.control}
                                    render={({ field }) => (
                                        <Select onValueChange={field.onChange} defaultValue={field.value}>
                                            <SelectTrigger>
                                                <SelectValue placeholder="Select unit" />
                                            </SelectTrigger>
                                            <SelectContent>
                                                <SelectItem value="PCS">PCS (Pieces)</SelectItem>
                                                <SelectItem value="KG">KG (Kilograms)</SelectItem>
                                                <SelectItem value="LITRE">LITRE</SelectItem>
                                                <SelectItem value="PACK">PACK</SelectItem>
                                                <SelectItem value="BOX">BOX</SelectItem>
                                            </SelectContent>
                                        </Select>
                                    )}
                                />
                            </div>

                            <div className="space-y-2">
                                <Label htmlFor="tax_rate">Tax Rate (%)</Label>
                                <Input type="number" step="0.01" id="tax_rate" {...form.register("tax_rate")} />
                            </div>

                            <div className="space-y-2">
                                <Label htmlFor="cost_price">Cost Price</Label>
                                <Input type="number" step="0.01" id="cost_price" {...form.register("cost_price")} />
                            </div>

                            <div className="space-y-2">
                                <Label htmlFor="selling_price">Selling Price</Label>
                                <Input type="number" step="0.01" id="selling_price" {...form.register("selling_price")} />
                            </div>

                            <div className="space-y-2 col-span-2">
                                <div className="bg-muted/50 p-4 rounded-md space-y-4">
                                    <h4 className="font-semibold text-sm">Initial Inventory Setup</h4>
                                    <div className="grid grid-cols-3 gap-4">
                                        <div className="space-y-2">
                                            <Label htmlFor="initial_stock">Initial Stock</Label>
                                            <Input type="number" id="initial_stock" {...form.register("initial_stock")} />
                                        </div>
                                        <div className="space-y-2">
                                            <Label htmlFor="reorder_level">Min Stock Level</Label>
                                            <Input type="number" id="reorder_level" {...form.register("reorder_level")} />
                                        </div>
                                        <div className="space-y-2">
                                            <Label htmlFor="reorder_quantity">Reorder Qty</Label>
                                            <Input type="number" id="reorder_quantity" {...form.register("reorder_quantity")} />
                                        </div>
                                    </div>
                                </div>
                            </div>

                            <div className="space-y-2 col-span-2">
                                <Label htmlFor="description">Description</Label>
                                <Input id="description" {...form.register("description")} />
                            </div>
                        </div>

                        <DialogFooter>
                            <Button type="button" variant="outline" onClick={() => setIsDialogOpen(false)}>Cancel</Button>
                            <Button type="submit" disabled={isSubmitting}>
                                {isSubmitting ? "Creating..." : "Create Product"}
                            </Button>
                        </DialogFooter>
                    </form>
                </DialogContent>
            </Dialog>
        </div>
    );
}
