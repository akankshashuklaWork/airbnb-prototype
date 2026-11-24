import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AccountNav } from "./auth/AccountNav";
import { AuthProvider } from "./auth/AuthContext";
import { ProtectedRoute, RoleGuard } from "./auth/guards";
import { Account } from "./pages/Account";
import { DesignShowcase } from "./pages/DesignShowcase";
import { Home, HostConsole } from "./pages/Home";
import { Login } from "./pages/Login";
import { Register } from "./pages/Register";
import { HeaderSearch } from "./search/HeaderSearch";
import { ErrorBoundary, Footer, Header, SkipLink, ToastProvider } from "./ui";

/** Routes are added by each slice's story (ui-spec 1). */
export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <SkipLink />
          <Header search={<HeaderSearch />}>
            <AccountNav />
          </Header>
          <main id="content" tabIndex={-1} className="mx-auto max-w-7xl px-4 py-8 md:px-6 lg:px-10">
            <ErrorBoundary>
              <Routes>
                <Route path="/" element={<Home />} />
                <Route path="/login" element={<Login />} />
                <Route path="/register/guest" element={<Register role="guest" />} />
                <Route path="/register/host" element={<Register role="host" />} />
                <Route path="/design" element={<DesignShowcase />} />
                <Route element={<ProtectedRoute />}>
                  <Route path="/account" element={<Account />} />
                  <Route element={<RoleGuard role="host" />}>
                    <Route path="/host" element={<HostConsole />} />
                  </Route>
                </Route>
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </ErrorBoundary>
          </main>
          <Footer />
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
