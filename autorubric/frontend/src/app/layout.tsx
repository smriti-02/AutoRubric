import type { Metadata } from "next";
import { MSWProvider } from "@/components/MSWProvider";
import { QueryProvider } from "@/components/QueryProvider";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { Navigation } from "@/components/Navigation";
import "./globals.css";

export const metadata: Metadata = {
  title: "AutoRubric — Intelligent Grading & Assessment",
  description: "Autonomous rubric compilation, semantic evaluation, and adversarial security grading.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased min-h-screen flex flex-col bg-[#fbfbfd] text-[#1d1d1f]">
        <QueryProvider>
          <MSWProvider>
            <ProtectedRoute>
              <Navigation>
                {children}
              </Navigation>
            </ProtectedRoute>
          </MSWProvider>
        </QueryProvider>
      </body>
    </html>
  );
}
