import type { MetadataRoute } from "next";

// PWA manifest so the app can be installed on Android home screens.
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Nutrition Agent",
    short_name: "Nutrition",
    description: "Your AI dietitian",
    start_url: "/",
    display: "standalone",
    background_color: "#ecfdf5",
    theme_color: "#065f46",
    icons: [{ src: "/favicon.ico", sizes: "any", type: "image/x-icon" }],
  };
}
