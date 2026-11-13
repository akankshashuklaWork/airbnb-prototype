import "@testing-library/jest-dom/vitest";

// Accessibility checks call vitest-axe's `axe()` directly and assert `results.violations` is empty
// (see src/ui/ui.test.tsx); no custom matcher typing is needed.
