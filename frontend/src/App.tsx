import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { DesignShowcase } from "./pages/DesignShowcase";
import { Footer, Header, SkipLink } from "./ui";

/** Routes are added by each slice's story. Until the search page exists, "/" shows the design system. */
export default function App() {
  return (
    <BrowserRouter>
      <SkipLink />
      <Header />
      <main id="content" tabIndex={-1} className="mx-auto max-w-7xl px-4 py-8 md:px-6 lg:px-10">
        <Routes>
          <Route path="/design" element={<DesignShowcase />} />
          <Route path="*" element={<Navigate to="/design" replace />} />
        </Routes>
      </main>
      <Footer />
    </BrowserRouter>
  );
}
