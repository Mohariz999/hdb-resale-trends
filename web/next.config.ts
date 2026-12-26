import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Plain files in out/, served from S3. Data is fetched in the browser from /data/, so a daily
  // update replaces a few JSON files and never needs a new build of the site.
  output: "export",
  trailingSlash: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
