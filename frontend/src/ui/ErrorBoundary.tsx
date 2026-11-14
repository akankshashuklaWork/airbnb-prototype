import { Component, type ErrorInfo, type ReactNode } from "react";
import { ErrorState } from "./States";

/** Stops one broken page from blanking the whole app (ui-spec 3). */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("UI error:", error, info.componentStack);
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <ErrorState
        message="This page hit an unexpected problem. Your data is safe; try again."
        onRetry={() => this.setState({ failed: false })}
      />
    );
  }
}
