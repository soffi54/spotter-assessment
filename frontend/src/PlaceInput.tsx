import { useEffect, useRef, useState } from "react";
import { searchPlaces } from "./api";
import type { Place } from "./types";

interface Props {
  label: string;
  value: Place | null;
  onChange: (p: Place | null) => void;
}

/** Text box with debounced place suggestions. Only a picked suggestion sets `value`. */
export default function PlaceInput({ label, value, onChange }: Props) {
  const [text, setText] = useState(value?.label ?? "");
  const [options, setOptions] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const seq = useRef(0);

  useEffect(() => {
    if (value || text.trim().length < 3) {
      setOptions([]);
      return;
    }
    const id = ++seq.current;
    const t = setTimeout(async () => {
      setBusy(true);
      try {
        const res = await searchPlaces(text.trim());
        if (id === seq.current) {
          setOptions(res);
          setOpen(true);
        }
      } catch {
        if (id === seq.current) setOptions([]);
      } finally {
        if (id === seq.current) setBusy(false);
      }
    }, 450); // stay well under Nominatim's 1 request/second policy
    return () => clearTimeout(t);
  }, [text, value]);

  return (
    <label className="field">
      <span>{label}</span>
      <div className="combo">
        <input
          value={text}
          placeholder="Start typing a city or address"
          onChange={(e) => {
            setText(e.target.value);
            if (value) onChange(null);
          }}
          onFocus={() => options.length && setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          aria-invalid={!value && text.length > 0}
        />
        {busy && <i className="spinner" aria-label="Searching" />}
        {open && options.length > 0 && (
          <ul className="options">
            {options.map((o) => (
              <li
                key={`${o.lat},${o.lon}`}
                onMouseDown={() => {
                  onChange(o);
                  setText(o.label);
                  setOpen(false);
                }}
              >
                {o.label}
              </li>
            ))}
          </ul>
        )}
      </div>
    </label>
  );
}
