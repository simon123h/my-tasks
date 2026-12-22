import { afterEach, describe, expect, it, vi } from "vitest";
import { dateIso } from "./dates";

describe("dateIso", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("formats today, positive, and negative day offsets including rollovers", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-31T12:00:00Z"));

    expect(dateIso()).toBe("2026-12-31");
    expect(dateIso(1)).toBe("2027-01-01");
    expect(dateIso(-1)).toBe("2026-12-30");
  });
});
