/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["DM Sans", "system-ui", "sans-serif"],
      },
      colors: {
        dental: {
          900: "#0c1220",
          800: "#121a2b",
          700: "#1a2438",
          accent: "#3b82f6",
        },
      },
    },
  },
  plugins: [],
};
