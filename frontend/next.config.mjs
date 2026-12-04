/** @type {import('next').NextConfig} */
const backendBase = (
  process.env.BACKEND_INTERNAL_URL ||
  process.env.NEXT_PUBLIC_BACKEND_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

const nextConfig = {
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return [
      {
        source: "/api/:path*/",
        destination: `${backendBase}/api/:path*/`,
      },
      {
        source: "/api/:path*",
        destination: `${backendBase}/api/:path*/`,
      },
    ];
  },
};

export default nextConfig;
