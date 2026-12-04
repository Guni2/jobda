import Image from "next/image";

const LOGO_PATH = "/icons/logo-mark.png";

export function LogoMark({ size, alt }: { size: number; alt: string }) {
  return <Image src={LOGO_PATH} width={size} height={size} alt={alt} unoptimized/>;
}
