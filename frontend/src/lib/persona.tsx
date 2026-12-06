import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, setApiPersona } from "./api";
import type { Persona } from "./types";

interface Ctx { persona: string; setPersona: (id: string) => void; personas: Persona[]; current?: Persona; }
const PersonaContext = createContext<Ctx>({ persona: "executive", setPersona: () => {}, personas: [] });

export function PersonaProvider({ children }: { children: ReactNode }) {
  const [persona, setP] = useState(localStorage.getItem("persona") || "executive");
  const [personas, setPersonas] = useState<Persona[]>([]);
  useEffect(() => { api.personas().then(setPersonas).catch(() => {}); }, []);
  const setPersona = (id: string) => {
    localStorage.setItem("persona", id);
    setApiPersona(id);
    setP(id);
  };
  return (
    <PersonaContext.Provider value={{ persona, setPersona, personas, current: personas.find((p) => p.id === persona) }}>
      {children}
    </PersonaContext.Provider>
  );
}

export const usePersona = () => useContext(PersonaContext);
