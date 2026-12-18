/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        clinical: {
          50: "#f0f7ff",
          100: "#e0effe",
          600: "#0284c7",
          700: "#0369a1",
          900: "#0c4a6e"
        }
      }
    }
  },
  plugins: []
};
