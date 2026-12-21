/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0B1220", surface: "#111B2E", border: "#22314D", text: "#F2F6FC", muted: "#9FB0C8",
        go: "#1FA64A", danger: "#D93636", warn: "#F2A100", info: "#2F80ED",
        tierA: "#1FA64A", tierB: "#2F80ED", tierC: "#F2A100",
      },
      fontFamily: { sans: ["system-ui", "-apple-system", "Segoe UI", "Roboto", "Noto Sans Devanagari", "sans-serif"] },
    },
  },
  plugins: [],
};
