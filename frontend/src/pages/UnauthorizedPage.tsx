import { ShieldX, ArrowLeft } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export default function UnauthorizedPage() {
    const navigate = useNavigate();

    return (
        <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-slate-900 to-red-950">
            <div className="text-center">
                <ShieldX className="w-20 h-20 text-red-400 mx-auto mb-6" />
                <h1 className="text-4xl font-bold text-white mb-2">Access Denied</h1>
                <p className="text-slate-400 mb-8 max-w-md">
                    You don't have permission to access this page. Contact your administrator if you believe this is an error.
                </p>
                <button
                    onClick={() => navigate(-1)}
                    className="inline-flex items-center gap-2 px-6 py-3 bg-white/10 hover:bg-white/20 text-white rounded-xl transition-all"
                >
                    <ArrowLeft className="w-4 h-4" />
                    Go Back
                </button>
            </div>
        </div>
    );
}
