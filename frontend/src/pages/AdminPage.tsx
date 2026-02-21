import { useState, useEffect } from 'react';
import { api } from '@/api/axios';
import { toast } from 'sonner';
import { Loader2, UserPlus, Building, ShieldCheck, Mail, Phone, MapPin } from 'lucide-react';
import { useAuthStore } from '@/store/authStore';
import { User } from '@/types';

interface Branch {
    id: string;
    name: string;
    location: string;
    phone: string | null;
    email: string | null;
    manager_name: string | null;
    is_active: boolean;
}

export default function AdminPage() {
    const { user: currentUser } = useAuthStore();
    const [users, setUsers] = useState<User[]>([]);
    const [branches, setBranches] = useState<Branch[]>([]);
    const [isLoading, setIsLoading] = useState(true);

    const [activeTab, setActiveTab] = useState<'users' | 'branches'>('users');

    useEffect(() => {
        const fetchData = async () => {
            try {
                const [usersRes, branchesRes] = await Promise.all([
                    api.get('/api/auth/users'),
                    api.get('/api/branches')
                ]);
                setUsers(usersRes.data.items || usersRes.data);
                setBranches(branchesRes.data);
            } catch (error) {
                toast.error('Failed to load admin data');
            } finally {
                setIsLoading(false);
            }
        };

        if (currentUser?.role === 'SUPERADMIN') {
            fetchData();
        } else {
            setIsLoading(false);
        }
    }, [currentUser]);

    if (currentUser?.role !== 'SUPERADMIN') {
        return (
            <div className="flex items-center justify-center h-full">
                <div className="text-center space-y-4">
                    <ShieldCheck className="w-16 h-16 text-slate-300 mx-auto" />
                    <h2 className="text-2xl font-bold text-slate-800">Access Denied</h2>
                    <p className="text-slate-500">Only Super Admins can access the System Admin panel.</p>
                </div>
            </div>
        );
    }

    if (isLoading) {
        return (
            <div className="flex justify-center items-center h-full min-h-[50vh]">
                <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
            </div>
        );
    }

    return (
        <div className="space-y-6">
            <div className="flex justify-between items-end">
                <div>
                    <h2 className="text-3xl font-bold tracking-tight text-slate-900">System Administration</h2>
                    <p className="text-slate-500 mt-1">Manage personnel, user roles, and physical branches.</p>
                </div>

                <div className="flex bg-slate-200 p-1 rounded-xl">
                    <button
                        onClick={() => setActiveTab('users')}
                        className={`px-6 py-2 rounded-lg text-sm font-medium transition-all ${activeTab === 'users' ? 'bg-white text-blue-600 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
                    >
                        Users
                    </button>
                    <button
                        onClick={() => setActiveTab('branches')}
                        className={`px-6 py-2 rounded-lg text-sm font-medium transition-all ${activeTab === 'branches' ? 'bg-white text-blue-600 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
                    >
                        Branches
                    </button>
                </div>
            </div>

            {activeTab === 'users' && (
                <div className="bg-white border border-slate-200 shadow-sm rounded-2xl overflow-hidden">
                    <div className="p-4 border-b border-slate-100 flex justify-between items-center bg-slate-50">
                        <h3 className="font-semibold text-slate-800">User Directory</h3>
                        <button className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors">
                            <UserPlus className="w-4 h-4" /> Add User
                        </button>
                    </div>
                    <div className="overflow-x-auto">
                        <table className="w-full text-sm text-left text-slate-600">
                            <thead className="text-xs text-slate-500 uppercase bg-slate-50 border-b border-slate-100">
                                <tr>
                                    <th className="px-6 py-4 font-semibold">Username</th>
                                    <th className="px-6 py-4 font-semibold">Full Name</th>
                                    <th className="px-6 py-4 font-semibold">Role</th>
                                    <th className="px-6 py-4 font-semibold">Status</th>
                                    <th className="px-6 py-4 font-semibold">Branch</th>
                                    <th className="px-6 py-4 font-semibold text-right">Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                {users.map((u) => (
                                    <tr key={u.id} className="border-b border-slate-50 hover:bg-slate-50/50 transition-colors">
                                        <td className="px-6 py-4 font-medium text-slate-900">{u.username}</td>
                                        <td className="px-6 py-4">{u.full_name}</td>
                                        <td className="px-6 py-4">
                                            <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${u.role === 'SUPERADMIN' ? 'bg-purple-100 text-purple-700' :
                                                u.role === 'MANAGER' ? 'bg-blue-100 text-blue-700' :
                                                    'bg-slate-100 text-slate-700'
                                                }`}>
                                                {u.role}
                                            </span>
                                        </td>
                                        <td className="px-6 py-4">
                                            {u.is_active ?
                                                <span className="flex items-center gap-1 text-emerald-600"><span className="w-2 h-2 rounded-full bg-emerald-500"></span>Active</span> :
                                                <span className="flex items-center gap-1 text-slate-400"><span className="w-2 h-2 rounded-full bg-slate-300"></span>Inactive</span>
                                            }
                                        </td>
                                        <td className="px-6 py-4">
                                            {u.branch_id ? branches.find(b => b.id === u.branch_id)?.name || 'Unknown' : 'Global (All)'}
                                        </td>
                                        <td className="px-6 py-4 text-right">
                                            <button className="text-blue-600 hover:text-blue-800 font-medium">Edit</button>
                                        </td>
                                    </tr>
                                ))}
                                {users.length === 0 && (
                                    <tr>
                                        <td colSpan={6} className="px-6 py-8 text-center text-slate-500">No users found.</td>
                                    </tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                </div>
            )}

            {activeTab === 'branches' && (
                <div className="bg-white border border-slate-200 shadow-sm rounded-2xl overflow-hidden">
                    <div className="p-4 border-b border-slate-100 flex justify-between items-center bg-slate-50">
                        <h3 className="font-semibold text-slate-800">Branch Locations</h3>
                        <button className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors">
                            <Building className="w-4 h-4" /> Add Branch
                        </button>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 p-6">
                        {branches.map(branch => (
                            <div key={branch.id} className="border border-slate-200 rounded-xl p-5 hover:border-blue-300 hover:shadow-md transition-all group">
                                <div className="flex justify-between items-start mb-4">
                                    <h4 className="font-bold text-lg text-slate-900 group-hover:text-blue-600 transition-colors">{branch.name}</h4>
                                    <span className={`px-2 py-0.5 rounded text-xs font-semibold ${branch.is_active ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'}`}>
                                        {branch.is_active ? 'Active' : 'Closed'}
                                    </span>
                                </div>
                                <div className="space-y-3 text-sm text-slate-600">
                                    <div className="flex items-start gap-2">
                                        <MapPin className="w-4 h-4 text-slate-400 shrink-0 mt-0.5" />
                                        <span>{branch.location}</span>
                                    </div>
                                    {branch.phone && (
                                        <div className="flex items-center gap-2">
                                            <Phone className="w-4 h-4 text-slate-400 shrink-0" />
                                            <span>{branch.phone}</span>
                                        </div>
                                    )}
                                    {branch.email && (
                                        <div className="flex items-center gap-2">
                                            <Mail className="w-4 h-4 text-slate-400 shrink-0" />
                                            <span>{branch.email}</span>
                                        </div>
                                    )}
                                    {branch.manager_name && (
                                        <div className="flex items-center gap-2 pt-2 border-t border-slate-100 mt-2">
                                            <ShieldCheck className="w-4 h-4 text-slate-400 shrink-0" />
                                            <span className="font-medium">Manager: {branch.manager_name}</span>
                                        </div>
                                    )}
                                </div>
                                <div className="mt-6 pt-4 border-t border-slate-100 flex justify-end gap-3">
                                    <button className="text-sm font-medium text-slate-500 hover:text-slate-800 transition-colors">Manage Staff</button>
                                    <button className="text-sm font-medium text-blue-600 hover:text-blue-800 transition-colors">Edit Details</button>
                                </div>
                            </div>
                        ))}
                        {branches.length === 0 && (
                            <div className="col-span-full py-12 text-center border-2 border-dashed border-slate-200 rounded-xl">
                                <Building className="w-12 h-12 text-slate-300 mx-auto mb-3" />
                                <p className="text-slate-500 font-medium">No branches configured yet.</p>
                            </div>
                        )}
                    </div>
                </div>
            )}
        </div>
    );
}
