/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      colors: {
        ink: "#172033",
        muted: "#778197",
        line: "#e9edf3",
        brand: "#4361ee",
      },
      boxShadow: {
        card: "0 2px 12px rgba(24, 39, 75, 0.045)",
      },
    },
  },
  plugins: [],
};
