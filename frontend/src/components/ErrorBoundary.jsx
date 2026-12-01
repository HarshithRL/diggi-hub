import { Component } from "react";
import { logger } from "../utils/logger/index.js";

export default class ErrorBoundary extends Component {
  static defaultProps = {
    fallback: undefined,
    onReset: undefined,
  };

  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, componentStack: null };
    this.reset = this.reset.bind(this);
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    const componentStack = errorInfo.componentStack || null;
    this.setState({ componentStack });

    logger.error(
      "Component rendering failed",
      {
        message: error.message,
        componentStack,
        errorInfo,
      },
      "ErrorBoundary",
    );
  }

  reset() {
    this.setState({ hasError: false, error: null, componentStack: null });
    this.props.onReset?.();
  }

  render() {
    if (this.state.hasError) {
      if (typeof this.props.fallback === "function") {
        return this.props.fallback({
          error: this.state.error,
          reset: this.reset,
        });
      }
      return (
        <div className="error-boundary" role="alert">
          <p>
            Something went wrong in this panel:{" "}
            <strong>{this.state.error?.message || "Unknown error"}</strong>
          </p>
          <button type="button" onClick={this.reset} className="btn-send">
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
