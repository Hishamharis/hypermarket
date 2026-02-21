import { UserNav } from "@/components/layout/UserNav";

export function Header() {
    return (
        <header className="sticky top-0 z-50 w-full border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
            <div className="flex h-14 items-center px-6">
                <div className="mr-4 hidden md:flex">
                    {/* Breadcrumbs or Title could go here */}
                </div>
                <div className="flex flex-1 items-center justify-between space-x-2 md:justify-end">
                    <div className="w-full flex-1 md:w-auto md:flex-none">
                        {/* Search possibly */}
                    </div>
                    <UserNav />
                </div>
            </div>
        </header>
    );
}
