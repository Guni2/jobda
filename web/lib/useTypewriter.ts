import { useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";

const motionQuery = "(prefers-reduced-motion: reduce)";
function subscribeMotion(notify: () => void) {
  const media = window.matchMedia?.(motionQuery);
  media?.addEventListener("change", notify);
  return () => media?.removeEventListener("change", notify);
}
const reducedMotion = () => window.matchMedia?.(motionQuery).matches ?? false;
const serverMotion = () => false;
const segmenter = typeof Intl.Segmenter === "function" ? new Intl.Segmenter("ko") : null;

export function useTypewriter(text: string, lettersPerSecond = 75) {
  const reduced = useSyncExternalStore(subscribeMotion, reducedMotion, serverMotion);
  const letters = useMemo(() => segmenter
    ? Array.from(segmenter.segment(text), part => part.segment)
    : Array.from(text), [text]);
  const [count, setCount] = useState(0);
  const target = useRef(letters.length);
  const position = useRef(0);
  const frame = useRef<number | null>(null);
  useLayoutEffect(() => {
    target.current = letters.length;
    position.current = reduced ? letters.length : Math.min(position.current, letters.length);
    if (reduced || !letters.length || frame.current !== null) return;
    let last = performance.now();
    let speed = lettersPerSecond;
    function advance(now: number) {
      const remaining = target.current - position.current;
      speed = Math.max(speed, remaining / 2.45);
      position.current = Math.min(target.current, position.current + (now - last) * speed / 1000);
      last = now;
      setCount(Math.floor(position.current));
      frame.current = position.current < target.current ? requestAnimationFrame(advance) : null;
    }
    frame.current = requestAnimationFrame(advance);
  }, [letters, reduced, lettersPerSecond]);
  useLayoutEffect(() => () => {
    if (frame.current !== null) cancelAnimationFrame(frame.current);
    frame.current = null;
  }, []);

  const typing = !reduced && count < letters.length;
  return { visible: typing ? letters.slice(0, count).join("") : text, typing, reduced };
}
