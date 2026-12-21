import { createContext, useContext, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { api } from "./api";
import { useToast } from "./toast";
import type { Meta } from "./types";

interface HotelCtx {
  hid: number;
  meta: Meta;
}
const Ctx = createContext<HotelCtx | null>(null);

export function HotelProvider({ hid, meta, children }: HotelCtx & { children: ReactNode }) {
  return <Ctx.Provider value={{ hid, meta }}>{children}</Ctx.Provider>;
}

export function useHotel() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useHotel outside a hotel route");
  return c;
}

/** GET /hotels/{hid}/{path}; every hotel query shares the ["hotel", hid] prefix so mutations can refresh them all. */
export function useHotelQuery<T>(path: string) {
  const { hid } = useHotel();
  return useQuery({ queryKey: ["hotel", hid, path], queryFn: () => api.get<T>(`/hotels/${hid}/${path}`) });
}

/** A write that shows the server's message as a toast and refreshes everything for this hotel. */
export function useHotelAction<V>(fn: (hid: number, v: V) => Promise<{ message?: string } | unknown>) {
  const { hid } = useHotel();
  const qc = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: (v: V) => fn(hid, v),
    onSuccess: (res) => {
      const msg = (res as { message?: string })?.message;
      if (msg) toast(msg);
      qc.invalidateQueries({ queryKey: ["hotel", hid] });
      qc.invalidateQueries({ queryKey: ["portfolio"] });
    },
    onError: (e: Error) => toast(e.message),
  });
}

export function useDayDrawer() {
  const [sp, setSp] = useSearchParams();
  return {
    day: sp.get("day"),
    open: (k: string) => {
      const n = new URLSearchParams(sp);
      n.set("day", k);
      setSp(n);
    },
    close: () => {
      const n = new URLSearchParams(sp);
      n.delete("day");
      setSp(n);
    },
  };
}

export { api };
