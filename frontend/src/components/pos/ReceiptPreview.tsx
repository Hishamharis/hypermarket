import { useEffect, useState } from 'react';
import { X, Printer, Download, SearchCheck } from 'lucide-react';
import { api } from '@/api/axios';
import { toast } from 'sonner';

interface ReceiptPreviewProps {
    saleId: string | null;
    onClose: () => void;
}

export default function ReceiptPreview({ saleId, onClose }: ReceiptPreviewProps) {
    const [isLoading, setIsLoading] = useState(false);
    const [saleData, setSaleData] = useState<any>(null);

    useEffect(() => {
        if (!saleId) return;

        const fetchReceipt = async () => {
            setIsLoading(true);
            try {
                // Fetch JSON data for preview
                const res = await api.get(`/api/pos/sales/${saleId}`);
                setSaleData(res.data);
            } catch (error) {
                toast.error('Failed to load receipt preview');
            } finally {
                setIsLoading(false);
            }
        };
        fetchReceipt();
    }, [saleId]);

    const handleDownload = async () => {
        if (!saleId) return;
        try {
            const res = await api.get(`/api/pos/sales/${saleId}/receipt`, { responseType: 'blob' });
            const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
            const link = document.createElement('a');
            link.href = url;
            link.setAttribute('download', `Receipt_${saleData?.invoice_number || saleId}.pdf`);
            document.body.appendChild(link);
            link.click();
            link.remove();
            toast.success('Receipt downloaded successfully');
        } catch (error) {
            toast.error('Failed to download receipt PDF');
        }
    };

    if (!saleId) return null;

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <div className="absolute inset-0 bg-slate-900/60 backdrop-blur-sm" onClick={onClose} />
            <div className="relative bg-white rounded-xl shadow-2xl w-full max-w-sm flex flex-col max-h-[90vh] overflow-hidden animate-in fade-in zoom-in-95 duration-200">

                {/* Header Actions */}
                <div className="flex justify-between items-center p-4 border-b border-slate-100 bg-slate-50">
                    <h3 className="font-semibold text-slate-800 flex items-center gap-2">
                        <SearchCheck className="w-5 h-5 text-blue-500" />
                        Receipt Preview
                    </h3>
                    <div className="flex gap-2">
                        <button onClick={handleDownload} className="p-2 text-slate-500 hover:bg-white hover:shadow-sm rounded-lg transition-all" title="Download PDF">
                            <Download className="w-4 h-4" />
                        </button>
                        <button onClick={onClose} className="p-2 text-slate-500 hover:bg-slate-200 rounded-lg transition-all">
                            <X className="w-4 h-4" />
                        </button>
                    </div>
                </div>

                {/* Receipt Content */}
                <div className="p-6 overflow-y-auto flex-1 custom-scrollbar">
                    {isLoading || !saleData ? (
                        <div className="flex justify-center py-10">
                            <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
                        </div>
                    ) : (
                        <div className="text-sm font-mono text-slate-700 bg-white border border-slate-200 p-4 shadow-sm h-full flex flex-col">
                            <div className="text-center mb-6">
                                <h2 className="text-lg font-bold">HYPERMARKET</h2>
                                <p>123 Market St, Downtown</p>
                                <p>Tel: +1-555-0100</p>
                                <div className="mt-4 text-left">
                                    <p>Invoice: {saleData.invoice_number}</p>
                                    <p>Date: {new Date(saleData.created_at).toLocaleString()}</p>
                                </div>
                            </div>

                            <div className="border-t border-b border-dashed border-slate-400 py-3 my-3 space-y-2">
                                {saleData.items.map((item: any) => (
                                    <div key={item.id} className="flex justify-between items-start">
                                        <div className="flex-1 pr-4">
                                            <p className="font-semibold">{item.product_name_snapshot}</p>
                                            <p className="text-xs text-slate-500">{item.quantity} x ${item.unit_price_snapshot.toFixed(2)}</p>
                                        </div>
                                        <p className="font-semibold">${item.line_total.toFixed(2)}</p>
                                    </div>
                                ))}
                            </div>

                            <div className="space-y-1 mb-4">
                                <div className="flex justify-between">
                                    <span>Subtotal:</span>
                                    <span>${saleData.subtotal.toFixed(2)}</span>
                                </div>
                                {saleData.discount_amount > 0 && (
                                    <div className="flex justify-between text-emerald-600">
                                        <span>Discount:</span>
                                        <span>-${saleData.discount_amount.toFixed(2)}</span>
                                    </div>
                                )}
                                <div className="flex justify-between">
                                    <span>Tax:</span>
                                    <span>${saleData.tax_amount.toFixed(2)}</span>
                                </div>
                            </div>

                            <div className="border-t border-slate-800 pt-2 flex justify-between items-center mb-4">
                                <span className="font-bold text-base">TOTAL:</span>
                                <span className="font-bold text-xl">${saleData.total_amount.toFixed(2)}</span>
                            </div>

                            <div className="text-xs space-y-1 mt-auto text-center border-t border-dashed border-slate-400 pt-4">
                                <p>PAID VIA {saleData.payment_method}</p>
                                <p>Tendered: ${saleData.amount_tendered.toFixed(2)}</p>
                                <p>Change: ${saleData.change_due.toFixed(2)}</p>
                                <p className="mt-4 font-bold">Thank you for shopping!</p>
                            </div>
                        </div>
                    )}
                </div>

                {/* Footer */}
                <div className="p-4 border-t border-slate-100 bg-slate-50">
                    <button
                        onClick={onClose}
                        className="w-full py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-lg flex items-center justify-center gap-2 transition-colors"
                    >
                        <Printer className="w-5 h-5" />
                        Next Order
                    </button>
                </div>
            </div>
        </div>
    );
}
