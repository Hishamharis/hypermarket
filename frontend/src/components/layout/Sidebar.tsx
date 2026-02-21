import { NavLink } from "react-router-dom";
import {
    LayoutDashboard,
    ShoppingCart,
    Package,
    Truck,
    ArrowLeftRight,
    FileBarChart,
    Settings,
    Users,
    Tags,
    Store,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/authStore";
import { UserRole } from "@/types";

interface NavItem {
    title: string;
    href: string;
    icon: React.ComponentType<{ className?: string }>;
    roles?: UserRole[];
}

const navItems: NavItem[] = [
    {
        title: "Dashboard",
        href: "/",
        icon: LayoutDashboard,
    },
    {
        title: "POS Terminal",
        href: "/pos",
        icon: ShoppingCart,
        roles: ["SUPERADMIN", "MANAGER", "CASHIER"],
    },
    {
        title: "Products",
        href: "/products",
        icon: Package,
        roles: ["SUPERADMIN", "MANAGER", "STOCK_CLERK"],
    },
    {
        title: "Inventory",
        href: "/inventory",
        icon: Tags,
        roles: ["SUPERADMIN", "MANAGER", "STOCK_CLERK"],
    },
    {
        title: "Purchase Orders",
        href: "/purchases",
        icon: Truck,
        roles: ["SUPERADMIN", "MANAGER", "STOCK_CLERK"],
    },
    {
        title: "Transfers",
        href: "/transfers",
        icon: ArrowLeftRight,
        roles: ["SUPERADMIN", "MANAGER", "STOCK_CLERK"],
    },
    {
        title: "Reports",
        href: "/reports",
        icon: FileBarChart,
        roles: ["SUPERADMIN", "MANAGER"],
    },
    {
        title: "Users & Branches",
        href: "/admin",
        icon: Users,
        roles: ["SUPERADMIN"],
    },
    {
        title: "Settings",
        href: "/settings",
        icon: Settings,
        roles: ["SUPERADMIN"],
    },
];

export function Sidebar() {
    const { user } = useAuthStore();

    if (!user) return null;

    const filteredNavItems = navItems.filter(
        (item) => !item.roles || item.roles.includes(user.role)
    );

    return (
        <nav className="hidden h-screen w-64 flex-col border-r bg-card px-3 py-4 md:flex">
            <div className="mb-8 flex items-center gap-2 px-2">
                <Store className="h-6 w-6 text-primary" />
                <span className="text-lg font-bold tracking-tight">HyperMarket</span>
            </div>
            <div className="flex-1 space-y-1">
                {filteredNavItems.map((item) => (
                    <NavLink
                        key={item.href}
                        to={item.href}
                        className={({ isActive }) =>
                            cn(
                                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors hover:bg-accent hover:text-accent-foreground",
                                isActive ? "bg-accent text-accent-foreground" : "text-muted-foreground"
                            )
                        }
                    >
                        <item.icon className="h-4 w-4" />
                        {item.title}
                    </NavLink>
                ))}
            </div>
            <div className="mt-auto border-t py-4">
                <div className="px-3 text-xs text-muted-foreground">
                    <p>Logged in as {user.username}</p>
                    <p className="font-semibold">{user.role}</p>
                </div>
            </div>
        </nav>
    );
}
