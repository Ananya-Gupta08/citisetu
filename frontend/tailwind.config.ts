import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        civic: {
          ink: "#0f1720",
          teal: "#0f766e",
          jade: "#0f9d7a",
          amber: "#f59e0b",
          coral: "#fb6b4b",
          sand: "#f4efe7",
          mist: "#dbe8e6",
          slate: "#5b6676",
        },
      },
      boxShadow: {
        panel: "0 18px 50px rgba(15, 23, 32, 0.10)",
      },
      backgroundImage: {
        mesh:
          "radial-gradient(circle at top left, rgba(15, 157, 122, 0.15), transparent 35%), radial-gradient(circle at top right, rgba(245, 158, 11, 0.16), transparent 30%), linear-gradient(180deg, rgba(255,255,255,0.7), rgba(255,255,255,0.95))",
      },
      borderRadius: {
        "4xl": "2rem",
      },
    },
  },
  plugins: [],
};

export default config;
