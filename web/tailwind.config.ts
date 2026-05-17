import type { Config } from "tailwindcss";

export default {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0b0d10",
        panel: "#14181d",
        border: "#1f262e",
        muted: "#7a8290",
        fg: "#e6e9ee",
        accent: "#4ea1ff",
        warn: "#f0b429",
        danger: "#e5484d",
        ok: "#30a46c",
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      typography: {
        DEFAULT: {
          css: {
            color: "#e6e9ee",
            a: { color: "#4ea1ff" },
            h1: { color: "#e6e9ee" },
            h2: { color: "#e6e9ee" },
            h3: { color: "#e6e9ee" },
            strong: { color: "#e6e9ee" },
            code: { color: "#4ea1ff", background: "#1f262e", padding: "2px 4px", borderRadius: "4px" },
          },
        },
      },
    },
  },
  plugins: [require("@tailwindcss/typography")],
} satisfies Config;
