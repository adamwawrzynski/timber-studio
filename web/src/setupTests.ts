import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// vitest has no globals, so Testing Library cannot register its own auto-cleanup.
afterEach(cleanup);
