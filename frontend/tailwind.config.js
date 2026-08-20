/** @type {import('tailwindcss').Config} */
// Content globs cover the HTML shell and all TS/TSX sources. RTL content
// (Arabic) is handled via the `dir` attribute on elements plus logical
// utilities; no extra config is required for correct rendering.
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {},
  },
  plugins: [],
};
