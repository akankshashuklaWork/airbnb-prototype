import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AccountNav } from "./auth/AccountNav";
import { AuthProvider } from "./auth/AuthContext";
import { BottomTabBar } from "./auth/BottomTabBar";
import { UnseenProvider } from "./auth/Unseen";
import { ProtectedRoute, RoleGuard } from "./auth/guards";
import { Account } from "./pages/Account";
import { AiDashboard } from "./ops/AiDashboard";
import { PlatformDashboard, TraceExplorer } from "./ops/OpsPages";
import { AssistantPage } from "./assistant/AssistantPage";
import { TaskPage } from "./assistant/TaskPage";
import { BookingPage } from "./booking/BookingPage";
import { BookingStatusPage } from "./booking/BookingStatusPage";
import { MessagesPage } from "./messages/MessagesPage";
import { NewConversation } from "./messages/NewConversation";
import { GuestDashboard } from "./dashboard/GuestDashboard";
import { ComingSoon } from "./pages/ComingSoon";
import { TripsPage } from "./pages/TripsPage";
import { DesignShowcase } from "./pages/DesignShowcase";
import { Home } from "./pages/Home";
import { HostConsole } from "./host/HostConsole";
import { Login } from "./pages/Login";
import { PropertyDetailPage } from "./pages/PropertyDetailPage";
import { Register } from "./pages/Register";
import { HeaderSearch } from "./search/HeaderSearch";
import { PropertyReviewsPage } from "./reviews/PropertyReviewsPage";
import { ErrorBoundary, Footer, Header, SkipLink, ToastProvider } from "./ui";

/** Routes are added by each slice's story (ui-spec 1). */
export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <UnseenProvider>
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
                  <Route path="/property/:propertyId/reviews" element={<PropertyReviewsPage />} />
                  <Route path="/property/:propertyId" element={<PropertyDetailPage />} />
                  <Route element={<ProtectedRoute />}>
                    <Route path="/account" element={<Account />} />
                    <Route path="/trips" element={                    <TripsPage />} />
                    <Route path="/saved" element={<ComingSoon title="Saved" story="story US-06" />} />
                    <Route path="/messages" element={<MessagesPage />} />
                    <Route path="/messages/new" element={<NewConversation />} />
                    <Route path="/messages/:threadId" element={<MessagesPage />} />
                    <Route path="/dashboard" element={<GuestDashboard />} />
                    <Route path="/ops" element={<Navigate to="/ops/platform" replace />} />
                    <Route path="/ops/platform" element={<PlatformDashboard />} />
                    <Route path="/ops/ai" element={<AiDashboard />} />
                    <Route path="/ops/trace" element={<TraceExplorer />} />
                    <Route path="/ops/trace/:traceId" element={<TraceExplorer />} />
                    <Route element={<RoleGuard role="guest" />}>
                      <Route path="/book/:propertyId" element={<BookingPage />} />
                      <Route path="/trips/:reservationId" element={<BookingStatusPage />} />
                      <Route path="/assistant" element={<AssistantPage />} />
                      <Route path="/assistant/:taskId" element={<TaskPage />} />
                    </Route>
                    <Route element={<RoleGuard role="host" />}>
                      <Route path="/host" element={<HostConsole />} />
                    </Route>
                  </Route>
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </ErrorBoundary>
            </main>
            <Footer />
            <BottomTabBar />
          </UnseenProvider>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
