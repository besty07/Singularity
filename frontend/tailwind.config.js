/** Theme colours are CSS variables so the same components render light (desk roles) or dark (crew cab). */
const v = (n) => `rgb(var(--${n}) / <alpha-value>)`;
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: v("bg"), surface: v("surface"), raised: v("raised"), line: v("line"), ink: v("ink"), muted: v("muted"),
        gold: v("gold"), go: v("go"), danger: v("danger"), info: v("info"),
        "go-ink": v("go-ink"), "danger-ink": v("danger-ink"), "info-ink": v("info-ink"), "gold-ink": v("gold-ink"),
      },
      fontFamily: {
        display: ['"Bricolage Grotesque Variable"', "system-ui", "sans-serif"],
        sans: ['"Public Sans Variable"', "system-ui", "-apple-system", '"Segoe UI"', '"Nirmala UI"', "sans-serif"],
      },
      boxShadow: { card: "0 1px 2px rgb(var(--shadow) / .08), 0 6px 20px -8px rgb(var(--shadow) / .18)" },
    },
  },
  plugins: [],
};
