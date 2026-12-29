import { describe, expect, it } from "vitest";
import { continueListOnEnter } from "./listContinuation";

describe("continueListOnEnter", () => {
  it("continues task, bullet, and ordered lists with indentation on Enter", () => {
    const apply = (text: string, cursor = text.length) => {
      const edit = continueListOnEnter(text, cursor);
      if (!edit) return null;
      return text.slice(0, edit.from) + edit.insert + text.slice(edit.to);
    };

    expect(apply("- [ ] first")).toBe("- [ ] first\n- [ ] ");
    expect(apply("  - [x] done")).toBe("  - [x] done\n  - [ ] ");
    expect(apply("* item")).toBe("* item\n* ");
    expect(apply("  - item")).toBe("  - item\n  - ");
    expect(apply("    2. second")).toBe("    2. second\n    3. ");
    expect(apply("1) one")).toBe("1) one\n2) ");

    // Empty marker clears the line to exit the list
    expect(apply("- [ ] first\n- [ ] ")).toBe("- [ ] first\n");
    expect(apply("  - ")).toBe("");
    expect(apply("  3. ")).toBe("");

    // Plain lines, selections, and fenced code blocks use native Enter
    expect(apply("Plain line")).toBeNull();
    expect(continueListOnEnter("- item", 2, 4)).toBeNull();
    expect(apply("```\n- code")).toBeNull();
  });
});
