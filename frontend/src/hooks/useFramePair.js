import { useEffect, useRef, useState } from "react";
import { asset } from "../services/api";

// Keep at most one pair in flight. Skip intermediate metrics if decoding
// falls behind and publish both images and their evidence together.
export default function useFramePair(frame) {
  const [pair, setPair] = useState(null);
  const [error, setError] = useState("");
  const queue = useRef(null);
  const session = frame?.session_id;

  useEffect(() => {
    setPair(null);
    setError("");
    let closed = false;
    let busy = false;
    let pending;
    queue.current = async (next) => {
      pending = next;
      if (busy) return;
      busy = true;
      while (pending && !closed) {
        const current = pending;
        pending = null;
        const base =
          "/api/frames/" + encodeURIComponent(session) + "/" + current.frame_id;
        const urls = {
          original_url: base + "/original",
          enhanced_url: base + "/enhanced",
        };
        try {
          await Promise.all(
            Object.values(urls).map((url) => {
              const image = new Image();
              image.src = asset(url);
              return image.decode();
            }),
          );
          if (!closed) {
            setPair({ ...current, ...urls });
            setError("");
          }
        } catch {
          if (!closed) setError("Frame unavailable. Waiting for a newer pair.");
        }
      }
      busy = false;
    };
    return () => {
      closed = true;
    };
  }, [session]);

  useEffect(() => {
    if (frame) queue.current(frame);
  }, [frame]);
  return { pair: pair?.session_id === session ? pair : null, error };
}
