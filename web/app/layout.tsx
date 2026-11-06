import type { Metadata } from "next";
import { Noto_Sans_KR } from "next/font/google";
import "./globals.css";

const noto = Noto_Sans_KR({ subsets: ["latin"], weight: ["400", "500", "600", "700"], variable: "--font-noto" });
export const metadata: Metadata = { title: "잡다 — 나에게 맞는 일을 잡다", description: "대화로 찾는 나에게 맞는 채용공고" };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="ko"><body className={noto.variable}>{children}</body></html>;
}
